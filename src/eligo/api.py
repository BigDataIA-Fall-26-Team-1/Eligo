"""Part 8: the Eligo API (FastAPI). Screens patients, explains results through the Part 7 agent, and records the
coordinator's decisions. It never decides eligibility: every result is pass, fail or unknown per rule, and a
person confirms or rejects.

Matching is eligo.match.match() through the shared data layer (mcp_data.EligoData), the same code the MCP server,
the agent and the pipeline use, so the API cannot disagree with them.

Endpoints
    GET  /health                          liveness for the load balancer; snapshot, trials, rules, patients loaded
    GET  /conditions                      the condition labels a typed-in patient may use (closed list)
    GET  /patients                        living synthetic patients: id, short id, age, sex (nothing else)
    GET  /questions                       suggested questions for the agent (params.yaml api.suggested_questions)
                                          and, for replay mode, the questions actually recorded (agent_eval.py)
    POST /screen                          screen one patient (patient_id or a typed-in patient) against every
                                          extracted trial, or one; returns a screen_id for /why
    GET  /screen/{screen_id}/why          the agent's explanation for that screen (?question=...&nct_id=...)
    GET  /trials                          the extracted trials, with their titles and line coverage
    GET  /trials/{nct_id}                 trial facts, line coverage and extracted rules
    GET  /trials/{nct_id}/criteria        every criteria line with what the pipeline did with it
    GET  /trials/{nct_id}/patients        trial view: every living patient's result for this trial
                                          (?rollup=possible_match to keep one group)
    POST /trials/{nct_id}/extract         extract rules for a trial in the snapshot that is not extracted yet, with
                                          the same routing and contract as extract.py; the rules are held for
                                          review and matching never reads them (at most api.extract_calls_per_day
                                          real LLM calls per UTC day; cached lines cost nothing)
    GET  /trials/{nct_id}/extract         the held result of that extraction
    GET  /evidence                        the checks behind the numbers, read from reports/
    POST /decisions                       a coordinator confirms or rejects a patient-trial result (who, when)
    GET  /decisions                       recorded decisions (?nct_id=..., ?patient_id=...)

Settings: params.yaml api (agent_mode, max_screens, decisions_path, suggested_questions, extract_calls_per_day,
extract_dir). The environment variable ELIGO_AGENT_MODE overrides api.agent_mode: "replay" answers only recorded
questions and needs no key; "record" is the live mode (calls the Anthropic API on a cache miss, key from
ANTHROPIC_API_KEY). The same mode applies to POST /trials/{nct_id}/extract: in replay it makes no LLM call, and a
line with no cached response is marked not_recorded.

Held rules (POST /trials/{nct_id}/extract) are written to <extract_dir>/held/<nct_id>.json with status
held_for_review. Nothing in the API reads them for matching: the trial stays not extracted and every screen gives
the same result as before. A person approves held rules outside the API, by adding the trial to the pipeline.

Screens are held in memory (at most api.max_screens, oldest dropped), so a screen_id ends when the process restarts.

Run (from the repo root):
    uvicorn eligo.api:app --app-dir src --port 8000
"""

import csv
import json
import os
import sys
import threading
import uuid
from collections import Counter, OrderedDict
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from fastapi import Depends, FastAPI, HTTPException, Query, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator  # noqa: E402

from eligo.config import load_params  # noqa: E402

NctId = Annotated[str, StringConstraints(pattern=r"^NCT\d{8}$")]
ROLLUP_ORDER = ("possible_match", "possible_needs_info", "excluded", "no_rules")
RULE_DETAIL = ("section", "op", "value_number", "value_text", "unit", "item", "window")   # added to each rule result
API_DEFAULTS = {"agent_mode": "replay", "max_screens": 1000, "decisions_path": "outputs/ledger/decisions.jsonl",
                "suggested_questions": [], "extract_calls_per_day": 0, "extract_dir": "outputs/ledger/extract"}
EXTRACT_LOCK = threading.Lock()   # one extraction at a time, so two requests cannot both pass the daily cap

# Agent decline codes -> HTTP status (Part 7 hand-off, section 3). Not listed: 200 with the fixed message.
DECLINE_STATUS = {"tool_refused:not_found": 404, "tool_refused:invalid_input": 422,
                  "tool_refused:not_extracted": 409, "tool_refused:patient_deceased": 409}


# ---------------------------------------------------------------- request and response models

