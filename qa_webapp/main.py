#!/usr/bin/env python3
from __future__ import annotations

import os
import re
import json
import logging
from datetime import datetime, timezone
from typing import Dict, Any, Optional

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
import asyncio
import json as json_lib
from typing import List

E164_RE = re.compile(r"^\+[1-9]\d{6,14}$")

app = FastAPI(title="Outbound Call QA")
app.add_middleware(
	CORSMiddleware,
	allow_origins=["*"],
	allow_methods=["*"],
	allow_headers=["*"],
)

# Basic App Insights logging (optional)
try:
	from opencensus.ext.azure.log_exporter import AzureLogHandler
	conn = os.getenv("APPINSIGHTS_CONNECTION_STRING")
	if conn:
		logger = logging.getLogger("qa")
		logger.setLevel(logging.INFO)
		logger.addHandler(AzureLogHandler(connection_string=conn))
except Exception:
	logger = logging.getLogger("qa")
	logger.setLevel(logging.INFO)

# Trigger deployment to ensure all dependencies are installed


class OutboundRequest(BaseModel):
	phoneNumber: str
	agentId: Optional[str] = None
	promptId: Optional[str] = None
	voice: Optional[str] = None
	dryRun: Optional[bool] = None


_statuses: Dict[str, Dict[str, Any]] = {}
_websocket_connections: List[WebSocket] = []


def _now_iso() -> str:
	return datetime.now(timezone.utc).isoformat()


async def _ensure_secrets_from_keyvault() -> None:
	# If ELEVENLABS_API_KEY not present, try Key Vault with Managed Identity
	if os.getenv("ELEVENLABS_API_KEY"):
		return
	kv_uri = os.getenv("KEYVAULT_URI")
	if not kv_uri:
		return
	try:
		from azure.identity import DefaultAzureCredential
		from azure.keyvault.secrets import SecretClient
		cred = DefaultAzureCredential()
		client = SecretClient(vault_url=kv_uri, credential=cred)
		api_key = client.get_secret("ELEVENLABS--API--KEY").value
		if api_key:
			os.environ.setdefault("ELEVENLABS_API_KEY", api_key)
		default_num = None
		try:
			default_num = client.get_secret("ELEVENLABS--OUTBOUND--NUMBER").value
		except Exception:
			default_num = None
		if default_num:
			os.environ.setdefault("ELEVENLABS_OUTBOUND_NUMBER", default_num)
	except Exception:
		pass


@app.on_event("startup")
async def startup() -> None:
	await _ensure_secrets_from_keyvault()


