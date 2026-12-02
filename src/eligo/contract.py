"""Part 4, step 1: the rule contract for one criteria line.

The LLM never decides eligibility. For one line of `criteria_lines` it returns JSON
of exactly this shape:

    {"rules": [Rule, ...], "decline": Decline | null}

validate_output(raw_json, clean_text) either accepts that output (Accepted) or
refuses it with exactly one code (Refused):

    unknown_field          a rule's field is not in the closed CATALOG
    bad_unit               a unit is missing, not allowed, or given where the field takes none
    span_not_found         a source_span is not a verbatim substring of the line's clean_text
    both_rule_and_decline  the output has rules and a decline at the same time
    malformed              invalid JSON; a missing, extra or wrong-typed key; an op the field
                           does not allow; confidence outside 0 to 1; or no rules and no decline

When several problems are present, the code is chosen by this priority:
both_rule_and_decline > unknown_field > bad_unit > malformed > span_not_found.

Design notes:
- Polarity comes from the line's `section` (inclusion or exclusion), never from the
  rule. A rule states what the line says; the matching step applies the section.
- condition_absent is only for lines that literally say "no X". An exclusion line
  "Active hepatitis B" is condition_present under section exclusion.
- nct_id, source_line, prompt_version and model_id are attached by the extraction
  step and never taken from LLM output. Every model forbids extra keys, so an output
  that contains them is refused as malformed.
- A range ("18 to 80 years") is two rules (gte and lte); there is no `between`.
- confidence is required (0 to 1 inclusive). The contract sets no threshold; review
  routing decides what is low.
- Units are matched exactly (lowercase plural, for example "years").
- Lines outside the catalog (for example ECOG) are declined, not given a new field.

Known limit: lab_range requires a unit but does not yet check it against a list.
"""

import json
from dataclasses import dataclass
from typing import Annotated, Literal, get_args

from pydantic import (BaseModel, ConfigDict, Field, StrictFloat, StrictInt, StrictStr,
                      ValidationError, computed_field, model_validator)
from pydantic_core import PydanticCustomError

from eligo.flatten import AGE_UNITS

REFUSAL_CODES = ("unknown_field", "bad_unit", "span_not_found", "both_rule_and_decline", "malformed")

ANY_UNIT = "any"  # unit required, not yet checked against a list (known limit)
TIME_UNITS = frozenset({"years", "months", "weeks", "days"})
COMPARE_OPS = frozenset({"gte", "lte", "gt", "lt", "eq"})

# The closed catalog: the single place to extend later.
#   ops: operators allowed for the field
#   value: "number", "text" (free-text term or item), "sex" (male|female) or None (no value)
#   units: None (no unit), ANY_UNIT, or the allowed set
#   item / window: whether the key is required (True) or forbidden (False)
CATALOG = {
    "age": {"ops": COMPARE_OPS, "value": "number", "units": TIME_UNITS, "item": False, "window": False},
    "sex": {"ops": frozenset({"eq"}), "value": "sex", "units": None, "item": False, "window": False},
    "condition_present": {"ops": frozenset({"present"}), "value": "text", "units": None,
                          "item": False, "window": False},
    "condition_absent": {"ops": frozenset({"absent"}), "value": "text", "units": None,
                         "item": False, "window": False},
    "pregnancy": {"ops": frozenset({"present", "absent"}), "value": None, "units": None,
                  "item": False, "window": False},
    "lab_range": {"ops": COMPARE_OPS, "value": "number", "units": ANY_UNIT, "item": True, "window": False},
    # present: "Received X within N days"; absent: "No X within N days" (polarity stays literal)
    "medication_within": {"ops": frozenset({"present", "absent"}), "value": "text", "units": TIME_UNITS,
                          "item": False, "window": True},
    "procedure_within": {"ops": frozenset({"present", "absent"}), "value": "text", "units": TIME_UNITS,
                         "item": False, "window": True},
}

FieldName = Literal["age", "sex", "condition_present", "condition_absent", "pregnancy", "lab_range",
                    "medication_within", "procedure_within"]
Op = Literal["gte", "lte", "gt", "lt", "eq", "present", "absent"]
assert set(get_args(FieldName)) == set(CATALOG), "FieldName and CATALOG must list the same fields"
DeclineReason = Literal["out_of_catalog", "subjective", "administrative", "not_patient_criterion",
                        "ambiguous"]

AGE_UNIT_KEY = {"years": "year", "months": "month", "weeks": "week", "days": "day"}  # -> flatten.AGE_UNITS

Span = Annotated[StrictStr, Field(min_length=1)]


def _malformed(msg):
    return PydanticCustomError("malformed", msg)


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


