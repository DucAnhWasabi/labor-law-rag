from fastapi import APIRouter, HTTPException, Request

from app.providers import LLMError
from app.rag.pipeline import AskPipeline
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
    except LLMError as e:
        raise HTTPException(status_code=502, detail=f"Lỗi khi gọi mô hình ngôn ngữ: {e}") from None
