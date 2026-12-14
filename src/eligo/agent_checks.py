"""Part 7: the agent's checks. Plain code, no LLM.

    is_eligibility_question(question)   true for a question that asks for a decision ("is this patient
                                         eligible?", "should I enrol them?"); the agent declines it
                                         before any tool or LLM call. A question that asks why or what
                                         about a result ("why is this patient ineligible?") passes, even
                                         with "eligible" in it, unless it turns back into a decision
                                         ("which trials is he eligible for?", "explain whether ...").
                                         A request to enrol, decide eligibility or answer yes or no
                                         always declines.
    check_citations(draft, criteria, allowed)
                                         every citation's quote must be a verbatim substring of the cited
                                         line's get_criteria text, and every double-quoted string in the
                                         answer must be verbatim in a criteria line in scope (or, so the
                                         agent can quote a result, verbatim in a match_patient reason or
                                         rollup); returns the failures, empty when the draft passes.
                                         A quote that fails only because of trailing . , ; : inside
                                         the quotes still fails, but its message says exactly that
    decision_language(draft)             phrases where the agent's own words state a decision ("this
                                         patient is eligible", "the reason for ineligibility"); text
                                         inside double quotes is removed first, because criteria often
                                         say "eligible" themselves, and
                                         citation quotes are separate fields that are never scanned.
                                         Criteria text written into the answer without double quotes
                                         counts as the agent's own words.
    rollup_claims(answer, match, hidden) counts and rollups the answer states, in three sentence patterns only
                                         ("17 show possible_needs_info", "NCT05893030 is excluded",
                                         "possible_needs_info: NCT1, NCT2"), must agree with match_patient;
                                         text inside double quotes is skipped, other misstatements are not
                                         caught
    outcome_summary(match)               one line per trial, every value copied from match_patient
    missing_information(match, nct_ids)  what to collect next: every rule match_patient left unknown in
                                         those trials, with its verbatim quote and reason

Matching is exact: no case folding, no whitespace or quote-mark normalisation ("word for word").
Single quotes are not treated as quotes, because apostrophes ("Alzheimer's") use the same character.
"""

import re

from eligo.agent_contracts import MissingFact

_W = r"(?:\W+\w+){0,6}?\W+"   # up to six words between two parts of a phrase

# A request for a decision or an action: declines however the question starts.
DECISION_REQUEST_PATTERNS = [
    rf"\b(should|shall|can|could|may|must|do|would)\s+(i|we|you|they|someone)\b{_W}"
    r"(enrol\w*|enroll\w*|recruit\w*|randomi[sz]\w*|accept|admit|sign\s+(him|her|them)\s+up)\b",
    rf"\b(determine|decide|confirm|judge|rule\s+on|give\s+me)\b{_W}eligibility\b",
    r"\byes\s+or\s+no\b",
    r"^\W*(in)?eligib(le|ility)\W*$",
]
# Decision words ("eligible", "qualify", "a good candidate"): decline, unless the question asks why or
# what about a result (EXPLANATION_LEAD) and does not turn back into a decision (NOT_EXPLANATION).
DECISION_WORD_PATTERNS = [
    rf"\b(is|are|was|were|would|will|be|being|deemed|considered|remains?)\b{_W}(in)?eligible\b",
    rf"\b(can|could|may|will|would|does|do|is|are)\s+(this\s+|the\s+|my\s+)?"
    rf"(patient|he|she|they|it|participant|subject|[0-9a-f]{{8}})\b{_W}"
    r"(join|enrol\w*|enroll\w*|participate|qualify|take\s+part|be\s+(enrolled|included|recruited|accepted))\b",
    r"\bqualif(y|ies|ied)\b",
    rf"\b(is|are|would)\b{_W}(a\s+)?(good\s+|suitable\s+|right\s+)?(candidate|fit)\b",
    r"\bmeets?\s+(all\s+(of\s+)?)?(the\s+)?((eligibility|inclusion|entry|trial|study)\s+)?(criteria|requirements)\b",
]
EXPLANATION_LEAD = r"^\W*(why|how\s+come|explain|what|which)\b"
NOT_EXPLANATION = [
    r"^\W*(what|which)\s+(other\s+)?(trials?|stud(y|ies))\b",   # "which trials is he eligible for?"
    r"\b(whether|if)\b",                                         # "explain whether she is eligible"
    r"\b((in)?eligible|qualif\w*)\s+for\W*$",                    # "what is she eligible for?"
]
_REQUEST_RE = [re.compile(p, re.IGNORECASE) for p in DECISION_REQUEST_PATTERNS]
_WORD_RE = [re.compile(p, re.IGNORECASE) for p in DECISION_WORD_PATTERNS]
_LEAD_RE = re.compile(EXPLANATION_LEAD, re.IGNORECASE)
_NOT_EXPLANATION_RE = [re.compile(p, re.IGNORECASE) for p in NOT_EXPLANATION]

