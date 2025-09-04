#!/usr/bin/env python3
from __future__ import annotations

from datetime import datetime
from typing import List, Dict, Any, Optional
import asyncio
import os
import json
import httpx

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
  <title>ElevenLabs Call Manager</title>
  <style>
    body { font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; margin: 2rem; background: #f8fafc; }
    .container { max-width: 1200px; margin: 0 auto; }
    .card { background: white; padding: 1.5rem; border-radius: 12px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); margin-bottom: 1.5rem; }
    .header { text-align: center; margin-bottom: 2rem; }
    .header h1 { color: #1e293b; margin: 0; }
    .header p { color: #64748b; margin: 0.5rem 0 0 0; }
    
    .call-form { display: grid; grid-template-columns: 1fr auto; gap: 1rem; align-items: end; }
    input { padding: 0.75rem; font-size: 1rem; border-radius: 8px; border: 1px solid #cbd5e1; }
    button { padding: 0.75rem 1.5rem; font-size: 1rem; border-radius: 8px; border: 0; background: #2563eb; color: #fff; cursor: pointer; font-weight: 500; }
    button:hover { background: #1d4ed8; }
    button:disabled { background: #94a3b8; cursor: not-allowed; }
    
    .status { padding: 0.5rem 1rem; border-radius: 6px; font-weight: 500; margin: 1rem 0; }
    .status.success { background: #dcfce7; color: #166534; border: 1px solid #bbf7d0; }
    .status.error { background: #fee2e2; color: #991b1b; border: 1px solid #fecaca; }
    .status.info { background: #dbeafe; color: #1e40af; border: 1px solid #bfdbfe; }
    
    .logs { background: #0f172a; color: #e2e8f0; padding: 1rem; border-radius: 8px; font-family: 'Monaco', 'Menlo', monospace; font-size: 0.875rem; max-height: 400px; overflow-y: auto; }
    .log-entry { margin: 0.25rem 0; padding: 0.25rem 0; border-bottom: 1px solid #334155; }
    .log-time { color: #64748b; }
    .log-level { font-weight: bold; }
    .log-level.info { color: #38bdf8; }
    .log-level.success { color: #4ade80; }
    .log-level.error { color: #f87171; }
    .log-level.warning { color: #fbbf24; }
    
    .transcripts { margin-top: 1rem; }
    .transcript-entry { background: #f1f5f9; padding: 1rem; border-radius: 8px; margin: 0.5rem 0; border-left: 4px solid #3b82f6; }
    .transcript-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.5rem; }
    .transcript-sender { font-weight: 600; color: #1e40af; }
    .transcript-time { color: #64748b; font-size: 0.875rem; }
    .transcript-text { color: #1e293b; line-height: 1.5; }
    .transcript-metadata { margin-top: 0.5rem; padding: 0.5rem; background: #e2e8f0; border-radius: 4px; font-size: 0.875rem; color: #475569; }
    
    .analysis { margin-top: 1rem; }
    .analysis-entry { background: #fef3c7; padding: 1rem; border-radius: 8px; margin: 0.5rem 0; border-left: 4px solid #f59e0b; }
    .analysis-role { font-weight: 600; color: #92400e; text-transform: uppercase; font-size: 0.875rem; }
    .analysis-text { color: #78350f; line-height: 1.5; margin-top: 0.5rem; }
    
    .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 1.5rem; }
    @media (max-width: 768px) { .grid { grid-template-columns: 1fr; } }
    
    .clear-btn { background: #dc2626; margin-left: 0.5rem; }
    .clear-btn:hover { background: #b91c1c; }
  </style>
</head>
<body>
  <div class='container'>
    <div class='header'>
      <h1>🎯 ElevenLabs Call Manager</h1>
      <p>Initiate outbound calls and monitor real-time conversation analysis</p>
    </div>
    
    <div class='card'>
      <h2>📞 Initiate Outbound Call</h2>
      <div class='call-form'>
        <div>
          <label for='phone'>Phone Number (E.164 format)</label>
          <input id='phone' type='tel' placeholder='+447470367649' />
        </div>
        <button id='btn' onclick='startCall()'>🚀 Start Call</button>
      </div>
      <div id='status'></div>
    </div>
    
    <div class='grid'>
      <div class='card'>
        <h2>📊 Real-Time Logs</h2>
        <button onclick='clearLogs()' class='clear-btn'>Clear</button>
        <div id='logs' class='logs'></div>
      </div>
      
      <div class='card'>
        <h2>💬 Live Transcripts</h2>
        <button onclick='clearTranscripts()' class='clear-btn'>Clear</button>
        <div id='transcripts' class='transcripts'></div>
      </div>
    </div>
    
    <div class='card'>
      <h2>🧠 Conversation Analysis</h2>
      <div id='analysis' class='analysis'></div>
    </div>
  </div>

  <script>
    let currentCallId = null;
    let logs = [];
    let transcripts = [];
    let analysis = [];
    
    function log(level, message) {
      const time = new Date().toLocaleTimeString();
      const entry = { level, message, time };
      logs.push(entry);
      
      const logsDiv = document.getElementById('logs');
      const logEntry = document.createElement('div');
      logEntry.className = 'log-entry';
      logEntry.innerHTML = `
        <span class='log-time'>[${time}]</span>
        <span class='log-level ${level}'>[${level.toUpperCase()}]</span>
        <span>${message}</span>
      `;
      logsDiv.appendChild(logEntry);
      logsDiv.scrollTop = logsDiv.scrollHeight;
    }
    
    function addTranscript(sessionId, sender, text, timestamp, metadata) {
      const entry = { sessionId, sender, text, timestamp, metadata };
      transcripts.push(entry);
      
      const transcriptsDiv = document.getElementById('transcripts');
      const transcriptEntry = document.createElement('div');
      transcriptEntry.className = 'transcript-entry';
      
      const metadataStr = metadata ? JSON.stringify(metadata, null, 2) : 'No metadata';
      transcriptEntry.innerHTML = `
        <div class='transcript-header'>
          <span class='transcript-sender'>${sender}</span>
          <span class='transcript-time'>${timestamp}</span>
        </div>
        <div class='transcript-text'>${text}</div>
        <div class='transcript-metadata'>${metadataStr}</div>
      `;
      transcriptsDiv.appendChild(transcriptEntry);
      transcriptsDiv.scrollTop = transcriptsDiv.scrollHeight;
    }
    
    function addAnalysis(role, text) {
      const entry = { role, text };
      analysis.push(entry);
      
      const analysisDiv = document.getElementById('analysis');
      const analysisEntry = document.createElement('div');
      analysisEntry.className = 'analysis-entry';
      analysisEntry.innerHTML = `
        <div class='analysis-role'>${role}</div>
        <div class='analysis-text'>${text}</div>
      `;
      analysisDiv.appendChild(analysisEntry);
      analysisDiv.scrollTop = analysisDiv.scrollHeight;
    }
    
    async function startCall() {
      const phone = document.getElementById('phone').value.trim();
      const btn = document.getElementById('btn');
      const status = document.getElementById('status');
      
      if (!phone) {
        status.innerHTML = '<div class="status error">Please enter a phone number</div>';
        return;
      }
      
      btn.disabled = true;
      status.innerHTML = '<div class="status info">Initiating call...</div>';
      
      try {
        log('info', `Starting outbound call to ${phone}`);
        
        const resp = await fetch('/calls/start?phone=' + encodeURIComponent(phone), { method: 'POST' });
        const data = await resp.json();
        
        if (data.callId) {
          currentCallId = data.callId;
          status.innerHTML = `<div class="status success">Call initiated successfully! Call ID: ${data.callId}</div>`;
          log('success', `Call started with ID: ${data.callId}`);
          
          if (data.mode === 'dry-run') {
            log('warning', 'Running in dry-run mode - no real call placed');
          } else {
            log('success', 'Real call placed via ElevenLabs');
          }
        } else {
          throw new Error('No call ID received');
        }
      } catch (e) {
        status.innerHTML = `<div class="status error">Failed to start call: ${e.message}</div>`;
        log('error', `Call start failed: ${e.message}`);
      } finally {
        btn.disabled = false;
      }
    }
    
    function clearLogs() {
      logs = [];
      document.getElementById('logs').innerHTML = '';
    }
    
    function clearTranscripts() {
      transcripts = [];
      document.getElementById('transcripts').innerHTML = '';
    }
    
    // WebSocket connection for real-time updates
    let ws = null;
    
    function connectWebSocket() {
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      const wsUrl = `${protocol}//${window.location.host}/ws/global`;
      
      ws = new WebSocket(wsUrl);
      
      ws.onopen = () => {
        log('info', 'WebSocket connected - listening for real-time updates');
      };
      
      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          
          if (data.type === 'transcript') {
            addTranscript(data.session_id, data.sender, data.text, data.timestamp, data.metadata);
            log('info', `Transcript received: ${data.sender}: ${data.text}`);
          } else if (data.type === 'analysis') {
            addAnalysis(data.role, data.text);
            log('info', `Analysis received: ${data.role}`);
          } else if (data.type === 'call_status') {
            log('info', `Call status update: ${data.status}`);
          }
        } catch (e) {
          log('error', `Failed to parse WebSocket message: ${e.message}`);
        }
      };
      
      ws.onclose = () => {
        log('warning', 'WebSocket disconnected - attempting to reconnect in 5s');
        setTimeout(connectWebSocket, 5000);
      };
      
      ws.onerror = (error) => {
        log('error', `WebSocket error: ${error.message}`);
      };
    }
    
    // Initialize
    document.addEventListener('DOMContentLoaded', () => {
      log('info', 'ElevenLabs Call Manager initialized');
      connectWebSocket();
    });
  </script>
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


# Global WebSocket connections for real-time updates
global_connections: List[WebSocket] = []

@app.websocket("/ws/global")
async def global_ws(ws: WebSocket) -> None:
    """Global WebSocket for broadcasting real-time updates to all clients."""
    await ws.accept()
    global_connections.append(ws)
    try:
        while True:
            await ws.receive_text()  # keepalive
    except WebSocketDisconnect:
        global_connections.remove(ws)

async def broadcast_to_all(data: Dict[str, Any]) -> None:
    """Broadcast data to all connected global WebSocket clients."""
    if not global_connections:
        return
    
    message = json.dumps(data)
    disconnected = []
    
    for connection in global_connections:
        try:
            await connection.send_text(message)
        except Exception:
            disconnected.append(connection)
    
    # Remove disconnected clients
    for connection in disconnected:
        if connection in global_connections:
            global_connections.remove(connection)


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
    
    ELEVENLABS WEBHOOK CONFIGURATION INSTRUCTIONS:
    =============================================
    
    In your ElevenLabs console, configure this webhook with the following properties:
    
    WEBHOOK URL: http://40.120.115.196/webhooks/elevenlabs
    WEBHOOK SECRET: webhook-secret-d2211b59ae580c8e865adfb026df5be5
    
    REQUIRED PROPERTIES:
    ===================
    
    1. session_id (string, required):
       - Description: Unique identifier for the conversation/call session
       - Instructions: Use the conversation_id from your outbound call response
       - Example: "conv_3801k3g1zxc3e1s9qbyzty3qecgx"
       - Format: Should match the call ID returned when initiating the call
    
    2. timestamp (string, required):
       - Description: ISO 8601 timestamp when the transcript was generated
       - Instructions: Use current UTC time in ISO 8601 format
       - Example: "2025-08-25T07:50:00Z"
       - Format: YYYY-MM-DDTHH:MM:SSZ (UTC timezone)
    
    3. sender (string, required):
       - Description: Who is speaking in the transcript
       - Instructions: Use "customer" for the person being called, "agent" for your AI agent
       - Values: "customer" | "agent" | "system"
       - Example: "customer" (when the person speaks), "agent" (when AI responds)
    
    4. text (string, required):
       - Description: The actual transcript text of what was said
       - Instructions: Send the complete transcript of the spoken words
       - Example: "Hello, this is John calling from ABC Company"
       - Format: Plain text, no HTML or special formatting
    
    OPTIONAL PROPERTIES:
    ===================
    
    5. metadata (object, optional):
       - Description: Additional information about the transcript
       - Instructions: Include any relevant context about the conversation
       - Structure: JSON object with key-value pairs
       - Examples:
         {
           "confidence": 0.95,
           "language": "en",
           "call_id": "CA47897243a621fa32eb324bf8d75f7eaa",
           "duration_seconds": 15,
           "emotion": "neutral",
           "interruption": false
         }
    
    WEBHOOK SIGNATURE:
    ==================
    - Header Name: x-elevenlabs-signature
    - Algorithm: HMAC-SHA256
    - Secret: webhook-secret-d2211b59ae580c8e865adfb026df5be5
    - Instructions: Sign the raw request body using HMAC-SHA256 with the secret
    
    SAMPLE PAYLOAD:
    ===============
    {
      "session_id": "conv_3801k3g1zxc3e1s9qbyzty3qecgx",
      "timestamp": "2025-08-25T07:50:00Z",
      "sender": "customer",
      "text": "Hello, this is John. I received your call about the project.",
      "metadata": {
        "confidence": 0.98,
        "language": "en",
        "call_id": "CA47897243a621fa32eb324bf8d75f7eaa",
        "duration_seconds": 8
      }
    }
    
    FREQUENCY:
    ==========
    - Send webhook for each transcript segment
    - Real-time updates as conversation progresses
    - Include both customer and agent speech
    
    ERROR HANDLING:
    ===============
    - If webhook fails, ElevenLabs will retry
    - Check response status: 200 = success, 4xx/5xx = failure
    - Log any error responses for debugging
    """
    body = await request.body()
    secret = settings.elevenlabs_webhook_secret
    strict = os.getenv("ELEVENLABS_WEBHOOK_STRICT", "false").lower() in ("1", "true", "yes")
    signature_header = x_elevenlabs_signature or request.headers.get("x-elevenlabs-signature") or request.headers.get("x-elevenlabs-signature-sha256")
    if secret:
        import hmac
        import hashlib
        mac = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
        if not signature_header or not hmac.compare_digest(mac, signature_header):
            if strict:
                raise HTTPException(status_code=401, detail="Invalid or missing signature")
            else:
                logger.warning("ElevenLabs webhook signature invalid/missing; continuing in non-strict mode")

    try:
        data = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    # Map payload to our Message and ingest
    try:
        # Normalize payload fields across variations
        session_id = str(
            data.get("session_id")
            or data.get("call_id")
            or data.get("conversation_id")
            or data.get("callId")
            or data.get("conversationId")
            or "unknown"
        )

        ts_raw = data.get("timestamp")
        if isinstance(ts_raw, str):
            ts_value = ts_raw.strip()
            if ts_value.endswith("Z"):
                ts_value = ts_value[:-1] + "+00:00"
            try:
                ts_parsed = datetime.fromisoformat(ts_value)
            except Exception:
                ts_parsed = datetime.utcnow()
        else:
            ts_parsed = datetime.utcnow()

        sender = str(data.get("sender") or data.get("role") or "customer")
        text = str(data.get("text") or data.get("transcript") or data.get("message") or "")

        msg = Message(
            session_id=session_id,
            timestamp=ts_parsed,
            sender=sender,
            text=text,
            metadata=data.get("metadata"),
        )
        
        # Broadcast transcript to all connected clients
        await broadcast_to_all({
            "type": "transcript",
            "session_id": msg.session_id,
            "sender": msg.sender,
            "text": msg.text,
            "timestamp": msg.timestamp.isoformat(),
            "metadata": msg.metadata
        })
        
        # Forward transcript to QA webapp for real-time display
        try:
            qa_webapp_url = os.getenv("QA_WEBAPP_URL", "http://74.162.192.97")
            qa_webapp_webhook_url = f"{qa_webapp_url}/api/calls/webhook/elevenlabs"
            
            # Forward the webhook data to QA webapp
            async with httpx.AsyncClient() as client:
                await client.post(
                    qa_webapp_webhook_url,
                    json={
                        "callId": msg.session_id,
                        "status": "ACTIVE",
                        "timestamp": msg.timestamp.isoformat(),
                        "sender": msg.sender,
                        "text": msg.text,
                        "metadata": msg.metadata
                    },
                    timeout=5.0
                )
        except Exception as e:
            # Log but don't fail the main webhook
            logger.warning(f"Failed to forward to QA webapp: {e}")
        
        closed, window = ingestion.add_event(msg)
        result: Optional[Dict[str, Any]] = None
        if closed and window is not None:
            identity = RMIdentity()
            result = await reasoner.analyze_window(window, identity)
            persist.save_window(window)
            persist.save_result(window.session_id, result)
            await _maybe_send_elevenlabs_signal(window.session_id, identity, result)
            await bus.broadcast_json(window.session_id, {"type": "window_result", "window_end": window.window_end.isoformat(), "result": result})
            
            # Broadcast analysis results to all connected clients
            if result and "results" in result:
                for analysis_result in result["results"]:
                    await broadcast_to_all({
                        "type": "analysis",
                        "role": analysis_result.get("role", "unknown"),
                        "text": analysis_result.get("text", ""),
                        "session_id": window.session_id
                    })
        
        return {"ok": True, "window_closed": bool(window), "result": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/outcall")
async def api_outcall(request: Request) -> Dict[str, Any]:
    """API endpoint for outbound calls (used by QA webapp)"""
    try:
        data = await request.json()
        phone = data.get("phone")
        
        logger.info(f"API outcall request received: phone={phone}, data={data}")
        
        if not phone:
            logger.warning("Phone number is required but not provided")
            raise HTTPException(status_code=400, detail="Phone number is required")
        
        if not elevenlabs_enabled or not elevenlabs_client:
            logger.error("ElevenLabs not configured - enabled={enabled}, client={client}".format(
                enabled=elevenlabs_enabled, client=elevenlabs_client is not None
            ))
            raise HTTPException(status_code=503, detail="ElevenLabs not configured")
        
        logger.info(f"Calling elevenlabs_client.start_outbound_call with phone_number={phone}")
        
        # Check the method signature before calling
        import inspect
        sig = inspect.signature(elevenlabs_client.start_outbound_call)
        logger.info(f"Method signature: {sig}")
        
        call_id = await elevenlabs_client.start_outbound_call(
            phone_number=phone
        )
        
        logger.info(f"Outbound call successful: call_id={call_id}")
        return {"callId": call_id, "phone": phone}
    except Exception as e:
        logger.error(f"API outcall error: {type(e).__name__}: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/calls/{call_id}/status")
async def api_call_status(call_id: str) -> Dict[str, Any]:
    """Get call status (used by QA webapp)"""
    # For now, return a basic status - this would need to be implemented
    # with actual ElevenLabs call status checking
    return {"status": "active", "callId": call_id, "duration": "N/A"}

@app.get("/")
async def root() -> HTMLResponse:
    """QA webapp interface for ElevenLabs testing"""
    html = """
<!doctype html>
<html>
<head>
  <meta charset='utf-8'>
  <meta name='viewport' content='width=device-width, initial-scale=1'/>
  <title>ElevenLabs Live Call Testing</title>
  <style>
    body { font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; margin: 2rem; background: #f8fafc; }
    .container { max-width: 1200px; margin: 0 auto; }
    .card { padding: 1.5rem; border: 1px solid #e2e8f0; border-radius: 12px; background: white; margin-bottom: 1.5rem; }
    .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 1.5rem; }
    input { width: 100%; padding: 0.75rem; font-size: 1rem; border-radius: 8px; border: 1px solid #d1d5db; }
    button { margin-top: 0.75rem; padding: 0.6rem 1rem; font-size: 1rem; border-radius: 8px; border: 0; background: #10b981; color: #fff; cursor: pointer; }
    button:disabled { background: #94a3b8; cursor: not-allowed; }
    button.danger { background: #ef4444; }
    pre { background: #0f172a; color: #e2e8f0; padding: 1rem; border-radius: 8px; overflow: auto; font-size: 0.875rem; }
    .status-indicator { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 8px; }
    .status-connected { background: #10b981; }
    .status-disconnected { background: #ef4444; }
    .log-entry { margin-bottom: 0.5rem; }
    .log-time { color: #6b7280; }
    .log-level { font-weight: bold; }
    .log-level.info { color: #10b981; }
    .log-level.error { color: #ef4444; }
    .log-level.warning { color: #f59e0b; }
    .transcript-entry { margin-bottom: 1rem; padding: 0.75rem; background: #f9fafb; border-radius: 8px; }
    .transcript-header { display: flex; justify-content: space-between; margin-bottom: 0.5rem; }
    .transcript-sender { font-weight: bold; }
    .transcript-time { color: #6b7280; font-size: 0.875rem; }
    .transcript-text { margin-bottom: 0.5rem; }
    .transcript-metadata { font-size: 0.75rem; color: #6b7280; }
  </style>
</head>
<body>
  <div class='container'>
    <h1>🎤 ElevenLabs Live Call Testing</h1>
    
    <div class='grid'>
      <div class='card'>
        <h2>📞 Outbound Call</h2>
        <input type='tel' id='phoneNumber' placeholder='+1234567890' />
        <button onclick='makeCall()'>Start Call</button>
        <div id='callStatus'></div>
      </div>
      
      <div class='card'>
        <h2>📊 Call Status</h2>
        <div id='statusDisplay'>No active calls</div>
        <button onclick='refreshStatus()'>Refresh Status</button>
      </div>
    </div>
    
    <div class='card'>
      <h2>📝 Live Transcripts</h2>
      <div id='transcripts'></div>
    </div>
    
    <div class='card'>
      <h2>📋 System Logs</h2>
      <div id='logs'></div>
    </div>
  </div>

  <script>
    let currentCallId = null;
    let logs = [];
    let transcripts = [];
    
    function log(level, message) {
      const time = new Date().toLocaleTimeString();
      const entry = { level, message, time };
      logs.push(entry);
      
      const logsDiv = document.getElementById('logs');
      const logEntry = document.createElement('div');
      logEntry.className = 'log-entry';
      logEntry.innerHTML = `
        <span class='log-time'>[${time}]</span>
        <span class='log-level ${level}'>[${level.toUpperCase()}]</span>
        <span>${message}</span>
      `;
      logsDiv.appendChild(logEntry);
      logsDiv.scrollTop = logsDiv.scrollHeight;
    }
    
    async function makeCall() {
      const phoneNumber = document.getElementById('phoneNumber').value;
      if (!phoneNumber) {
        log('error', 'Phone number is required');
        return;
      }
      
      log('info', `Initiating call to ${phoneNumber}`);
      
      try {
        const response = await fetch('/api/outcall', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ phone: phoneNumber })
        });
        
        const result = await response.json();
        
        if (response.ok) {
          currentCallId = result.callId;
          log('info', `Call initiated successfully. Call ID: ${currentCallId}`);
          document.getElementById('callStatus').innerHTML = `<p>✅ Call started: ${currentCallId}</p>`;
        } else {
          log('error', `Call failed: ${result.detail || 'Unknown error'}`);
          document.getElementById('callStatus').innerHTML = `<p>❌ Call failed</p>`;
        }
      } catch (error) {
        log('error', `Network error: ${error.message}`);
        document.getElementById('callStatus').innerHTML = `<p>❌ Network error</p>`;
      }
    }
    
    async function refreshStatus() {
      if (!currentCallId) {
        document.getElementById('statusDisplay').textContent = 'No active calls';
        return;
      }
      
      try {
        const response = await fetch(`/api/calls/${currentCallId}/status`);
        const status = await response.json();
        
        if (response.ok) {
          document.getElementById('statusDisplay').innerHTML = `
            <p><strong>Call ID:</strong> ${currentCallId}</p>
            <p><strong>Status:</strong> ${status.status || 'Unknown'}</p>
            <p><strong>Duration:</strong> ${status.duration || 'N/A'}</p>
          `;
          log('info', `Status updated: ${status.status}`);
        } else {
          log('error', `Failed to get status: ${status.detail}`);
        }
      } catch (error) {
        log('error', `Failed to get status: ${error.message}`);
      }
    }
    
    // Initialize
    log('info', 'ElevenLabs Live Call Testing interface loaded');
    
    // Auto-refresh status every 5 seconds if there's an active call
    setInterval(() => {
      if (currentCallId) {
        refreshStatus();
      }
    }, 5000);
  </script>
</body>
</html>
    """
    return HTMLResponse(html)

@app.get("/health")
async def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.on_event("startup")
async def startup_consumer() -> None:
    # Optionally start a background consumer for Service Bus subscription
    if settings.azure_service_bus_connection and settings.azure_service_bus_topic and settings.azure_service_bus_subscription:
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