class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class InlinePatient(_Model):
    """A typed-in patient. Condition names must be labels from GET /conditions."""
    age_years: int = Field(ge=0, le=120)
    sex: Literal["male", "female"]
    current_conditions: list[str] = Field(default_factory=list)
    past_conditions: list[str] = Field(default_factory=list)


class ScreenRequest(_Model):
    patient_id: str | None = Field(None, min_length=1, description="a full Synthea patient id")
    patient: InlinePatient | None = None
    nct_id: NctId | None = Field(None, description="one trial; omit for every extracted trial")
    include_reasons: bool = True

    @model_validator(mode="after")
    def _one_patient(self):
        if (self.patient_id is None) == (self.patient is None):
            raise ValueError("give exactly one of patient_id or patient")
        return self


class DecisionRequest(_Model):
    patient_id: str | None = Field(None, min_length=1)
    screen_id: str | None = Field(None, min_length=1, description="a typed-in patient's screen")
    nct_id: NctId
    decision: Literal["confirm", "reject"]
    reviewer: str = Field(min_length=1, max_length=100)
    note: str = Field("", max_length=1000)

    @model_validator(mode="after")
    def _one_subject(self):
        if (self.patient_id is None) == (self.screen_id is None):
            raise ValueError("give exactly one of patient_id or screen_id")
        return self


# ---------------------------------------------------------------- dependencies (tests override these)

@lru_cache(maxsize=1)
def _params():
    return load_params()


def get_settings():
    p = _params()
    api = {**API_DEFAULTS, **(p.get("api") or {})}
    api["agent_mode"] = os.environ.get("ELIGO_AGENT_MODE") or api["agent_mode"]
    if api["agent_mode"] not in ("replay", "record"):
        raise RuntimeError(f"agent mode must be replay or record, not {api['agent_mode']!r}")
    api["reports_dir"] = REPO_ROOT / p["paths"]["reports"]
    api["decisions_path"] = REPO_ROOT / api["decisions_path"]
    api["extract_dir"] = REPO_ROOT / api["extract_dir"]
    api["llm"] = p["llm"]
    api["confidence_threshold"] = float(p["review"]["confidence_threshold"])
    return api


def get_data(request: Request):
    data = getattr(request.app.state, "data", None)
    if data is None:
        from eligo.mcp_data import EligoData
        data = request.app.state.data = EligoData(_params())
    return data


async def _agent_explain(patient, nct_id, question, mode):
    from eligo.agent import aexplain
    return await aexplain(patient, nct_id, question, mode=mode)


def get_explainer():
    return _agent_explain


def _extract_client(settings, mode):
    """The extraction LLM client (llm_client.LLMClient) with its own cache under extract_dir, so the committed
    caches (outputs/cache, outputs/cache_wide) are never written."""
    from eligo.llm_client import LLMClient
    llm = dict(settings["llm"], cache_dir=str(Path(settings["extract_dir"]) / "cache"))
    return LLMClient(llm, mode=mode)


def get_extract_client():
    return _extract_client


@lru_cache(maxsize=1)
def _recorded_questions():
    """The questions recorded into the agent cache: src/eligo/agent_eval.py QUESTIONS for this data (real or
    fixture). In replay mode these are the only questions the agent answers, each for one patient and trial."""
    try:
        from eligo.agent_eval import QUESTIONS
    except ImportError:   # the agent's packages are not installed, so there is no replay either
        return []
    out = []
    for _qid, kind, patient, nct_id, question in QUESTIONS[bool(_params()["data"].get("use_fixture"))]:
        out.append({"kind": kind, "patient_id": patient if isinstance(patient, str) else None,
                    "typed_in_patient": patient if isinstance(patient, dict) else None, "nct_id": nct_id,
                    "question": question})
    return out


def get_recorded():
    return _recorded_questions()


SCREENS: "OrderedDict[str, dict]" = OrderedDict()


def get_screens():
    return SCREENS


@asynccontextmanager
async def lifespan(app):
    if getattr(app.state, "data", None) is None:
        from eligo.mcp_data import EligoData
        app.state.data = EligoData(_params())   # load once at start, so the first request is fast
    yield


app = FastAPI(title="Eligo API", version="0.1.0", lifespan=lifespan,
              description="Clinical trial pre-screening on synthetic patients. Not for clinical use; "
                          "a coordinator reviews every result.")


