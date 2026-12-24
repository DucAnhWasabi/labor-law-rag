from fastapi import APIRouter, HTTPException, Request

from app.providers import (
    LLMError,
    LLMQuotaExceededError,
    LLMRateLimitError,
    LLMSchemaError,
)
from app.rag.pipeline import AskPipeline
from app.rag.retrieval import EmbeddingMismatchError
from app.rag.schemas import AskRequest, AskResponse

router = APIRouter(tags=["ask"])


def _pipeline(request: Request) -> AskPipeline:
    pipeline = getattr(request.app.state, "pipeline", None)
    if pipeline is None:
        raise HTTPException(
            status_code=503, detail="Hệ thống đang khởi động, vui lòng thử lại sau."
        )
    return pipeline


@router.post("/ask", response_model=AskResponse)
def ask(body: AskRequest, request: Request) -> AskResponse:
    pipeline = _pipeline(request)
    try:
        return pipeline.ask(body.question, body.as_of)
    except EmbeddingMismatchError as e:
        # Refuse to search a store whose vectors come from another embedding model.
        raise HTTPException(
            status_code=503, detail=f"Dữ liệu vector không khớp mô hình embedding: {e}"
        ) from None
    # LLM failures are errors, never refusals: the question was not judged.
    except LLMQuotaExceededError as e:
        raise HTTPException(
            status_code=429,
            detail=f"Đã hết hạn mức gọi mô hình ngôn ngữ trong ngày, vui lòng thử lại sau. ({e})",
        ) from None
    except LLMRateLimitError as e:
        raise HTTPException(
            status_code=503,
            detail=f"Mô hình ngôn ngữ đang bị giới hạn tốc độ, vui lòng thử lại sau. ({e})",
        ) from None
    except LLMSchemaError as e:
        raise HTTPException(
            status_code=502, detail=f"Mô hình ngôn ngữ trả kết quả sai định dạng. ({e})"
        ) from None
    except LLMError as e:
        raise HTTPException(status_code=502, detail=f"Lỗi khi gọi mô hình ngôn ngữ: {e}") from None
