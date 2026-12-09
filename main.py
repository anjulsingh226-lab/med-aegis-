"""FastAPI server: POST /chat, GET /health. Also serves the web UI at /web."""
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import config, llm, service


@asynccontextmanager
async def lifespan(app: FastAPI):
    service.get_retriever()  # load documents at startup so errors show immediately
    yield


app = FastAPI(title="Guardrailed Health Chatbot", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.ALLOWED_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=config.MAX_QUESTION_CHARS)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "llm_enabled": llm.is_enabled(),
        "provider": config.LLM_PROVIDER,
        "chunks": len(service.get_retriever().chunks),
    }


_hits = defaultdict(deque)


def _rate_limit(request: Request) -> None:
    fwd = request.headers.get("x-forwarded-for", "")
    ip = fwd.split(",")[0].strip() or (request.client.host if request.client else "unknown")
    now, q = time.time(), _hits[ip]
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= config.RATE_LIMIT_PER_MIN:
        raise HTTPException(status_code=429, detail="Too many requests. Please wait a minute.")
    q.append(now)


@app.post("/chat")
def chat(req: ChatRequest, request: Request):
    _rate_limit(request)
    return service.answer_question(req.message)


@app.get("/", include_in_schema=False)
def root():
    if config.FRONTEND_DIR.exists():
        return RedirectResponse("/web/")
    return {"message": "Guardrailed Health Chatbot API. See /docs"}


if config.FRONTEND_DIR.exists():
    app.mount("/web", StaticFiles(directory=str(config.FRONTEND_DIR), html=True), name="web")