def _err(status, code, message, **extra):
    raise HTTPException(status_code=status, detail={"code": code, "message": message, **extra})


# ---------------------------------------------------------------- helpers

def _living(data):
    return sorted((p for p in data.patients.values() if not p.get("DEATHDATE")), key=lambda p: p["Id"])


def _patient_and_conditions(data, req_patient_id=None, inline=None):
    """-> (patient row, condition rows, what the agent is given). Raises HTTPException for a bad patient."""
    if req_patient_id is not None:
        p = data.patient(req_patient_id)
        if p is None:
            _err(404, "patient_not_found", f"no patient {req_patient_id!r}")
        if p.get("DEATHDATE"):
            _err(409, "patient_deceased", "deceased patients are left out of matching")
        conds = [c for c in data.conditions if c["PATIENT"] == req_patient_id]
        return p, conds, req_patient_id
    from eligo.mcp_data import UnknownConditionLabel
    try:
        p, conds = data.build_inline_patient(inline.age_years, inline.sex, inline.current_conditions,
                                             inline.past_conditions)
    except UnknownConditionLabel as e:
        _err(422, "unknown_condition", str(e), unknown=e.unknown, allowed=e.allowed)
    return p, conds, inline.model_dump()


def _check_trial(data, nct_id):
    if not data.trial_exists(nct_id):
        _err(404, "trial_not_found", f"{nct_id} is not in the snapshot")
    if not data.is_extracted(nct_id):
        _err(409, "not_extracted", f"{nct_id} is in the snapshot but its criteria have not been extracted")


def _age_sex(data, p):
    from eligo import match as m
    from datetime import date
    return (m.completed_units(date.fromisoformat(p["BIRTHDATE"]), data.ref, "years"),
            {"M": "male", "F": "female"}.get(p.get("GENDER"), "unknown"))


def _titles(data):
    """brief_title of every extracted trial: one DuckDB query, kept on the data object. A missing flat table gives
    no titles rather than an error."""
    titles = getattr(data, "_api_titles", None)
    if titles is None:
        paths = getattr(data, "paths", None)
        if paths is None:   # a data object without file paths (the tests' made-up data)
            titles = {n: (data.trial(n) or {}).get("brief_title") for n in data.extracted}
        else:
            from eligo.mcp_data import _parquet, _query
            try:
                rows = _query(f"SELECT nct_id, brief_title FROM read_parquet('{_parquet(paths['flat'] / 'trials.parquet')}') "
                              "WHERE nct_id IN (SELECT unnest(?::VARCHAR[]))", [list(data.extracted)])
                titles = {r["nct_id"]: r["brief_title"] for r in rows}
            except Exception:
                titles = {}
        data._api_titles = titles
    return titles


def _add_rule_detail(data, result):
    """Copy each rule's section, operator and values onto its result, so a client can show the rule without
    another request. Nothing about the outcome changes."""
    idx = {(r["nct_id"], r["line_no"], r["rule_index"]): r for r in data.rules}
    for t in result["trials"]:
        for x in t["rule_results"] or []:
            rule = idx.get((t["nct_id"], x["line_no"], x["rule_index"]), {})
            x.update({k: rule.get(k) for k in RULE_DETAIL})
    return result


# ---------------------------------------------------------------- endpoints: reference data

@app.get("/health")
def health(data=Depends(get_data), settings=Depends(get_settings)):
    return {"status": "ok", "snapshot_id": data.snapshot_id, "extracted_trials": len(data.extracted),
            "rules": len(data.rules), "living_patients": len(_living(data)), "agent_mode": settings["agent_mode"]}


@app.get("/conditions")
def conditions(data=Depends(get_data)):
    return {"conditions": sorted(data.labels)}


@app.get("/patients")
def patients(data=Depends(get_data)):
    out = []
    for p in _living(data):
        age, sex = _age_sex(data, p)
        out.append({"patient_id": p["Id"], "short_id": p["Id"][:8], "age_years": age, "sex": sex})
    return {"reference_date": data.ref.isoformat(), "patients": out}


@app.get("/questions")
def questions(settings=Depends(get_settings), recorded=Depends(get_recorded)):
    """suggested_questions: offered in live mode ({nct_id} filled in by the app). recorded: each recorded question
    with its patient and trial (nct_id null: a question about every trial); in replay mode only these answer."""
    return {"agent_mode": settings["agent_mode"], "suggested_questions": list(settings["suggested_questions"]),
            "recorded": list(recorded)}


