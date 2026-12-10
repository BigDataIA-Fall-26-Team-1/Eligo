"""Part 6: the MCP server's tool contracts (input and output models for the six tools).

Exactly six read-only tools. Each has an input model and a Pydantic output model:

    get_trial             registry facts for one trial            (data/flat: trials, conditions, mesh, sites)
    get_criteria          the trial's criteria lines + coverage   (data/flat: criteria_lines; reports/coverage.csv)
    get_rules             the extracted rules of one trial        (mcp.rules_paths, default data/rules/<snapshot>/rules.parquet)
    get_patient_summary   age, sex and mapped conditions only     (data/patients/csv; mappings/conditions_v1.csv)
    match_patient         eligo.match.match(), unchanged          (deterministic; no LLM)
    search_criteria       keyword search in extracted trials      (data/flat: criteria_lines)

The server never writes data and never decides eligibility. A coordinator reviews every result.
The ledger (one row per call and per refusal) is the only thing the server writes.

A call returns the tool's output model, a Refusal (the server declined the call) or a ToolError
(the server failed). All three carry call_id, the id of the call's ledger row.

Optional limits (limit, include_reasons) left as None take their defaults from params.yaml `mcp`;
a value above the params.yaml maximum is refused as invalid_input by the tool, not by the model.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

TOOL_NAMES = ("get_trial", "get_criteria", "get_rules", "get_patient_summary", "match_patient",
              "search_criteria")

NctId = Annotated[str, Field(pattern=r"^NCT\d{8}$", description="ClinicalTrials.gov id, e.g. NCT07083336")]
Section = Literal["inclusion", "exclusion", "none"]                  # criteria_lines.section
ExtractionStatus = Literal["extracted", "not_extracted"]             # extracted: the trial is in coverage.csv
Rollup = Literal["excluded", "possible_needs_info", "possible_match", "no_rules"]   # match.ROLLUPS
Outcome = Literal["pass", "fail", "unknown"]                         # match.evaluate outcomes

RefusalCode = Literal[
    "invalid_input",      # input fails its model, or a limit is above the params.yaml maximum
    "not_found",          # nct_id or patient_id is not in the snapshot or the patient files
    "not_extracted",      # the trial exists but has no extraction output (not in coverage.csv)
    "patient_deceased",   # match.py leaves deceased patients out, so the tools refuse them
    "unknown_tool",       # a call to a tool outside the six (the catalog is closed)
]
LedgerOutcome = Literal["ok", "refused", "error"]

NOTICE = ("Synthetic patients, not for clinical use. possible_match is not eligibility: "
          "a coordinator reviews every result.")


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------- results every tool can return

class Refusal(_Model):
    """The server declined the call. Always ledgered with outcome 'refused'."""
    refused: Literal[True] = True
    code: RefusalCode
    message: str
    call_id: str


class ToolError(_Model):
    """The server failed (for example a missing data file). Always ledgered with outcome 'error'."""
    error: Literal[True] = True
    error_type: str = Field(description="the Python exception class name")
    message: str
    call_id: str


class ToolOutput(_Model):
    """Fields every successful output carries."""
    snapshot_id: str = Field(description="reports/manifest.json snapshot_id, e.g. 20261201T0531Z")
    call_id: str = Field(description="id of this call's ledger row")


class CoverageSummary(_Model):
    """Where a trial's criteria lines went (reports/coverage.csv); the counts match.trial_coverage makes."""
    lines_in: int
    rule_lines: int
    low_confidence_lines: int
    declined_lines: int
    triaged_lines: int
    refused_lines: int
    not_a_criterion_lines: int
    manual_review_lines: int = Field(
        description="lines_in - rule_lines - not_a_criterion_lines (same formula as demo_data.add_manual_review)")


# ---------------------------------------------------------------- 1. get_trial

class GetTrialInput(_Model):
    nct_id: NctId


class MeshTerm(_Model):
    mesh_id: str | None
    term: str | None


