#!/usr/bin/env python3
from __future__ import annotations

from datetime import datetime
from typing import List, Dict, Any, Optional
import asyncio
import os

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi import Header, Request, HTTPException
from pydantic import BaseModel

from ..domain.conversation import Message, ConversationWindow
from ..domain.identity import RMIdentity
from ..services.reasoner_service import ReasonerService
from ..workflows.rm_copy_graph import RMCopyGraph
from ..services.ingestion_service import IngestionService
from ..adapters.redis_client import RedisClient
from ..adapters.queue_client import QueueClient
from ..infrastructure.settings import load_settings
from ..services.instruction_composer import compose_instruction
from ..adapters.elevenlabs_client import ElevenLabsClient
from ..services.persistence_service import PersistenceService
from ..services.session_events import SessionBroadcaster

app = FastAPI(title="RM MVP API")

# Metrics and logging setup (observability MVP)
try:
    # Expose Prometheus metrics at /metrics
    from starlette_exporter import PrometheusMiddleware, handle_metrics

    app.add_middleware(PrometheusMiddleware)
    app.add_route("/metrics", handle_metrics)
except Exception:
    # If dependency missing at runtime, continue without metrics
    pass

try:
    # Structured JSON logging for uvicorn access and app logs
    import logging
    from pythonjsonlogger import jsonlogger

    logger = logging.getLogger()
    if not any(isinstance(h, logging.StreamHandler) for h in logger.handlers):
        handler = logging.StreamHandler()
        formatter = jsonlogger.JsonFormatter("%(asctime)s %(levelname)s %(name)s %(message)s")
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
except Exception:
    pass

reasoner = ReasonerService()
rm_copy = RMCopyGraph()
redis_client = RedisClient(load_settings().redis_url)
ingestion = IngestionService(window_size_seconds=4.0, redis_client=redis_client)
queue_client = QueueClient()
settings = load_settings()
persist = PersistenceService()
bus = SessionBroadcaster()

elevenlabs_enabled = os.getenv("ELEVENLABS_ENABLED", "false").lower() in ("1", "true", "yes")
elevenlabs_client = ElevenLabsClient() if elevenlabs_enabled else None


class MessageIn(BaseModel):
    session_id: str
    timestamp: datetime
    sender: str
    text: str
    metadata: Optional[Dict[str, Any]] = None


class WindowIn(BaseModel):
    session_id: str
    window_start: datetime
    window_end: datetime
    messages: List[MessageIn]


@app.get("/session/{session_id}")
async def session_page(session_id: str) -> HTMLResponse:
    html = f"""
<!doctype html>
<html>
<head><meta charset='utf-8'><title>Session {session_id}</title></head>
<body>
<h2>Session {session_id}</h2>
<pre id='log'></pre>
<script>
const log = document.getElementById('log');
const ws = new WebSocket(`ws://${{location.host}}/ws/{session_id}`);
ws.onmessage = (ev) => {{
  try {{
    const data = JSON.parse(ev.data);
    log.textContent += JSON.stringify(data, null, 2) + '\n\n';
  }} catch (e) {{ log.textContent += ev.data + '\n'; }}
}};
</script>
</body>
</html>
"""
    return HTMLResponse(html)


