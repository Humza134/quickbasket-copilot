"""FastAPI factory for customer-only QuickBasket sessions."""
import hashlib
import secrets
import time
from pathlib import Path
from threading import Lock
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Security
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.security import APIKeyHeader
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from copilot import config
from copilot.agent import REFUSAL
from copilot.customer_agent import (
    apology, build_customer_agent, chat_once, check_login, load_customers, open_ticket,
)
from copilot.knowledge import HelpSearch
from copilot.logs import customer_event, log_event, redact_credentials
from copilot.safety import check_input
from copilot.store import Store
from copilot.tickets import TicketDesk, detect_handover


class Login(BaseModel):
    customer_id: str
    last4: Any = None


class Chat(BaseModel):
    chat_id: str
    message: str


def create_app(model: Any = None, store: Store | None = None, desk: Any = None,
               search: Any = None, customers: dict | None = None,
               log_path: str = "logs/copilot.jsonl", frontend_origin: str | None = None,
               max_messages: int | None = None) -> FastAPI:
    settings = config.backend_settings()
    if model is None:
        model = config.get_model()
    if store is None:
        store = Store(db_path=settings["DB_PATH"])
    if desk is None:
        desk = TicketDesk(settings["DB_PATH"])
    if search is None:
        search = HelpSearch(config.get_vector_client(), config.get_embeddings(),
                            config.help_index_name(), float(settings["MIN_SCORE"]))
    if customers is None:
        customers = load_customers()
    if frontend_origin is None:
        frontend_origin = settings["FRONTEND_ORIGIN"]
    if frontend_origin == "*":
        raise ValueError("FRONTEND_ORIGIN must name a single website")
    if max_messages is None:
        max_messages = int(settings["MAX_MESSAGES_PER_10_MIN"])
    ttl = int(settings["SESSION_TTL_SECONDS"].strip() or 0)
    if ttl < 0:
        raise ValueError("SESSION_TTL_SECONDS must be zero or positive")
    agent = build_customer_agent(model, store, desk, search, customers, log_path=log_path)
    app = FastAPI()
    web = Path(__file__).resolve().parents[1] / "web"
    app.mount("/static", StaticFiles(directory=web), name="static")

    @app.get("/", include_in_schema=False)
    def homepage() -> FileResponse:
        return FileResponse(web / "index.html")

    app.add_middleware(CORSMiddleware, allow_origins=[frontend_origin],
                       allow_methods=["POST", "GET"], allow_headers=["Authorization", "Content-Type"])

    lock = Lock()
    sessions: dict[bytes, tuple[str, float | None]] = {}
    failures: dict[str, list[float]] = {}
    messages: dict[str, list[float]] = {}
    turn_locks = [Lock() for _ in range(64)]

    def session_key(token: str) -> bytes:
        return hashlib.sha256(token.encode()).digest()

    session_header = APIKeyHeader(
        name="Authorization", scheme_name="CustomerSession", auto_error=False,
        description="Paste the token from POST /api/login without quotes. A Bearer prefix is optional.",
    )
    unauthorized = {401: {"description": "Missing, invalid, expired or revoked session token."}}

    def authenticate(authorization: str | None = Security(session_header)) -> tuple[str, bytes]:
        parts = (authorization or "").split()
        if len(parts) == 2 and parts[0].lower() == "bearer":
            token = parts[1]
        elif len(parts) == 1:
            token = parts[0]
        else:
            raise HTTPException(401, "Please log in again.")
        key = session_key(token)
        with lock:
            session = sessions.get(key)
            if session and session[1] is not None and time.time() >= session[1]:
                sessions.pop(key)
                session = None
        if session is None:
            raise HTTPException(401, "Please log in again.")
        return session[0], key

    def rate_limit(owner: str, chat_id: str | None = None) -> None:
        log_event(log_path, "rate_limited", "WARNING", customer_id=owner, chat_id=chat_id)
        raise HTTPException(429, "Sorry, please try again in a few minutes.")

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.post("/api/login")
    def login(body: Login) -> dict:
        owner = body.customer_id
        with lock:
            now = time.time()
            attempts = failures.get(owner, [])
            if len(attempts) >= 5 and attempts[-1] > now - 600:
                rate_limit(owner)
            valid = check_login(customers, owner, body.last4)
            log_event(log_path, "login", "INFO" if valid else "WARNING",
                      customer_id=owner, chat_id=None, ok=valid)
            if not valid:
                failures[owner] = [t for t in attempts if t > now - 600] + [now]
                if len(failures[owner]) >= 5:
                    rate_limit(owner)
                raise HTTPException(401, "Wrong customer ID or digits.")
            failures.pop(owner, None)
            token = "qb_session_" + secrets.token_urlsafe(32)
            sessions[session_key(token)] = (owner, time.time() + ttl if ttl else None)
        return dict(token=token, customer_id=owner, name=customers[owner]["name"])

    @app.post("/api/logout", responses=unauthorized)
    def logout(session: tuple = Depends(authenticate)) -> dict:
        with lock:
            sessions.pop(session[1], None)
        log_event(log_path, "logout", customer_id=session[0], chat_id=None)
        return {"ok": True}

    @app.get("/api/tickets", responses=unauthorized)
    def tickets(session: tuple = Depends(authenticate)) -> dict:
        try:
            return {"tickets": desk.for_customer(session[0])}
        except Exception:
            log_event(log_path, "error", "ERROR", customer_id=session[0], chat_id=None, where="tickets")
            raise HTTPException(503, apology("")) from None

    def answer(owner: str, body: Chat) -> dict:
        text = redact_credentials(body.message)
        ticket = None
        try:
            reason = detect_handover(text) if check_input(text) is None else None
            if reason:
                result = open_ticket(desk, model, log_path, owner, reason, text,
                                     owned_orders=customers[owner]["order_ids"])
                if not result["ok"]:
                    raise RuntimeError("Handover unavailable")
                ticket = {k: result[k] for k in ("ticket_id", "status")}
            turn = chat_once(agent, owner, body.chat_id, text)
            ticket = ticket or turn["ticket"]
        except Exception:
            log_event(log_path, "error", "ERROR", where="chat")
            turn = dict(reply=apology(text), sources=[])
        if ticket and turn["reply"] != REFUSAL:
            promise = "Our team replies within 24 hours."
            reply = turn["reply"].removesuffix(promise).rstrip()
            turn["reply"] = f"{reply}\n{ticket['ticket_id']} ({ticket['status']}). {promise}"
        turn["ticket"] = ticket
        return dict(chat_id=body.chat_id, **turn)

    @app.post("/api/chat", responses=unauthorized)
    def chat(body: Chat, session: tuple = Depends(authenticate)) -> dict:
        owner = session[0]
        with lock:
            now = time.time()
            recent = [t for t in messages.get(owner, []) if t > now - 600]
            if len(recent) >= max_messages:
                rate_limit(owner, body.chat_id)
            messages[owner] = recent + [now]
        identity = customer_event.set((owner, body.chat_id))
        try:
            with turn_locks[hash((owner, body.chat_id)) % len(turn_locks)]:
                return answer(owner, body)
        finally:
            customer_event.reset(identity)

    return app
