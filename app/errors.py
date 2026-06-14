"""
The single error envelope used by every endpoint (Execution PRD section 12).

Every non-2xx response is `{ "error": { "code", "message", "details" } }`. Code paths raise
ApiError with a machine code; main.py turns it into that envelope. This keeps error handling
uniform and the frontend's error rendering trivial.
"""
from __future__ import annotations


class ApiError(Exception):
    def __init__(self, code: str, message: str, status: int = 400, details: dict | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.details = details or {}


def not_found(what: str) -> ApiError:
    return ApiError("NOT_FOUND", f"{what} not found", status=404)


def invalid_transition(message: str) -> ApiError:
    return ApiError("INVALID_STATE_TRANSITION", message, status=409)


def llm_unavailable(message: str) -> ApiError:
    return ApiError("LLM_UNAVAILABLE", message, status=503,
                    details={"hint": "Set ANTHROPIC_API_KEY or run with DEMO_MODE=replay."})
