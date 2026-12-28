"""Every error of the API has one shape:

    {"error": {"code": "RATE_LIMITED", "message": "<Vietnamese>", "retry_after": 30}}

`code` is stable and is what the UI switches on; `message` can be shown as is. Internal
details (exception text, SQL, provider messages) go to the log, never to the client, and
the question goes to neither.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException

from app import metrics
from app.providers import (
    LLMError,
    LLMQuotaExceededError,
    LLMRateLimitError,
    LLMSchemaError,
)
from app.rag.guard import LLMBudgetExceededError, LLMDeadlineError
from app.rag.retrieval import EmbeddingMismatchError
from app.rag.schemas import MAX_QUESTION_CHARS

log = logging.getLogger(__name__)

# code -> (HTTP status, Vietnamese message)
CODES: dict[str, tuple[int, str]] = {
    "QUESTION_EMPTY": (422, "Vui lòng nhập câu hỏi."),
    "QUESTION_TOO_LONG": (
        422,
        f"Câu hỏi quá dài. Vui lòng rút gọn còn tối đa {MAX_QUESTION_CHARS} ký tự.",
    ),
    "INVALID_REQUEST": (422, "Dữ liệu gửi lên không hợp lệ."),
    "BODY_TOO_LARGE": (413, "Dữ liệu gửi lên quá lớn."),
    "RATE_LIMITED": (429, "Bạn gửi quá nhiều yêu cầu. Vui lòng chờ một lát rồi thử lại."),
    "DAILY_BUDGET_EXHAUSTED": (
        429,
        "Hệ thống đã dùng hết lượt trả lời trong 24 giờ qua. Vui lòng quay lại sau. "
        "Bạn vẫn có thể tra cứu nguyên văn từng Điều.",
    ),
    "LLM_QUOTA_EXHAUSTED": (
        429,
        "Dịch vụ AI đã hết hạn mức trong ngày. Vui lòng quay lại sau. "
        "Bạn vẫn có thể tra cứu nguyên văn từng Điều.",
    ),
    "LLM_BUSY": (503, "Dịch vụ AI đang bị giới hạn tốc độ. Vui lòng thử lại sau ít phút."),
    "LLM_BAD_OUTPUT": (502, "Dịch vụ AI trả kết quả sai định dạng. Vui lòng thử lại."),
    "LLM_ERROR": (502, "Không gọi được dịch vụ AI. Vui lòng thử lại sau."),
    "TIMEOUT": (504, "Hệ thống trả lời quá lâu nên đã dừng. Vui lòng thử lại."),
    "SERVER_BUSY": (503, "Hệ thống đang xử lý nhiều câu hỏi. Vui lòng thử lại sau ít giây."),
    "STARTING": (503, "Hệ thống đang khởi động. Vui lòng thử lại sau ít phút."),
    "DB_UNAVAILABLE": (503, "Không truy cập được dữ liệu luật. Vui lòng thử lại sau."),
    "STORE_MISMATCH": (503, "Dữ liệu tra cứu chưa sẵn sàng. Vui lòng thử lại sau."),
    "ARTICLE_NOT_FOUND": (404, "Không có Điều này trong Bộ luật Lao động."),
    "NOT_FOUND": (404, "Không tìm thấy địa chỉ này."),
    "INTERNAL": (500, "Hệ thống gặp lỗi. Vui lòng thử lại sau."),
}

for _code in CODES:  # so that the first error of a kind counts as an increase
    metrics.ERRORS.labels(_code)


class ApiError(Exception):
    def __init__(self, code: str, *, retry_after: int | None = None) -> None:
        self.status, self.message = CODES[code]
        self.code = code
        self.retry_after = retry_after
        super().__init__(code)

    def response(self) -> JSONResponse:
        metrics.ERRORS.labels(self.code).inc()
        body: dict = {"code": self.code, "message": self.message}
        headers = {}
        if self.retry_after is not None:
            body["retry_after"] = self.retry_after
            headers["Retry-After"] = str(self.retry_after)
        return JSONResponse({"error": body}, status_code=self.status, headers=headers)


def from_llm(e: LLMError) -> ApiError:
    """LLM failures are errors, never refusals: the question was not judged."""
    if isinstance(e, LLMBudgetExceededError):
        return ApiError("DAILY_BUDGET_EXHAUSTED", retry_after=e.retry_after)
    if isinstance(e, LLMDeadlineError):
        return ApiError("TIMEOUT")
    if isinstance(e, LLMQuotaExceededError):
        return ApiError("LLM_QUOTA_EXHAUSTED")
    if isinstance(e, LLMRateLimitError):
        return ApiError("LLM_BUSY", retry_after=60)
    if isinstance(e, LLMSchemaError):
        return ApiError("LLM_BAD_OUTPUT")
    return ApiError("LLM_ERROR")


def from_validation(e: RequestValidationError) -> ApiError:
    for err in e.errors():
        if tuple(err["loc"]) == ("body", "question"):
            if err["type"] == "string_too_long":
                return ApiError("QUESTION_TOO_LONG")
            if err["type"] in ("string_too_short", "missing", "question_empty"):
                return ApiError("QUESTION_EMPTY")
    return ApiError("INVALID_REQUEST")


def install(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api(_: Request, e: ApiError) -> JSONResponse:
        return e.response()

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, e: RequestValidationError) -> JSONResponse:
        return from_validation(e).response()

    @app.exception_handler(LLMError)
    async def _llm(_: Request, e: LLMError) -> JSONResponse:
        # Limits only: other provider messages could quote the request.
        detail = str(e) if isinstance(e, (LLMQuotaExceededError, LLMRateLimitError)) else ""
        log.error("LLM failure: %s %s", type(e).__name__, detail)
        return from_llm(e).response()

    @app.exception_handler(EmbeddingMismatchError)
    async def _mismatch(_: Request, e: EmbeddingMismatchError) -> JSONResponse:
        log.error("store mismatch: %s", e)
        return ApiError("STORE_MISMATCH").response()

    @app.exception_handler(SQLAlchemyError)
    async def _db(_: Request, e: SQLAlchemyError) -> JSONResponse:
        log.error("database failure: %s", type(e).__name__)
        return ApiError("DB_UNAVAILABLE").response()

    @app.exception_handler(HTTPException)
    async def _http(_: Request, e: HTTPException) -> JSONResponse:
        code = "NOT_FOUND" if e.status_code == 404 else "INVALID_REQUEST"
        r = ApiError(code).response()
        r.status_code = e.status_code
        return r

    @app.exception_handler(Exception)
    async def _any(_: Request, e: Exception) -> JSONResponse:
        log.error("unexpected failure: %s", type(e).__name__)
        return ApiError("INTERNAL").response()
