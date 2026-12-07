"""Enumerations shared by every SpecProof contract.

Frozen after milestone M1. Changing a value requires an ADR and a schema_version bump.
"""

from enum import StrEnum


class Verdict(StrEnum):
    """Outcome for one requirement against one document."""

    COMPLIES = "complies"  # verified evidence satisfies the requirement
    DEVIATES = "deviates"  # verified evidence contradicts the requirement
    MISSING = "missing"  # the document does not address the requirement
    NEEDS_REVIEW = "needs_review"  # not enough certainty; a person must decide
    NOT_APPLICABLE = "not_applicable"  # cannot be judged from product data (e.g. field tests)


class Severity(StrEnum):
    CRITICAL = "critical"  # ratings, listings, safety: a miss means re-fabrication
    MAJOR = "major"  # performance: efficiency, THD, temperature rise, sound
    MINOR = "minor"  # documentation, finish, nameplates


class DecidedBy(StrEnum):
    RULE = "rule"  # deterministic code comparison
    LLM = "llm"  # model vote on a qualitative requirement
    HUMAN = "human"  # a person set or overrode it
    NONE = "none"  # no decision possible (needs_review / not_applicable)


class Op(StrEnum):
    """How a requirement's target is compared with the provided value."""

    GE = "ge"
    LE = "le"
    GT = "gt"
    LT = "lt"
    EQ = "eq"
    BETWEEN = "between"  # provided value must lie in [target.value, target.value_max]
    ONE_OF = "one_of"  # provided text must match one of allowed_values (normalized)
    CONTAINS_ALL = "contains_all"  # provided must include every allowed_value (e.g. listings)
    EXISTS = "exists"  # a feature, statement or document must be present
    IS_TRUE = "is_true"  # a boolean feature must be affirmed
    SUPPORTS = "supports"  # provided capability range must include the required point/range
    QUALITATIVE = "qualitative"  # judged by model vote, never by a single call


class ReqCategory(StrEnum):
    ELECTRICAL_RATING = "electrical_rating"
    PERFORMANCE = "performance"
    SAFETY_LISTING = "safety_listing"
    CONSTRUCTION = "construction"
    ENVIRONMENTAL = "environmental"
    CONTROLS_MONITORING = "controls_monitoring"
    DOCUMENTATION = "documentation"
    TESTING = "testing"
    WARRANTY_SERVICE = "warranty_service"
    OTHER = "other"


class QuantityKind(StrEnum):
    """Physical kind of a quantity. Code never converts across kinds (e.g. kW <-> kVA)."""

    VOLTAGE = "voltage"
    CURRENT = "current"
    REAL_POWER = "real_power"
    APPARENT_POWER = "apparent_power"
    REACTIVE_POWER = "reactive_power"
    FREQUENCY = "frequency"
    TEMPERATURE = "temperature"
    RATIO = "ratio"  # percent, power factor, per-unit
    SOUND_LEVEL = "sound_level"  # dBA: compared only with dBA, never converted
    LENGTH = "length"
    MASS = "mass"
    TIME = "time"
    ENERGY = "energy"
    COUNT = "count"
    TEXT = "text"
    OTHER = "other"


class Qualifier(StrEnum):
    """How a value is stated. 'typical' never satisfies a guaranteed requirement on its own."""

    EXACT = "exact"
    MIN = "min"
    MAX = "max"
    UP_TO = "up_to"
    TYPICAL = "typical"
    NOMINAL = "nominal"
    RANGE = "range"
    UNSPECIFIED = "unspecified"


class Stamp(StrEnum):
    """Submittal review action codes (recommendation only; a person applies the stamp)."""

    A = "A"
    B = "B"
    C = "C"
    D = "D"


STAMP_LABELS: dict[Stamp, str] = {
    Stamp.A: "No exceptions taken",
    Stamp.B: "Make corrections noted",
    Stamp.C: "Revise and resubmit",
    Stamp.D: "Rejected",
}


class DocRole(StrEnum):
    SPEC = "spec"
    SUBMITTAL = "submittal"
    CATALOG = "catalog"  # manufacturer product data used by OrEqual
    PROPOSAL = "proposal"  # vendor proposal/bid used by compare_vendors
    OTHER = "other"


class BackCheckStatus(StrEnum):
    RESOLVED = "resolved"  # was deviates/missing, now complies
    UNRESOLVED = "unresolved"  # still deviates/missing
    REGRESSED = "regressed"  # was complies, now deviates/missing
    NOW_NEEDS_REVIEW = "now_needs_review"
    STILL_OK = "still_ok"
    NEW = "new"  # requirement not in the prior report


class SecurityFlagKind(StrEnum):
    INSTRUCTION_LIKE_TEXT = "instruction_like_text"  # e.g. "ignore previous instructions"
    HIDDEN_TEXT = "hidden_text"  # white-on-white or off-page text
    TINY_FONT = "tiny_font"  # text below a readable size
    OTHER = "other"


class LLMMode(StrEnum):
    LIVE = "live"  # call the provider, do not record
    RECORD = "record"  # call the provider and record responses
    REPLAY = "replay"  # only use recorded responses; fail on a miss
    AUTO = "auto"  # replay on hit, otherwise call and record


class ScopeClauseKind(StrEnum):
    EXCLUSION = "exclusion"
    CLARIFICATION = "clarification"
    ASSUMPTION = "assumption"
    DEVIATION_STATEMENT = "deviation_statement"