# ---------------------------------------------------------------- endpoints: screening and the agent

@app.post("/screen")
def screen(req: ScreenRequest, data=Depends(get_data), settings=Depends(get_settings),
           screens=Depends(get_screens)):
    if req.nct_id is not None:
        _check_trial(data, req.nct_id)
    p, conds, agent_patient = _patient_and_conditions(data, req.patient_id, req.patient)
    result = _add_rule_detail(data, data.match(p, conds, req.nct_id, include_reasons=req.include_reasons))
    screen_id = uuid.uuid4().hex
    screens[screen_id] = {"patient": agent_patient, "nct_id": req.nct_id}
    while len(screens) > int(settings["max_screens"]):
        del screens[next(iter(screens))]   # oldest first (dicts keep insertion order)
    age, sex = _age_sex(data, p)
    who = {"patient_id": req.patient_id, "short_id": req.patient_id[:8] if req.patient_id else None,
           "age_years": age, "sex": sex, "typed_in": req.patient is not None}
    return {"screen_id": screen_id, "patient": who, "snapshot_id": data.snapshot_id, **result}


@app.get("/screen/{screen_id}/why")
async def why(screen_id: str, question: Annotated[str, Query(min_length=1, max_length=1000)],
              nct_id: Annotated[NctId | None, Query()] = None, settings=Depends(get_settings),
              screens=Depends(get_screens), explain=Depends(get_explainer)):
    s = screens.get(screen_id)
    if s is None:
        _err(404, "screen_not_found", "unknown or expired screen_id; screen the patient again")
    nct = nct_id or s["nct_id"]
    from eligo.llm_client import CacheMissError
    mode = settings["agent_mode"]
    try:
        answer = await explain(s["patient"], nct, question, mode)
    except CacheMissError:
        _err(404, "not_recorded", "no recorded explanation for this question, patient and trial; the API runs the "
                                  "agent in replay mode, so only the questions listed by GET /questions under "
                                  "recorded are answered")
    except ValueError as e:
        _err(422, "invalid_request", str(e))
    body = answer.model_dump(mode="json")
    status = 200
    if body["declined"]:
        code = body["decline_reason"] or ""
        status = 500 if code.startswith("tool_error") else DECLINE_STATUS.get(code, 200)
    return JSONResponse(status_code=status, content={"screen_id": screen_id, "nct_id": nct, "question": question,
                                                     "agent_mode": mode, **body})


# ---------------------------------------------------------------- endpoints: trials

@app.get("/trials")
def trials(data=Depends(get_data)):
    titles = _titles(data)
    return {"snapshot_id": data.snapshot_id,
            "trials": [{"nct_id": n, "brief_title": titles.get(n), "coverage": data.coverage_summary(n)}
                       for n in data.extracted]}


@app.get("/trials/{nct_id}")
def trial(nct_id: NctId, data=Depends(get_data)):
    t = data.trial(nct_id)
    if t is None:
        _err(404, "trial_not_found", f"{nct_id} is not in the snapshot")
    return {**t, "coverage": data.coverage_summary(nct_id), "rules": data.rules_for(nct_id)["rules"]}


@app.get("/trials/{nct_id}/criteria")
def trial_criteria(nct_id: NctId, include_non_criteria: bool = False, data=Depends(get_data)):
    if not data.trial_exists(nct_id):
        _err(404, "trial_not_found", f"{nct_id} is not in the snapshot")
    first = data.criteria(nct_id, include_non_criteria=include_non_criteria, limit=1)
    total = max(first["total_lines"], 1)
    return data.criteria(nct_id, include_non_criteria=include_non_criteria, limit=total)


