"""FastAPI app. Run with:  uvicorn app.main:app --reload"""
import logging
import time

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator

from app import config, llm
from app.rag import ChatBot

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger("app")

app = FastAPI(title="NidusLab PDF Chatbot",
              description="Answers questions only from Machine_Learning_Essentials.pdf")


# ---------- request / response shapes ----------
class AskRequest(BaseModel):
    question: str = Field(..., max_length=1000)

    @field_validator("question")
    @classmethod
    def not_empty(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Question must not be empty.")
        return value


class Source(BaseModel):
    section: str
    page: int
    type: str      # text | table | figure | formula
    label: str     # "Table 3.5.1", "Figure 7.1.1" or ""


class AskResponse(BaseModel):
    answer: str
    sources: list[Source]


# ---------- load the bot once ----------
_bot: ChatBot | None = None
_load_error: str | None = None


def get_bot() -> ChatBot:
    global _bot, _load_error
    if _bot is None:
        try:
            _bot = ChatBot()
            _load_error = None
        except Exception as exc:  # index missing, file unreadable ...
            _load_error = str(exc)
            log.error("Could not load the index: %s", exc)
            raise HTTPException(status_code=503, detail=f"Chatbot is not ready: {exc}")
    return _bot


# ---------- endpoints ----------
@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest):
    bot = get_bot()
    start = time.perf_counter()
    try:
        result = bot.ask(request.question)
    except llm.LLMError as exc:
        log.error("LLM error: %s", exc)
        raise HTTPException(status_code=502, detail=f"The language model is not available: {exc}")
    log.info("Answered in %.1fs: %r", time.perf_counter() - start, request.question[:80])
    return result


@app.get("/health")
def health():
    ready = True
    try:
        get_bot()
    except HTTPException:
        ready = False
    return {"status": "ok" if ready else "not ready", "index_loaded": ready,
            "error": _load_error, "llm_key_set": bool(config.GEMINI_API_KEY)}


@app.get("/")
def home():
    """Simple web page for trying the chatbot in a browser (bonus)."""
    return FileResponse(config.ROOT / "static" / "index.html")
