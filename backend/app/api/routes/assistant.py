from fastapi import APIRouter

from app.api.deps import Assistant, Store
from app.schemas.assistant import AssistantAnswer, AssistantQuestion

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/ask", response_model=AssistantAnswer, summary="Ask the AI Energy Assistant")
def ask(body: AssistantQuestion, store: Store, assistant: Assistant) -> AssistantAnswer:
    return assistant.answer(store, body.question.strip(), body.market)