class GetTrialOutput(ToolOutput):
    """Registry facts for one trial. No site list and no contact details."""
    nct_id: str
    brief_title: str | None
    official_title: str | None
    overall_status: str | None
    study_type: str | None
    phases: list[str]
    sex: str | None = Field(description="registry value: ALL, MALE or FEMALE")
    healthy_volunteers: bool | None
    std_ages: list[str]
    min_age_raw: str | None
    max_age_raw: str | None
    min_age_years: float | None
    max_age_years: float | None
    max_age_unbounded: bool = Field(description="true: the registry gives no upper age limit")
    last_update_post_date: str | None
    has_criteria: bool
    conditions: list[str] = Field(description="free-text condition names, in registry order")
    mesh_conditions: list[MeshTerm] = Field(description="mesh rows with relation = 'condition'")
    n_sites: int
    extraction_status: ExtractionStatus


# ---------------------------------------------------------------- 2. get_criteria

class GetCriteriaInput(_Model):
    nct_id: NctId
    section: Section | None = Field(None, description="filter to one section; None: all")
    include_non_criteria: bool = Field(False, description="include heading and blank lines")
    include_raw: bool = Field(False, description="also return raw_text (the untouched line)")
    limit: int | None = Field(None, ge=1, description="None: mcp.criteria_page_size; above mcp.criteria_page_max is refused")
    offset: int = Field(0, ge=0)


class CriteriaLine(_Model):
    line_no: int
    section: Section
    section_qualifier: str | None
    kind: str = Field(description="criteria_lines.kind: heading, star, nested_star, numbered, plain_text, ...")
    depth: int
    parent_line_no: int | None
    text: str = Field(description="clean_text: what the LLM saw and what the quote check uses")
    raw_text: str | None = Field(None, description="only when include_raw is true")
    category: str | None = Field(description="coverage.csv category (e.g. rule, decline:subjective); None if not extracted")
    category_detail: str | None


class GetCriteriaOutput(ToolOutput):
    nct_id: str
    extraction_status: ExtractionStatus
    coverage: CoverageSummary | None = Field(description="None when the trial is not extracted")
    total_lines: int = Field(description="lines matching the filters, before limit and offset")
    offset: int
    limit: int
    has_more: bool
    lines: list[CriteriaLine]


# ---------------------------------------------------------------- 3. get_rules

class GetRulesInput(_Model):
    nct_id: NctId
    line_category: Literal["rule", "low_confidence", "all"] = Field(
        "rule", description="rule: what matching uses; low_confidence: held for human review")


class RuleRow(_Model):
    """One rules.parquet row (extract.rules_schema), without nct_id, prompt_version, model_id and cache_key.
    field and op are plain strings, not Literals, so a contract v2 catalog does not break this model;
    a new v2 column is added here as an optional field."""
    line_no: int
    rule_index: int
    section: Section
    section_qualifier: str | None
    field: str
    op: str
    value_number: float | None
    value_text: str | None
    unit: str | None
    item: str | None
    window: float | None
    source_span: str = Field(description="verbatim quote from the line (quote-checked)")
    confidence: float
    value_years: float | None
    line_category: Literal["rule", "low_confidence"]


class GetRulesOutput(ToolOutput):
    nct_id: str
    extraction_status: ExtractionStatus
    prompt_version: str | None
    model_id: str | None
    n_rules: int
    rules: list[RuleRow]


# ---------------------------------------------------------------- 4. get_patient_summary

class GetPatientSummaryInput(_Model):
    patient_id: str = Field(min_length=1, description="full Synthea Id")


class MappedCondition(_Model):
    snomed_code: str
    description: str = Field(description="from mappings/conditions_v1.csv")
    active: bool = Field(description="STOP empty in conditions.csv")


class GetPatientSummaryOutput(ToolOutput):
    """The minimum needed to screen. Never a name, address, birth date, SSN, or a condition outside the mapping."""
    patient_id: str
    short_id: str
    age_years: int = Field(description="completed years at patients.reference_date")
    sex: Literal["male", "female", "unknown"]
    reference_date: str
    mapped_conditions: list[MappedCondition] = Field(
        description="only codes in mappings/conditions_v1.csv that the patient has")


# ---------------------------------------------------------------- 5. match_patient

