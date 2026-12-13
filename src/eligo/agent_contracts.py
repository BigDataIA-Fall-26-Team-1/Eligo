"""Part 7: the agent's contracts (what the LLM may return, and what the agent returns).

The agent explains Eligo's screening results to a clinical research coordinator. It never decides
eligibility: outcomes come only from the MCP tool match_patient, and code (not the LLM) fills
outcome_summary and missing_information.

    AgentDraft    what the LLM returns through its one forced tool call: answer text, citations,
                  and whether it declines. Nothing else; extra keys are refused.
    AgentAnswer   what eligo.agent.explain() returns: the draft's text and citations after the
                  citation and decision-language checks, plus the fields code fills:
                      run_id               joins the answer to its rows in the agent ledger
                      outcome_summary      one line per trial, copied from match_patient
                      missing_information  what to collect next: every rule match_patient left
                                           unknown, with its verbatim quote (a list, not a question
                                           put to the coordinator; the agent never waits for input)

Decline reasons (AgentAnswer.decline_reason; a refusal carries its code after the colon):
    eligibility_question      the question asks for a decision (declined before any tool or LLM call)
    tool_refused:<code>       an MCP tool refused: not_found, patient_deceased, not_extracted, ...
    tool_error                an MCP tool failed
    invalid_output            the LLM's output failed AgentDraft, also after the one repair
    citation_failed           a quote is not verbatim in get_criteria, also after the one repair
    decision_language         the answer states a decision ("is eligible"), also after the one repair
    rollup_mismatch           a count or rollup the answer states (in the sentence patterns agent_checks.
                              rollup_claims reads) disagrees with match_patient, also after the one repair
    coverage_not_stated       a question over every trial: the answer does not say how many trials it saw
                              without per-rule detail, also after the one repair
    out_of_scope              the LLM declined the question as outside what the agent explains
"""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from eligo.mcp_contracts import NctId

DECLINE_CODES = ("eligibility_question", "tool_refused", "tool_error", "invalid_output", "citation_failed",
                 "decision_language", "rollup_mismatch", "coverage_not_stated", "out_of_scope")

ELIGIBILITY_DECLINE_MESSAGE = (
    "Eligo does not decide eligibility; the coordinator decides. See the per-rule results from "
    "match_patient: pass, fail or unknown for each rule, each with the criterion it came from.")

DECLINE_MESSAGES = {
    "eligibility_question": ELIGIBILITY_DECLINE_MESSAGE,
    "tool_refused": "The screening data could not be read for this request: {detail}",
    "tool_error": "The screening data could not be read because a tool failed: {detail}",
    "invalid_output": ("No explanation is given: the agent's answer did not have the required form, also "
                       "after one repair. The per-rule results from match_patient are in outcome_summary."),
    "citation_failed": ("No explanation is given: the answer quoted criteria that are not word for word in the "
                        "trial's criteria, also after one repair. The per-rule results from match_patient "
                        "are in outcome_summary."),
    "decision_language": ("No explanation is given: the answer stated an eligibility decision, also after one "
                          "repair. Eligo does not decide eligibility; the coordinator decides."),
    "rollup_mismatch": ("No explanation is given: the answer stated rollups or rollup counts that disagree with "
                        "match_patient, also after one repair. The per-rule results from match_patient are in "
                        "outcome_summary."),
    "coverage_not_stated": ("No explanation is given: the answer did not say how many trials were shown without "
                            "per-rule detail, also after one repair. The per-rule results from match_patient are in "
                            "outcome_summary, and the unknown rules of every trial are in missing_information."),
    "out_of_scope": ("This question is outside what the agent explains: why a trial's rules passed, failed or "
                     "are unknown for this patient, and what to collect next."),
}
assert tuple(DECLINE_MESSAGES) == DECLINE_CODES


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Citation(_Model):
    """One quoted criterion. The quote must be a verbatim substring of that line's get_criteria text."""
    nct_id: NctId
    line_no: int = Field(ge=0)
    quote: str = Field(min_length=1)


class AgentDraft(_Model):
    """The LLM's only output (the input schema of its forced tool call)."""
    answer: str = Field(description="the explanation for the coordinator; empty only when declined")
    citations: list[Citation] = Field(default_factory=list,
                                      description="every criterion quoted in the answer, word for word")
    declined: bool = Field(False, description="true only if the question is outside what the agent explains")
    decline_reason: str | None = Field(None, description="one short sentence, only when declined")

    @model_validator(mode="after")
    def _consistent(self):
        if self.declined and not (self.decline_reason or "").strip():
            raise ValueError("decline_reason is required when declined is true")
        if not self.declined and not self.answer.strip():
            raise ValueError("answer must not be empty unless declined")
        return self


class MissingFact(_Model):
    """One rule match_patient left unknown: what to collect next. Every value is copied from match_patient."""
    nct_id: str
    line_no: int
    rule_index: int
    field: str
    quote: str = Field(description="the rule's source_span, verbatim")
    reason: str = Field(description="match_patient's reason, verbatim")


class AgentAnswer(_Model):
    run_id: str = Field(description="joins this answer to its rows in the agent ledger")
    answer: str
    citations: list[Citation]
    outcome_summary: str | None = Field(
        description="one line per trial, copied from match_patient; None if declined before screening")
    missing_information: list[MissingFact] = Field(
        description="what to collect next: the rules match_patient left unknown (filled by code)")
    declined: bool
    decline_reason: Annotated[str, Field(pattern=r"^(" + "|".join(DECLINE_CODES) + r")(:.+)?$")] | None = None

    @model_validator(mode="after")
    def _consistent(self):
        if self.declined != (self.decline_reason is not None):
            raise ValueError("decline_reason is required when declined is true, and only then")
        return self