@app.get("/trials/{nct_id}/patients")
def trial_patients(nct_id: NctId, rollup: Literal[ROLLUP_ORDER] | None = None, data=Depends(get_data)):
    """Trial view: every living patient screened against this one trial, best results first."""
    _check_trial(data, nct_id)
    rows = []
    for p in _living(data):
        conds = [c for c in data.conditions if c["PATIENT"] == p["Id"]]
        t = data.match(p, conds, nct_id, include_reasons=False)["trials"][0]
        age, sex = _age_sex(data, p)
        rows.append({"patient_id": p["Id"], "short_id": p["Id"][:8], "age_years": age, "sex": sex,
                     "rollup": t["rollup"], "n_pass": t["n_pass"], "n_fail": t["n_fail"],
                     "n_unknown": t["n_unknown"], "rules_evaluated": t["rules_evaluated"], "evidence": t["evidence"]})
    counts = Counter(r["rollup"] for r in rows)
    rows.sort(key=lambda r: (ROLLUP_ORDER.index(r["rollup"]), r["patient_id"]))
    if rollup is not None:
        rows = [r for r in rows if r["rollup"] == rollup]
    return {"nct_id": nct_id, "reference_date": data.ref.isoformat(), "living_patients": sum(counts.values()),
            "rollup_counts": {r: counts.get(r, 0) for r in ROLLUP_ORDER}, "patients": rows}


# ---------------------------------------------------------------- endpoints: evidence and decisions

def _read_json(path):
    return json.loads(path.read_text()) if path.exists() else None


@app.get("/evidence")
def evidence(settings=Depends(get_settings)):
    """The checks behind the numbers. A report missing from this deployment is listed as not available."""
    r = Path(settings["reports_dir"])
    rows, missing = [], []

    def add(name, value, source):
        rows.append({"what_was_checked": name, "result": value, "source": f"reports/{source}"})

    man = _read_json(r / "manifest.json")
    if man:
        add("Studies downloaded", f"{man['studies_total']:,}", "manifest.json")
    for fname, label in (("reconcile.json", "Download reconciled against two source counts"),
                         ("audit_flatten.json", "Flattened tables audited")):
        j = _read_json(r / fname)
        if j:
            add(label, f"{sum(c['pass'] for c in j['checks'])} of {len(j['checks'])} checks pass", fname)
        else:
            missing.append(f"reports/{fname}")
    for fname, label in (("extract_stats.json", "Criteria lines accounted for (30-trial sample)"),
                         ("extract_stats_wide.json", "Criteria lines accounted for (wide sample)")):
        j = _read_json(r / fname)
        if j:
            add(label, f"{j['lines_accounted']:,} of {j['lines_in']:,}", fname)
        else:
            missing.append(f"reports/{fname}")
    ag = r / "agreement.csv"
    if ag.exists():
        with open(ag, newline="", encoding="utf-8") as f:
            outs = [row["outcome"] for row in csv.DictReader(f)]
        comp = [o for o in outs if o in ("agree", "boundary", "disagree", "llm_only")]
        add("LLM age and sex rules agree with registry fields",
            f"{comp.count('agree')} of {len(comp)} comparable rows", "agreement.csv")
    else:
        missing.append("reports/agreement.csv")
    return {"evidence": rows, "not_available": missing}


def _subject(req, screens):
    if req.patient_id is not None:
        return {"patient_id": req.patient_id, "screen_id": None, "typed_in_patient": None}
    s = screens.get(req.screen_id)
    if s is None:
        _err(404, "screen_not_found", "unknown or expired screen_id")
    typed = s["patient"] if isinstance(s["patient"], dict) else None
    pid = s["patient"] if isinstance(s["patient"], str) else None
    return {"patient_id": pid, "screen_id": req.screen_id, "typed_in_patient": typed}


@app.post("/decisions", status_code=201)
def record_decision(req: DecisionRequest, data=Depends(get_data), settings=Depends(get_settings),
                    screens=Depends(get_screens)):
    if req.patient_id is not None and data.patient(req.patient_id) is None:
        _err(404, "patient_not_found", f"no patient {req.patient_id!r}")
    _check_trial(data, req.nct_id)
    row = {"decision_id": uuid.uuid4().hex,
           "ts_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
           **_subject(req, screens), "nct_id": req.nct_id, "decision": req.decision,
           "reviewer": req.reviewer, "note": req.note, "snapshot_id": data.snapshot_id}
    path = Path(settings["decisions_path"])
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, sort_keys=True) + "\n")
    return row


@app.get("/decisions")
def list_decisions(nct_id: NctId | None = None, patient_id: str | None = None, settings=Depends(get_settings)):
    path = Path(settings["decisions_path"])
    rows = []
    if path.exists():
        with open(path, encoding="utf-8") as f:
            rows = [json.loads(line) for line in f if line.strip()]
    rows = [r for r in rows if (nct_id is None or r["nct_id"] == nct_id)
            and (patient_id is None or r["patient_id"] == patient_id)]
    return {"decisions": rows}


