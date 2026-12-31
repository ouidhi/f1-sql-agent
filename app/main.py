import logging

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field

from f1_agent.agent import ask

logger = logging.getLogger(__name__)
app = FastAPI(title="F1 Knowledge Agent")


# Models
class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=550)


class AskResponse(BaseModel):
    answer: str
    route: str
    sql: str | None = None
    error: str | None = None


# Endpoints
@app.get("/")
def read_root():
    return {"status": "Server is running"}


@app.head("/")
def read_root_head():
    return Response(status_code=200)


# sql alchemy maybe
# exception handler


@app.post("/ask", response_model=AskResponse)
def ask_question(body: AskRequest):
    try:
        result = ask(body.question, source="api")
    except Exception:
        logger.exception("Request Failed")
        raise HTTPException(503, "Agent is unavailable")
    return AskResponse(
        answer=result.get("answer") or "Sorry, could not answer your question.",
        route=result.get("route"),
        sql=result.get("sql"),
        error=result.get("error"),
    )