@app.get("/calls")
async def calls_page() -> HTMLResponse:
    html = """
<!doctype html>
<html>
<head>
  <meta charset='utf-8'>
  <meta name='viewport' content='width=device-width, initial-scale=1'/>
  <title>Start a Call</title>
  <style>
    body { font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; margin: 2rem; }
    .card { max-width: 520px; padding: 1.5rem; border: 1px solid #ddd; border-radius: 12px; }
    input { width: 100%; padding: 0.75rem; font-size: 1rem; border-radius: 8px; border: 1px solid #ccc; }
    button { margin-top: 0.75rem; padding: 0.6rem 1rem; font-size: 1rem; border-radius: 8px; border: 0; background: #2563eb; color: #fff; cursor: pointer; }
    button:disabled { background: #94a3b8; cursor: not-allowed; }
    pre { background: #0b1020; color: #cbd5e1; padding: 1rem; border-radius: 8px; overflow: auto; }
  </style>
  <script>
    async function startCall() {
      const phone = document.getElementById('phone').value.trim();
      const btn = document.getElementById('btn');
      const out = document.getElementById('out');
      btn.disabled = true;
      out.textContent = 'Requesting...';
      try {
        const qs = phone ? ('?phone=' + encodeURIComponent(phone)) : '';
        const resp = await fetch('/calls/start' + qs, { method: 'POST' });
        const data = await resp.json();
        out.textContent = JSON.stringify(data, null, 2);
      } catch (e) {
        out.textContent = String(e);
      } finally {
        btn.disabled = false;
      }
    }
  </script>
  </head>
  <body>
    <div class='card'>
      <h2>Start a Call</h2>
      <p>Enter a phone number in E.164 format (e.g. +447470367649). If left empty, the default <code>ELEVENLABS_OUTBOUND_NUMBER</code> will be used.</p>
      <input id='phone' type='tel' placeholder='+447470367649' />
      <button id='btn' onclick='startCall()'>Call Me</button>
      <h3>Result</h3>
      <pre id='out'></pre>
    </div>
  </body>
</html>
"""
    return HTMLResponse(html)


@app.websocket("/ws/{session_id}")
async def session_ws(ws: WebSocket, session_id: str) -> None:
    await ws.accept()
    await bus.subscribe(session_id, ws)
    try:
        while True:
            await ws.receive_text()  # keepalive; client doesn't need to send
    except WebSocketDisconnect:
        await bus.unsubscribe(session_id, ws)


@app.post("/analyze/window")
async def analyze_window(window: WindowIn) -> Dict[str, Any]:
    domain_msgs = [Message(**m.model_dump()) for m in window.messages]
    w = ConversationWindow(
        session_id=window.session_id,
        window_start=window.window_start,
        window_end=window.window_end,
        messages=domain_msgs,
    )
    identity = RMIdentity()
    result = await reasoner.analyze_window(w, identity)
    persist.save_window(w)
    persist.save_result(w.session_id, result)
    await _maybe_send_elevenlabs_signal(w.session_id, identity, result)
    await bus.broadcast_json(w.session_id, {"type": "window_result", "window_end": w.window_end.isoformat(), "result": result})
    return result


class RMTurnIn(BaseModel):
    rm_turn: str


@app.post("/rm-copy/update")
async def rm_copy_update(payload: RMTurnIn) -> Dict[str, Any]:
    identity = RMIdentity()
    result = await rm_copy.update_identity(payload.rm_turn, identity)
    return result


@app.post("/ingest/event")
async def ingest_event(event: MessageIn) -> Dict[str, Any]:
    msg = Message(**event.model_dump())
    closed, window = ingestion.add_event(msg)
    if not closed or window is None:
        return {"window_closed": False, "result": None}
    try:
        identity = RMIdentity()
        result = await reasoner.analyze_window(window, identity)
        persist.save_window(window)
        persist.save_result(window.session_id, result)
        await _maybe_send_elevenlabs_signal(window.session_id, identity, result)
        await bus.broadcast_json(window.session_id, {"type": "window_result", "window_end": window.window_end.isoformat(), "result": result})
        return {"window_closed": True, "result": result}
    except Exception as e:
        return {"window_closed": True, "error": str(e)}


@app.post("/ingest/flush/{session_id}")
async def ingest_flush(session_id: str) -> Dict[str, Any]:
    window = ingestion.flush(session_id)
    if window is None:
        return {"flushed": False, "result": None}
    try:
        identity = RMIdentity()
        result = await reasoner.analyze_window(window, identity)
        persist.save_window(window)
        persist.save_result(session_id, result)
        await _maybe_send_elevenlabs_signal(session_id, identity, result)
        await bus.broadcast_json(session_id, {"type": "window_result", "window_end": window.window_end.isoformat(), "result": result})
        return {"flushed": True, "result": result}
    except Exception as e:
        return {"flushed": True, "error": str(e)}


@app.post("/ingest/publish")
async def ingest_publish(event: MessageIn) -> Dict[str, Any]:
    # Publish to Service Bus topic if configured
    await queue_client.publish(None, event.model_dump())
    return {"published": True}