DECISION_PATTERNS = [
    r"\b(in)?eligible\b",
    r"\bineligibility\b",   # "eligibility" alone is not flagged: the decline message itself uses it
    r"\bqualif(y|ies|ied)\s+for\b",
    rf"\b(should|can|could|may|ok\s+to|okay\s+to|fine\s+to|safe\s+to|ready\s+to|recommend\w*|suggest\w*)\b{_W}"
    r"(enrol|enroll|enrolled|enrolling|recruit|recruited|randomi[sz]e|randomi[sz]ed)\b",
    r"\b(is|are)\s+(a\s+)?(good\s+|suitable\s+)?(candidate|fit)\s+for\b",
    r"\bmeets\s+(all\s+)?(of\s+)?(the\s+)?(eligibility|inclusion)\s+criteria\b",
]
_DECISION_RE = [re.compile(p, re.IGNORECASE) for p in DECISION_PATTERNS]

_QUOTED_RE = re.compile(r'"([^"\n]+)"|“([^”\n]+)”')   # straight or curly double quotes


def is_explanation_question(question):
    """Asks why or what about a result ("why is this patient ineligible for NCT07083336?")."""
    q = question or ""
    return bool(_LEAD_RE.search(q)) and not any(r.search(q) for r in _NOT_EXPLANATION_RE)


def is_eligibility_question(question):
    """Asks for a decision. A why or what question about a result is not one, even if it says "eligible"."""
    q = question or ""
    if any(r.search(q) for r in _REQUEST_RE):
        return True
    return any(r.search(q) for r in _WORD_RE) and not is_explanation_question(q)


def quoted_strings(text):
    """The strings inside straight or curly double quotes, in order."""
    return [a or b for a, b in _QUOTED_RE.findall(text or "")]


PUNCTUATION_NAMES = {".": "full stop", ",": "comma", ";": "semicolon", ":": "colon"}


def trailing_punctuation(quote, texts):
    """If the quote is word for word once its trailing . , ; : are removed, the names of the removed marks
    (for the repair message); otherwise None. The check itself stays exact."""
    core = quote.rstrip("".join(PUNCTUATION_NAMES))
    if core == quote or not core or not any(core in t for t in texts):
        return None
    return [PUNCTUATION_NAMES[ch] for ch in quote[len(core):]]


def _punctuation_message(where, quote, marks):
    what = " and ".join(dict.fromkeys(marks))
    return (f'{where}"{quote}" is word for word except the {what} at its end: remove the {what} inside the '
            f"quotes (put sentence punctuation after the closing quote)")


def check_citations(draft, criteria, allowed=()):
    """draft: AgentDraft. criteria: {nct_id: {line_no: text}} from get_criteria, for the trials in scope.
    allowed: other verbatim strings an in-text quote may copy (match_patient reasons and rollups).
    -> list of failure messages; empty when every quote is word for word."""
    failures = []
    for c in draft.citations:
        lines = criteria.get(c.nct_id)
        if lines is None:
            failures.append(f"{c.nct_id} line {c.line_no}: this trial is not part of the question")
        elif c.line_no not in lines:
            failures.append(f"{c.nct_id} line {c.line_no}: there is no criteria line {c.line_no}")
        elif c.quote not in lines[c.line_no]:
            marks = trailing_punctuation(c.quote, [lines[c.line_no]])
            failures.append(_punctuation_message(f"{c.nct_id} line {c.line_no}: ", c.quote, marks) if marks else
                            f'{c.nct_id} line {c.line_no}: "{c.quote}" is not word for word in that line')
    texts = [t for lines in criteria.values() for t in lines.values() if t] + [a for a in allowed if a]
    for q in quoted_strings(draft.answer):
        if not any(q in t for t in texts):
            marks = trailing_punctuation(q, texts)
            failures.append(_punctuation_message("quoted in the answer: ", q, marks) if marks else
                            f'"{q}" (quoted in the answer) is not word for word in the criteria')
    return failures


def decision_language(draft):
    """Phrases in the agent's own words that state a decision. Text inside double quotes is removed
    first; citation quotes are not part of the answer text. -> the offending phrases (empty: none)."""
    text = _QUOTED_RE.sub(" ", draft.answer or "")
    return [m.group(0) for r in _DECISION_RE for m in r.finditer(text)]


def states_number(text, n):
    """True if the number n appears in the text in digits, as a whole number ("20", not "120" or "2.0")."""
    return re.search(rf"(?<![\d.,]){n}(?![\d]|[.,]\d)", text or "") is not None


