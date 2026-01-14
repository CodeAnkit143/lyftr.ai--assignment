import time
import uuid
from fastapi import FastAPI, Request, HTTPException, Query
from fastapi.responses import JSONResponse, PlainTextResponse
from contextlib import asynccontextmanager
from typing import Optional
import hmac
import hashlib

from models import init_db, check_db_health
from storage import insert_message, get_messages, get_stats, message_exists
from logging_utils import setup_logger, log_request
from metrics import (
    increment_http_requests,
    increment_webhook_requests,
    observe_request_latency,
    generate_metrics
)
from config import settings
from pydantic import BaseModel, Field, field_validator
import re

logger = setup_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info(
        {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "level": "INFO", "message": "Application starting"})
    init_db()
    yield
    # Shutdown
    logger.info({"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "level": "INFO",
                 "message": "Application shutting down"})


app = FastAPI(lifespan=lifespan)


class WebhookMessage(BaseModel):
    message_id: str = Field(..., min_length=1)
    from_: str = Field(..., alias="from")
    to: str
    ts: str
    text: Optional[str] = Field(None, max_length=4096)

    @field_validator('from_', 'to')
    @classmethod
    def validate_e164(cls, v):
        if not re.match(r'^\+\d+$', v):
            raise ValueError('Must be in E.164 format (+ followed by digits)')
        return v

    @field_validator('ts')
    @classmethod
    def validate_timestamp(cls, v):
        if not re.match(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$', v):
            raise ValueError('Must be ISO-8601 UTC with Z suffix')
        return v


@app.middleware("http")
async def logging_middleware(request: Request, call_next):
    request_id = str(uuid.uuid4())
    request.state.request_id = request_id
    start_time = time.time()

    response = await call_next(request)

    latency_ms = (time.time() - start_time) * 1000

    log_data = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "level": "INFO",
        "request_id": request_id,
        "method": request.method,
        "path": request.url.path,
        "status": response.status_code,
        "latency_ms": round(latency_ms, 2)
    }

    # Add webhook-specific fields
    if hasattr(request.state, "webhook_log_data"):
        log_data.update(request.state.webhook_log_data)

    log_request(log_data)

    # Metrics
    increment_http_requests(request.url.path, response.status_code)
    observe_request_latency(latency_ms)

    return response


def verify_signature(body: bytes, signature: str) -> bool:
    expected = hmac.new(
        settings.WEBHOOK_SECRET.encode(),
        body,
        hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


@app.post("/webhook")
async def webhook(request: Request):
    # Read raw body
    body = await request.body()

    # Check signature
    signature = request.headers.get("X-Signature", "")
    if not verify_signature(body, signature):
        increment_webhook_requests("invalid_signature")
        request.state.webhook_log_data = {
            "message_id": None,
            "dup": False,
            "result": "invalid_signature"
        }
        logger.error({"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "level": "ERROR",
                      "message": "Invalid signature"})
        raise HTTPException(status_code=401, detail="invalid signature")

    # Parse and validate
    try:
        import json
        data = json.loads(body)
        message = WebhookMessage(**data)
    except Exception as e:
        increment_webhook_requests("validation_error")
        request.state.webhook_log_data = {
            "message_id": data.get("message_id") if 'data' in locals() else None,
            "dup": False,
            "result": "validation_error"
        }
        raise HTTPException(status_code=422, detail=str(e))

    # Check if duplicate
    is_duplicate = message_exists(message.message_id)

    if is_duplicate:
        increment_webhook_requests("duplicate")
        request.state.webhook_log_data = {
            "message_id": message.message_id,
            "dup": True,
            "result": "duplicate"
        }
    else:
        # Insert message
        insert_message(
            message.message_id,
            message.from_,
            message.to,
            message.ts,
            message.text
        )
        increment_webhook_requests("created")
        request.state.webhook_log_data = {
            "message_id": message.message_id,
            "dup": False,
            "result": "created"
        }

    return {"status": "ok"}


@app.get("/messages")
async def list_messages(
        limit: int = Query(50, ge=1, le=100),
        offset: int = Query(0, ge=0),
        from_: Optional[str] = Query(None, alias="from"),
        since: Optional[str] = Query(None),
        q: Optional[str] = Query(None)
):
    result = get_messages(
        limit=limit,
        offset=offset,
        from_filter=from_,
        since=since,
        query=q
    )
    return result


@app.get("/stats")
async def stats():
    return get_stats()


@app.get("/health/live")
async def health_live():
    return {"status": "ok"}


@app.get("/health/ready")
async def health_ready():
    if not settings.WEBHOOK_SECRET:
        raise HTTPException(status_code=503, detail="WEBHOOK_SECRET not set")

    if not check_db_health():
        raise HTTPException(status_code=503, detail="Database not ready")

    return {"status": "ready"}


@app.get("/metrics", response_class=PlainTextResponse)
async def metrics():
    return generate_metrics()