@app.post("/calls/start")
async def start_outbound_call(phone: Optional[str] = None) -> Dict[str, Any]:
    """Initiate an outbound call via ElevenLabs.

    - If ELEVENLABS_API_KEY is not set, runs in dry-run and returns a fake callId.
    - If phone is not provided, uses ELEVENLABS_OUTBOUND_NUMBER from settings.
    """
    client = elevenlabs_client or ElevenLabsClient()
    await client.connect()
    call_id = await client.start_outbound_call(phone)
    mode = "real" if bool(os.getenv("ELEVENLABS_API_KEY")) else "dry-run"
    target = phone or load_settings().elevenlabs_default_number
    return {"callId": call_id, "mode": mode, "target": target}


@app.post("/webhooks/elevenlabs")
async def elevenlabs_webhook(request: Request, x_elevenlabs_signature: Optional[str] = Header(None)) -> Dict[str, Any]:
    """Receive ElevenLabs transcripts/metadata and forward to ingestion.

    If ELEVENLABS_WEBHOOK_SECRET is configured, verify signature using HMAC-SHA256
    of the raw body with the shared secret and compare to the header value.
    Expected payload shape (example):
    {
      "session_id": "string",
      "timestamp": "iso8601",
      "sender": "customer|rm|agent",
      "text": "...",
      "metadata": { ... }
    }
    """
    body = await request.body()
    secret = settings.elevenlabs_webhook_secret
    if secret:
        import hmac
        import hashlib
        if not x_elevenlabs_signature:
            raise HTTPException(status_code=401, detail="Missing signature")
        mac = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(mac, x_elevenlabs_signature):
            raise HTTPException(status_code=401, detail="Invalid signature")

    try:
        data = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    # Map payload to our Message and ingest
    try:
        msg = Message(
            session_id=str(data.get("session_id") or data.get("call_id") or data.get("conversation_id") or "unknown"),
            timestamp=datetime.fromisoformat(data.get("timestamp")) if isinstance(data.get("timestamp"), str) else datetime.utcnow(),
            sender=str(data.get("sender") or data.get("role") or "customer"),
            text=str(data.get("text") or data.get("transcript") or data.get("message") or ""),
            metadata=data.get("metadata"),
        )
        closed, window = ingestion.add_event(msg)
        result: Optional[Dict[str, Any]] = None
        if closed and window is not None:
            identity = RMIdentity()
            result = await reasoner.analyze_window(window, identity)
            persist.save_window(window)
            persist.save_result(window.session_id, result)
            await _maybe_send_elevenlabs_signal(window.session_id, identity, result)
            await bus.broadcast_json(window.session_id, {"type": "window_result", "window_end": window.window_end.isoformat(), "result": result})
        return {"ok": True, "window_closed": bool(window), "result": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
async def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.on_event("startup")
async def startup_consumer() -> None:
    # Optionally start a background consumer for Service Bus subscription
    if settings.azure_service_bus_conn and settings.azure_service_bus_topic and settings.azure_service_bus_sub:
        async def handler_loop():
            async def _handler(data: dict) -> None:
                try:
                    msg = Message(
                        session_id=data["session_id"],
                        timestamp=datetime.fromisoformat(data["timestamp"]) if isinstance(data.get("timestamp"), str) else data["timestamp"],
                        sender=data["sender"],
                        text=data["text"],
                    )
                    closed, window = ingestion.add_event(msg)
                    if closed and window is not None:
                        identity = RMIdentity()
                        await reasoner.analyze_window(window, identity)
                except Exception:
                    # Swallow to keep consumer alive in MVP
                    pass
            await queue_client.consume_subscription(None, None, lambda d: asyncio.create_task(_handler(d)))
        asyncio.create_task(handler_loop())

    if elevenlabs_enabled and elevenlabs_client:
        await elevenlabs_client.connect()

async def _maybe_send_elevenlabs_signal(session_id: str, identity: RMIdentity, agent_results: Dict[str, Any]) -> None:
    if not (elevenlabs_enabled and elevenlabs_client):
        return
    try:
        payload = compose_instruction(identity, agent_results)
        await elevenlabs_client.send_signal(session_id, payload)
    except Exception:
        pass
