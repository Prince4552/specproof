"""SpecProof errors. Every error maps to one `ErrorInfo.code` from docs/CONTRACTS.md."""

from __future__ import annotations

from typing import ClassVar

from specproof.contracts import ErrorInfo
from specproof.contracts.models import ErrorCode


class SpecProofError(Exception):
    """Base error. Subclasses fix the code and whether a retry may help."""

    code: ClassVar[ErrorCode] = "E_INTERNAL"
    retryable: ClassVar[bool] = False

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message

    def info(self) -> ErrorInfo:
        """The contract form sent to MCP clients."""
        return ErrorInfo(code=self.code, message=self.message, retryable=self.retryable)

    def __str__(self) -> str:
        return f"{self.code}: {self.message}"


class InvalidInputError(SpecProofError):
    code = "E_INVALID_INPUT"


class DocNotFoundError(SpecProofError):
    code = "E_DOC_NOT_FOUND"


class ParseFailedError(SpecProofError):
    code = "E_PARSE_FAILED"


class BudgetExceededError(SpecProofError):
    code = "E_BUDGET_EXCEEDED"


class LLMUnavailableError(SpecProofError):
    code = "E_LLM_UNAVAILABLE"
    retryable = True


class ReplayMissError(SpecProofError):
    code = "E_REPLAY_MISS"


class ContractViolationError(SpecProofError):
    code = "E_CONTRACT_VIOLATION"


class InternalError(SpecProofError):
    code = "E_INTERNAL"


ERRORS_BY_CODE: dict[str, type[SpecProofError]] = {
    cls.code: cls
    for cls in (
        InvalidInputError,
        DocNotFoundError,
        ParseFailedError,
        BudgetExceededError,
        LLMUnavailableError,
        ReplayMissError,
        ContractViolationError,
        InternalError,
    )
}