class InlinePatient(_Model):
    """A patient typed in on the spot (the app's 'Describe a new patient' form); mirrors demo_data.form_patient.
    Condition labels are descriptions from mappings/conditions_v1.csv; an unknown label is refused."""
    age_years: int = Field(ge=0, le=120)
    sex: Literal["male", "female"]
    current_conditions: list[str] = Field(default_factory=list)
    past_conditions: list[str] = Field(default_factory=list)


class MatchPatientInput(_Model):
    patient_id: str | None = Field(None, min_length=1)
    patient: InlinePatient | None = None
    nct_id: NctId | None = Field(None, description="None: every extracted trial")
    include_reasons: bool | None = Field(None, description="None: mcp.include_reasons")

    @model_validator(mode="after")
    def _exactly_one_patient(self):
        if (self.patient_id is None) == (self.patient is None):
            raise ValueError("give exactly one of patient_id or patient")
        return self


class RuleResult(_Model):
    """One row of match.match() results, without patient_id and nct_id."""
    line_no: int
    rule_index: int
    field: str
    outcome: Outcome
    reason: str
    source_span: str


class TrialMatch(_Model):
    nct_id: str
    rollup: Rollup
    n_pass: int
    n_fail: int
    n_unknown: int
    rules_evaluated: int
    coverage: CoverageSummary
    evidence: str = Field(description="'N rules checked; M lines need manual review'")
    rule_results: list[RuleResult] | None = Field(description="None when include_reasons is false")


class MatchPatientOutput(ToolOutput):
    """The result of eligo.match.match(): deterministic code, no LLM. Not an eligibility decision."""
    patient_label: str = Field(description="short id, or 'new patient, 60, male'")
    reference_date: str
    n_trials: int
    rollup_counts: dict[Rollup, int]
    trials: list[TrialMatch]
    notice: str = NOTICE


# ---------------------------------------------------------------- 6. search_criteria

class SearchCriteriaInput(_Model):
    query: str = Field(min_length=2, max_length=200, description="every word must appear, case-insensitive")
    scope: Literal["extracted"] = Field("extracted", description="only the extracted trials (coverage.csv) for now")
    section: Section | None = None
    nct_ids: list[NctId] | None = Field(None, description="limit the search to these trials")
    limit: int | None = Field(None, ge=1, description="None: mcp.search_limit; above mcp.search_limit_max is refused")


class CriteriaHit(_Model):
    nct_id: str
    line_no: int
    section: Section
    text: str
    category: str | None


class SearchCriteriaOutput(ToolOutput):
    """Keyword search, not semantic: criteria lines are not embedded."""
    query: str
    scope: Literal["extracted"]
    n_hits: int
    truncated: bool
    hits: list[CriteriaHit]


# ---------------------------------------------------------------- the ledger (written by the server; not a tool)

class LedgerRow(_Model):
    """One append-only row per call, refusal and error. The only thing the MCP server writes."""
    call_id: str
    ts_utc: str
    tool: str = Field(description="tool name as called, even if it is not one of the six")
    caller: str | None = Field(description="MCP client name, if the client sends one")
    arguments_json: str = Field(description="the arguments as received, unless the inline patient is omitted")
    inline_patient_omitted: bool = Field(description="true when mcp.ledger_store_inline_patient is false "
                                                     "and the call carried an inline patient")
    outcome: LedgerOutcome
    refusal_code: RefusalCode | None
    error_type: str | None
    n_items: int | None = Field(description="rows returned: lines, rules, hits or trials")
    response_chars: int = Field(description="exact length of the JSON returned; tokens are joined later by call_id")
    latency_ms: int
    snapshot_id: str
    server_name: str
    server_version: str


TOOLS = {
    "get_trial": (GetTrialInput, GetTrialOutput),
    "get_criteria": (GetCriteriaInput, GetCriteriaOutput),
    "get_rules": (GetRulesInput, GetRulesOutput),
    "get_patient_summary": (GetPatientSummaryInput, GetPatientSummaryOutput),
    "match_patient": (MatchPatientInput, MatchPatientOutput),
    "search_criteria": (SearchCriteriaInput, SearchCriteriaOutput),
}
