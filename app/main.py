"""FastAPI application.

Exposes a small JSON API plus a static chat UI:

  POST /chat    -> start (or continue) a conversation turn
  POST /resume  -> answer a clarifying question and continue
  GET  /        -> the chat UI
"""

import uuid

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from langchain_core.messages import HumanMessage
from langgraph.types import Command
from pydantic import BaseModel

from app.config import settings
from app.errors import ResearchAssistantError
from app.graph import graph
from app.observability import get_logger

app = FastAPI(title="Multi-Agent Research Assistant")
logger = get_logger(__name__)


class ChatRequest(BaseModel):
    message: str
    thread_id: str | None = None


class ResumeRequest(BaseModel):
    thread_id: str
    clarification: str


def _run(inputs: dict, thread_id: str) -> dict:
    config = {"configurable": {"thread_id": thread_id}}
    try:
        result = graph.invoke(inputs, config)
    except ResearchAssistantError as exc:
        logger.warning("request_failed_expected", extra={"thread_id": thread_id, "error": str(exc)})
        return {"status": "failed", "answer": exc.user_message, "thread_id": thread_id}
    except Exception as exc:
        logger.exception("request_failed_unexpected", extra={"thread_id": thread_id})
        return {
            "status": "failed",
            "answer": "Something went wrong while processing your request.",
            "thread_id": thread_id,
        }

    # If the clarity agent paused for input, surface its question.
    if isinstance(result, dict) and result.get("__interrupt__"):
        interrupt = result["__interrupt__"][0]
        question = interrupt.value.get("question", "Could you clarify your request?")
        return {"status": "needs_clarification", "question": question, "thread_id": thread_id}

    answer = result["messages"][-1].content
    # Surface research metadata so the UI can display source links and token usage.
    response: dict = {"status": "complete", "answer": answer, "thread_id": thread_id}
    if result.get("sources"):
        response["sources"] = result["sources"]
    if result.get("estimated_total_tokens"):
        response["estimated_total_tokens"] = result["estimated_total_tokens"]
    if result.get("confidence_score") is not None:
        response["confidence_score"] = result["confidence_score"]
    return response


@app.post("/chat")
def chat(req: ChatRequest) -> dict:
    if not req.message.strip():
        raise HTTPException(status_code=400, detail="message cannot be empty")
    thread_id = req.thread_id or str(uuid.uuid4())
    inputs = {"messages": [HumanMessage(content=req.message)], "attempts": 0}
    logger.info("chat_request", extra={"thread_id": thread_id, "message_len": len(req.message)})
    return _run(inputs, thread_id)


@app.post("/resume")
def resume(req: ResumeRequest) -> dict:
    if not req.clarification.strip():
        raise HTTPException(status_code=400, detail="clarification cannot be empty")
    logger.info("resume_request", extra={"thread_id": req.thread_id})
    # Continue the conversation now that the user has clarified.
    return _run(Command(resume=req.clarification), req.thread_id)


app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/health")
def health() -> dict:
    """Readiness probe: confirms the graph compiled and the app is reachable."""
    return {"status": "ok", "mock_mode": settings.mock_mode}


@app.get("/")
def index() -> FileResponse:
    return FileResponse("static/index.html")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=True)