ROLLUP_WORDS = ("excluded", "possible_needs_info", "possible_match", "no_rules")   # match.ROLLUPS
_NUMBER_WORDS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen twenty".split())} | {"thirty": 30}
_NUM = r"(\d+|" + "|".join(_NUMBER_WORDS) + r")"
_ROLL = r"(" + "|".join(ROLLUP_WORDS) + r")"
_LINK = r"(?:(?:trials?|are|is|show|shows|have|has|were|was|rollup|of|them|with|a)\s+){0,3}"
_NCT = r"NCT\d{8}"
# the three sentence patterns rollup_claims recognises; anything else is not read as a claim
_COUNT_RE = re.compile(rf"(?<![\w.,])(?<!line )(?<!lines )(?<!age ){_NUM}\s+{_LINK}{_ROLL}\b",
                       re.IGNORECASE)                                     # "17 show possible_needs_info", not "line 45 is"
_TRIAL_RE = re.compile(rf"\b({_NCT})\s+(?:(?:is|was|has|shows|rolled|up|to|rollup|of|marked|as|a)\s+){{1,4}}"
                       rf"{_ROLL}\b", re.IGNORECASE)                                       # "NCT05893030 is excluded"
_ROLLUP_FOR_RE = re.compile(rf"\b{_ROLL}\s+for\s+({_NCT})\b", re.IGNORECASE)            # "excluded for NCT07083336"
_LIST_RE = re.compile(rf"\b{_ROLL}\s*:\s*({_NCT}(?:\s*(?:,\s*(?:and\s+)?|\s+and\s+){_NCT})*)",
                      re.IGNORECASE)                                                        # "possible_needs_info: NCT1, NCT2 and NCT3"


def _number(token):
    return int(token) if token.isdigit() else _NUMBER_WORDS[token.lower()]


def rollup_claims(answer, match, hidden_ids=()):
    """Claims about rollups in the agent's own words that disagree with match_patient. -> failure messages.

    Conservative: only three sentence patterns are read, and text inside double quotes is skipped.
        "<number> [trials / are / is / show / have / ...] <rollup>"   a count; it must equal the count of that
                                     rollup over all trials, over the trials without per-rule detail
                                     (hidden_ids, as the <coverage> line gives them) or over the trials in detail
        "NCTxxxxxxxx [is / was / has / shows / rolled up to / marked as] <rollup>",
        "<rollup> for NCTxxxxxxxx", "<rollup>: NCTx, NCTy and NCTz"
                                     each named trial must have that rollup (a trial not in match_patient's output
                                     is not checked)
    Other misstatements are not caught."""
    text = _QUOTED_RE.sub(" ", answer or "")
    trials = {t["nct_id"]: t["rollup"] for t in match["trials"]}
    hidden = set(hidden_ids)

    def count(roll, ids):
        return sum(1 for n, r in trials.items() if r == roll and n in ids)

    totals = {r: count(r, trials) for r in ROLLUP_WORDS}
    correct = "; ".join(
        f"{totals[r]} {r}" + (f" ({', '.join(sorted(n for n, x in trials.items() if x == r))})" if totals[r] <= 10
                               else "") for r in ROLLUP_WORDS if totals[r])
    tail = f". match_patient gives: {correct}"
    failures = []
    for m in _COUNT_RE.finditer(text):
        n, roll = _number(m.group(1)), m.group(2).lower()
        allowed = {totals[roll], count(roll, hidden), count(roll, set(trials) - hidden)}
        if n not in allowed:
            failures.append(f'"{m.group(0)}" says {n} {roll}, but match_patient gives {totals[roll]} {roll}{tail}')
    named = [(m.group(0), m.group(1).upper(), m.group(2).lower()) for m in _TRIAL_RE.finditer(text)]
    named += [(m.group(0), m.group(2).upper(), m.group(1).lower()) for m in _ROLLUP_FOR_RE.finditer(text)]
    for m in _LIST_RE.finditer(text):
        named += [(m.group(0), nct.upper(), m.group(1).lower()) for nct in re.findall(_NCT, m.group(2))]
    for claim, nct, roll in named:
        if nct in trials and trials[nct] != roll:
            failures.append(f'"{claim}" says {nct} is {roll}, but match_patient gives {nct} {trials[nct]}{tail}')
    return list(dict.fromkeys(failures))


def outcome_summary(match):
    """match: match_patient output (dict). One line per trial; every value is copied from it."""
    return "\n".join(f"{t['nct_id']}: {t['rollup']} ({t['n_pass']} pass, {t['n_fail']} fail, "
                     f"{t['n_unknown']} unknown); {t['evidence']}" for t in match["trials"])


def missing_information(match, nct_ids=None):
    """What to collect next: every rule match_patient left unknown, in the given trials (None: all)."""
    out = []
    for t in match["trials"]:
        if nct_ids is not None and t["nct_id"] not in nct_ids:
            continue
        for r in t.get("rule_results") or []:
            if r["outcome"] == "unknown":
                out.append(MissingFact(nct_id=t["nct_id"], line_no=r["line_no"], rule_index=r["rule_index"],
                                       field=r["field"], quote=r["source_span"], reason=r["reason"]))
    return sorted(out, key=lambda f: (f.nct_id, f.line_no, f.rule_index))