@app.get("/")
async def index() -> HTMLResponse:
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
    .status-calling { background: #f59e0b; }
    .transcript-container { max-height: 400px; overflow-y: auto; border: 1px solid #e2e8f0; border-radius: 8px; padding: 1rem; background: #fafafa; }
    .transcript-message { margin-bottom: 1rem; padding: 0.75rem; border-radius: 8px; }
    .transcript-customer { background: #dbeafe; border-left: 4px solid #3b82f6; }
    .transcript-agent { background: #dcfce7; border-left: 4px solid #10b981; }
    .transcript-system { background: #f3f4f6; border-left: 4px solid #6b7280; }
    .timestamp { font-size: 0.75rem; color: #6b7280; }
    .speaker { font-weight: 600; margin-bottom: 0.25rem; }
    .text { line-height: 1.5; }
    h2 { margin-top: 0; color: #1f2937; }
    h3 { color: #374151; margin-bottom: 0.75rem; }
  </style>
</head>
<body>
  <div class='container'>
    <h1>🎤 ElevenLabs Live Call Testing</h1>
    
    <div class='grid'>
      <div class='card'>
        <h2>📞 Call Controls</h2>
        <p>Enter E.164 phone number:</p>
        <input id='phone' type='tel' placeholder='+447470367649' />
        <button id='callBtn' onclick='startCall()'>Start Live Call</button>
        
        <h3>Connection Status</h3>
        <p>
          <span id='wsStatus' class='status-indicator status-disconnected'></span>
          <span id='wsText'>Connecting...</span>
        </p>
        
        <h3>Call Status</h3>
        <pre id='callStatus'>Ready to start call</pre>
      </div>
      
      <div class='card'>
        <h2>📊 Live Transcript</h2>
        <div id='transcript' class='transcript-container'>
          <div style='text-align: center; color: #6b7280; padding: 2rem;'>
            Start a call to see real-time transcripts here
          </div>
        </div>
        <button onclick='clearTranscript()' style='background: #6b7280; margin-top: 0.5rem;'>Clear</button>
      </div>
    </div>
    
    <div class='card'>
      <h2>🔧 Debug Information</h2>
      <pre id='debug'></pre>
    </div>
  </div>

  <script>
    let websocket = null;
    let currentCallId = null;

    // Initialize WebSocket connection
    function initWebSocket() {
      // WebSocket must connect directly to backend (not through APIM)
      // Try multiple connection methods for reliability
      const wsUrls = [
        'ws://74.162.195.162/ws',  // Current LoadBalancer IP
        'ws://74.162.192.97/ws',   // Previous IP (fallback)
        'ws://20.174.50.102/ws'    // Another fallback IP
      ];
      
      let currentUrlIndex = 0;
      
      function tryConnect() {
        if (currentUrlIndex >= wsUrls.length) {
          debug('All WebSocket URLs failed. Retrying in 5 seconds...');
          setTimeout(initWebSocket, 5000);
          return;
        }
        
        const wsUrl = wsUrls[currentUrlIndex];
        debug('Attempting WebSocket connection to: ' + wsUrl);
        
        websocket = new WebSocket(wsUrl);
        
        websocket.onopen = function() {
          updateConnectionStatus(true);
          debug('WebSocket connected to: ' + wsUrl);
        };
        
        websocket.onclose = function() {
          updateConnectionStatus(false);
          debug('WebSocket disconnected from: ' + wsUrl);
          // Try next URL
          currentUrlIndex++;
          setTimeout(tryConnect, 1000);
        };
        
        websocket.onerror = function(error) {
          debug('WebSocket error on ' + wsUrl + ': ' + error);
          // Try next URL
          currentUrlIndex++;
          setTimeout(tryConnect, 1000);
        };
      }
      
      tryConnect();
    }
      
      websocket.onmessage = function(event) {
        const data = JSON.parse(event.data);
        handleRealtimeUpdate(data);
        debug('Received: ' + JSON.stringify(data, null, 2));
      };
    }

    function updateConnectionStatus(connected) {
      const status = document.getElementById('wsStatus');
      const text = document.getElementById('wsText');
      
      if (connected) {
        status.className = 'status-indicator status-connected';
        text.textContent = 'Connected - Ready for live updates';
        debug('WebSocket status: Connected');
      } else {
        status.className = 'status-indicator status-disconnected';
        text.textContent = 'Disconnected - Reconnecting...';
        debug('WebSocket status: Disconnected');
      }
    }
    
    function debug(message) {
      const debugElement = document.getElementById('debug');
      const time = new Date().toLocaleTimeString();
      const logEntry = `[${time}] ${message}\n`;
      debugElement.textContent += logEntry;
      debugElement.scrollTop = debugElement.scrollHeight;
      console.log(message);
    }

    function handleRealtimeUpdate(data) {
      if (data.type === 'transcript') {
        addTranscriptMessage(data);
      }
    }

    function addTranscriptMessage(data) {
      const container = document.getElementById('transcript');
      const messageDiv = document.createElement('div');
      
      const senderClass = data.sender === 'customer' ? 'transcript-customer' : 
                         data.sender === 'agent' ? 'transcript-agent' : 'transcript-system';
      
      const timestamp = new Date(data.timestamp).toLocaleTimeString();
      const senderLabel = data.sender.charAt(0).toUpperCase() + data.sender.slice(1);
      
      messageDiv.className = 'transcript-message ' + senderClass;
      messageDiv.innerHTML = `
        <div class='speaker'>${senderLabel}</div>
        <div class='text'>${data.text}</div>
        <div class='timestamp'>${timestamp}</div>
      `;
      
      container.appendChild(messageDiv);
      container.scrollTop = container.scrollHeight;
      
      // Remove placeholder if present
      const placeholder = container.querySelector('[style*="text-align: center"]');
      if (placeholder) {
        placeholder.remove();
      }
    }

    async function startCall() {
      const phone = document.getElementById('phone').value.trim();
      const callBtn = document.getElementById('callBtn');
      const status = document.getElementById('callStatus');
      
      if (!phone) {
        alert('Please enter a phone number');
        return;
      }
      
      callBtn.disabled = true;
      callBtn.textContent = 'Starting Call...';
      status.textContent = 'Initiating call...';
      
      try {
        const resp = await fetch('https://streamllm-apim.azure-api.net/qa/api/calls/outbound', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ phoneNumber: phone })
        });
        
        const data = await resp.json();
        currentCallId = data.callId;
        
        status.textContent = JSON.stringify(data, null, 2);
        debug('Call initiated: ' + JSON.stringify(data, null, 2));
        
        if (data.callId) {
          pollCallStatus(data.callId);
          callBtn.textContent = 'Call In Progress';
          callBtn.className = 'danger';
          callBtn.onclick = () => endCall();
        }
        
      } catch (e) {
        status.textContent = 'Error: ' + String(e);
        debug('Call error: ' + String(e));
        resetCallButton();
      }
    }

    async function endCall() {
      // TODO: Implement call termination if ElevenLabs supports it
      debug('Call end requested (not implemented yet)');
      resetCallButton();
    }

    function resetCallButton() {
      const callBtn = document.getElementById('callBtn');
      callBtn.disabled = false;
      callBtn.textContent = 'Start Live Call';
      callBtn.className = '';
      callBtn.onclick = () => startCall();
      currentCallId = null;
    }

    async function pollCallStatus(callId) {
      const status = document.getElementById('callStatus');
      const timer = setInterval(async () => {
        try {
          const r = await fetch('https://streamllm-apim.azure-api.net/qa/api/calls/' + callId + '/status');
          const s = await r.json();
          status.textContent = JSON.stringify(s, null, 2);
          
          if (s.status === 'COMPLETED' || s.status === 'FAILED') {
            clearInterval(timer);
            resetCallButton();
            debug('Call ended with status: ' + s.status);
          }
        } catch (e) {
          debug('Status poll error: ' + String(e));
        }
      }, 2000);
    }

    function clearTranscript() {
      const container = document.getElementById('transcript');
      container.innerHTML = `
        <div style='text-align: center; color: #6b7280; padding: 2rem;'>
          Transcript cleared - Start a call to see real-time transcripts
        </div>
      `;
    }

    function debug(message) {
      const debugEl = document.getElementById('debug');
      const timestamp = new Date().toLocaleTimeString();
      debugEl.textContent = '[' + timestamp + '] ' + message + '\\n' + debugEl.textContent;
    }

    // Initialize on page load
    window.onload = function() {
      initWebSocket();
      debug('Page loaded, WebSocket initializing...');
    };
  </script>
</body>
</html>
"""
	return HTMLResponse(html)


@app.post("/api/calls/outbound", status_code=201)
async def outbound_call(req: OutboundRequest) -> Dict[str, Any]:
	if not E164_RE.match(req.phoneNumber):
		raise HTTPException(status_code=422, detail="Invalid E.164 phone number")
	await _ensure_secrets_from_keyvault()

	# Dry-run feature flag
	if req.dryRun is True:
		os.environ.pop("ELEVENLABS_API_KEY", None)

	# Reuse existing client implementation from core app
	from src.adapters.elevenlabs_client import ElevenLabsClient
	client = ElevenLabsClient()
	await client.connect()
	call_id = await client.start_outbound_call(req.phoneNumber)

	status = "INITIATED"
	_statuses[call_id] = {"callId": call_id, "status": status, "updatedAt": _now_iso()}
	try:
		logging.getLogger("qa").info("outbound_initiated: call_id=%s phone=%s dry_run=%s", call_id, req.phoneNumber, not bool(os.getenv("ELEVENLABS_API_KEY")))
	except Exception:
		pass
	return {"callId": call_id, "status": status, "dryRun": not bool(os.getenv("ELEVENLABS_API_KEY"))}


@app.post("/api/calls/webhook/elevenlabs")
async def webhook_elevenlabs(event: Dict[str, Any]) -> Dict[str, Any]:
	"""Receive webhook from ElevenLabs and broadcast to connected clients"""
	# TODO: validate signature if provided by ElevenLabs
	call_id = event.get("callId") or event.get("sessionId") or event.get("conversation_id") or event.get("id")
	status = event.get("status") or event.get("state")
	
	# Log webhook data
	logging.getLogger("qa").info(f"Webhook received: call_id={call_id}, sender={event.get('sender')}, text={event.get('text', event.get('transcript', ''))[:50]}...")
	
	# Update call status if provided
	if call_id and status:
		_statuses[call_id] = {"callId": call_id, "status": status, "updatedAt": _now_iso()}
	
	# Broadcast transcript data to all connected WebSocket clients
	if event.get("text") or event.get("transcript"):
		broadcast_data = {
			"type": "transcript",
			"session_id": call_id,
			"timestamp": event.get("timestamp", _now_iso()),
			"sender": event.get("sender", "unknown"),
			"text": event.get("text", event.get("transcript", "")),
			"metadata": event.get("metadata", {})
		}
		
		logging.getLogger("qa").info(f"Broadcasting to {len(_websocket_connections)} WebSocket clients")
		await broadcast_to_websockets(broadcast_data)
	
	return {"ok": True}

@app.post("/webhooks/elevenlabs")
async def direct_webhook_elevenlabs(event: Dict[str, Any]) -> Dict[str, Any]:
	"""Direct webhook endpoint for ElevenLabs (bypasses main API Gateway)"""
	# TODO: validate signature if provided by ElevenLabs
	call_id = event.get("session_id") or event.get("callId") or event.get("conversation_id") or event.get("id")
	status = event.get("status") or event.get("state")
	
	# Log webhook data
	logging.getLogger("qa").info(f"Direct webhook received: call_id={call_id}, sender={event.get('sender')}, text={event.get('text', event.get('transcript', ''))[:50]}...")
	
	# Update call status if provided
	if call_id and status:
		_statuses[call_id] = {"callId": call_id, "status": status, "updatedAt": _now_iso()}
	
	# Broadcast transcript data to all connected WebSocket clients
	if event.get("text") or event.get("transcript"):
		broadcast_data = {
			"type": "transcript",
			"session_id": call_id,
			"timestamp": event.get("timestamp", _now_iso()),
			"sender": event.get("sender", "unknown"),
			"text": event.get("text", event.get("transcript", "")),
			"metadata": event.get("metadata", {})
		}
		
		logging.getLogger("qa").info(f"Broadcasting to {len(_websocket_connections)} WebSocket clients")
		await broadcast_to_websockets(broadcast_data)
	
	return {"ok": True}


async def broadcast_to_websockets(data: Dict[str, Any]) -> None:
	"""Broadcast data to all connected WebSocket clients"""
	if not _websocket_connections:
		return
	
	message = json_lib.dumps(data)
	disconnected = []
	
	for websocket in _websocket_connections:
		try:
			await websocket.send_text(message)
		except Exception:
			disconnected.append(websocket)
	
	# Remove disconnected clients
	for ws in disconnected:
		_websocket_connections.remove(ws)


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
	"""WebSocket endpoint for real-time updates"""
	await websocket.accept()
	_websocket_connections.append(websocket)
	
	# Log WebSocket connection
	logging.getLogger("qa").info(f"WebSocket connected. Total connections: {len(_websocket_connections)}")
	
	try:
		while True:
			# Keep connection alive and handle any incoming messages
			await websocket.receive_text()
	except WebSocketDisconnect:
		logging.getLogger("qa").info("WebSocket disconnected")
	except Exception as e:
		logging.getLogger("qa").error(f"WebSocket error: {e}")
	finally:
		if websocket in _websocket_connections:
			_websocket_connections.remove(websocket)
		logging.getLogger("qa").info(f"WebSocket removed. Total connections: {len(_websocket_connections)}")


@app.get("/api/calls/{call_id}/status")
async def get_status(call_id: str) -> Dict[str, Any]:
	obj = _statuses.get(call_id)
	if not obj:
		raise HTTPException(status_code=404, detail="Not found")
	return obj