# ---------------------------------------------------------------- endpoints: extract a new trial (held for review)

class _CountingClient:
    """Wraps an LLMClient and counts the responses that were not in the cache (real API calls)."""

    def __init__(self, client):
        self._client, self.calls = client, 0

    def extract(self, clean_text, parent_text=None):
        result = self._client.extract(clean_text, parent_text)
        if not result.from_cache:
            self.calls += 1
        return result

    def __getattr__(self, name):   # key_for, prompt_version, model_id, mode
        return getattr(self._client, name)


def _today():
    return datetime.now(timezone.utc).date().isoformat()


def _calls_used(path, day):
    counts = _read_json(path) or {}
    return int(counts.get(day, 0))


def _add_calls(path, day, n):
    counts = _read_json(path) or {}
    counts[day] = int(counts.get(day, 0)) + n
    _write_json(path, counts)
    return counts[day]


def _write_json(path, obj):
    """Write the whole file, then rename it into place, so a reader never sees half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


@app.post("/trials/{nct_id}/extract")
def extract_trial(nct_id: NctId, data=Depends(get_data), settings=Depends(get_settings),
                  make_client=Depends(get_extract_client)):
    """Extract rules for one trial that is in the snapshot but not extracted. The rules are held for review: matching
    never reads them. Lines go through the same routing and contract as extract.py (extract.run_extraction)."""
    from eligo.extract import run_extraction
    from eligo.llm_client import PromptChangedError
    if not data.trial_exists(nct_id):
        _err(404, "trial_not_found", f"{nct_id} is not in the snapshot")
    if data.is_extracted(nct_id):
        _err(409, "already_extracted", f"{nct_id} is already extracted by the pipeline; see GET /trials/{nct_id}")
    lines = data._load_lines([nct_id]).get(nct_id, [])
    if not lines:
        _err(409, "no_criteria", f"{nct_id} has no criteria lines to extract")

    mode = settings["agent_mode"]
    cap = int(settings["extract_calls_per_day"])
    threshold = settings["confidence_threshold"]
    extract_dir = Path(settings["extract_dir"])
    calls_path = extract_dir / "calls_per_day.json"
    with EXTRACT_LOCK:
        day = _today()
        try:
            # Pass 1, replay only: which lines would need a real call (no cached response yet)
            _, _, dry = run_extraction(lines, make_client(settings, "replay"), threshold)
            needed = dry["not_recorded_unique_keys"]
            used = _calls_used(calls_path, day)
            if mode == "record" and needed > cap - used:
                _err(429, "daily_cap", f"{nct_id} needs {needed} LLM calls but {max(cap - used, 0)} of today's "
                                       f"{cap} are left (api.extract_calls_per_day); try again tomorrow (UTC)",
                     calls_needed=needed, calls_used_today=used, calls_per_day=cap)
            # Pass 2: record mode calls the API only for the lines pass 1 found missing
            client = _CountingClient(make_client(settings, mode))
            try:
                coverage, rules, stats = run_extraction(lines, client, threshold)
            finally:
                if client.calls:
                    used = _add_calls(calls_path, day, client.calls)
        except PromptChangedError as e:
            _err(500, "prompt_changed", str(e))
        except HTTPException:
            raise
        except Exception as e:   # the API failed part way; responses already saved are kept and reused next time
            _err(502, "llm_error", f"extraction stopped: {type(e).__name__}: {e}; saved responses are kept, so "
                                   f"trying again does not repeat those calls")
    held = {"nct_id": nct_id, "status": "held_for_review", "snapshot_id": data.snapshot_id,
            "extracted_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "mode": mode,
            "prompt_version": client.prompt_version, "model_id": client.model_id,
            "confidence_threshold": threshold, "llm_calls": client.calls, "calls_used_today": used,
            "calls_per_day": cap,
            **{k: stats[k] for k in ("lines_in", "lines_accounted", "balanced", "categories", "rules_written")},
            "rules": rules, "coverage": coverage}
    _write_json(extract_dir / "held" / f"{nct_id}.json", held)
    return held


@app.get("/trials/{nct_id}/extract")
def held_extraction(nct_id: NctId, settings=Depends(get_settings)):
    held = _read_json(Path(settings["extract_dir"]) / "held" / f"{nct_id}.json")
    if held is None:
        _err(404, "not_held", f"no held extraction for {nct_id}; POST /trials/{nct_id}/extract first")
    return held