class Rule(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    field: FieldName
    op: Op
    value: StrictInt | StrictFloat | StrictStr | None = None
    unit: StrictStr | None = None
    item: StrictStr | None = None
    window: Annotated[float, Field(strict=True, gt=0)] | None = None
    source_span: Span
    confidence: Annotated[float, Field(strict=True, ge=0, le=1)]

    @model_validator(mode="before")
    @classmethod
    def _catalog_and_unit(cls, data):
        """Field first (unknown_field), then unit (bad_unit). Wrong types fall through to malformed."""
        if not isinstance(data, dict) or not isinstance(data.get("field"), str):
            return data
        field = data["field"]
        if field not in CATALOG:
            raise PydanticCustomError("unknown_field", f"field {field!r} is not in the catalog")
        unit = data.get("unit")
        if unit is not None and not isinstance(unit, str):
            return data
        allowed = CATALOG[field]["units"]
        if allowed is None:
            ok = unit is None
        elif allowed == ANY_UNIT:
            ok = unit is not None and unit.strip() != ""
        else:
            ok = unit in allowed
        if not ok:
            raise PydanticCustomError("bad_unit", f"unit {unit!r} is not allowed for field {field!r}")
        return data

    @model_validator(mode="after")
    def _per_field_shape(self):
        spec = CATALOG[self.field]
        if self.op not in spec["ops"]:
            raise _malformed(f"op {self.op!r} is not allowed for field {self.field!r}")
        kind, v = spec["value"], self.value
        if kind == "number" and not _is_number(v):
            raise _malformed(f"field {self.field!r} needs a numeric value")
        if kind == "text" and not (isinstance(v, str) and v.strip()):
            raise _malformed(f"field {self.field!r} needs a non-empty text value")
        if kind == "sex" and v not in ("male", "female"):
            raise _malformed("sex value must be 'male' or 'female'")
        if kind is None and v is not None:
            raise _malformed(f"field {self.field!r} takes no value")
        if self.field == "age" and v < 0:
            raise _malformed("age value must not be negative")
        has_item = isinstance(self.item, str) and self.item.strip() != ""
        if spec["item"] != has_item or (self.item is not None and not has_item):
            raise _malformed(f"item is {'required' if spec['item'] else 'not allowed'} "
                             f"for field {self.field!r}")
        if spec["window"] != (self.window is not None):
            raise _malformed(f"window is {'required' if spec['window'] else 'not allowed'} "
                             f"for field {self.field!r}")
        return self

    @computed_field
    @property
    def value_years(self) -> float | None:
        """Age converted to years with the same table flatten.parse_age uses; None for other fields."""
        if self.field != "age":
            return None
        return round(self.value * AGE_UNITS[AGE_UNIT_KEY[self.unit]], 4)


class Decline(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    reason: DeclineReason
    source_span: Span


class LineOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    rules: list[Rule]
    decline: Decline | None

    @model_validator(mode="before")
    @classmethod
    def _not_both(cls, data):
        """Runs before the rules are validated, so a bad rule cannot hide this code."""
        if (isinstance(data, dict) and isinstance(data.get("rules"), list) and data["rules"]
                and data.get("decline") is not None):
            raise PydanticCustomError("both_rule_and_decline",
                                      "output has rules and a decline; it must have one or the other")
        return data

    @model_validator(mode="after")
    def _not_neither(self):
        if not self.rules and self.decline is None:
            raise _malformed("output has no rules and no decline")
        return self


@dataclass(frozen=True)
class Accepted:
    rules: tuple[Rule, ...]
    decline: Decline | None


@dataclass(frozen=True)
class Refused:
    code: str
    detail: str


def _pick_code(exc):
    """One code from a ValidationError, by fixed priority; any other error type is malformed."""
    errors = exc.errors()
    for code in ("both_rule_and_decline", "unknown_field", "bad_unit"):
        for e in errors:
            if e["type"] == code:
                return code, _describe(e)
    return "malformed", _describe(errors[0])


def _describe(err):
    loc = ".".join(str(p) for p in err["loc"])
    return f"{loc}: {err['msg']}" if loc else err["msg"]


def validate_output(raw_json, clean_text):
    """Validate the raw LLM output (a JSON string) for one line against that line's clean_text."""
    try:
        data = json.loads(raw_json)
    except (TypeError, ValueError) as e:
        return Refused("malformed", f"invalid JSON: {e}")
    try:
        out = LineOutput.model_validate(data)
    except ValidationError as e:
        return Refused(*_pick_code(e))
    spans = [(f"rules.{i}", r.source_span) for i, r in enumerate(out.rules)]
    if out.decline is not None:
        spans.append(("decline", out.decline.source_span))
    for where, span in spans:
        if span not in clean_text:
            return Refused("span_not_found", f"{where}.source_span {span!r} is not in clean_text")
    return Accepted(tuple(out.rules), out.decline)
