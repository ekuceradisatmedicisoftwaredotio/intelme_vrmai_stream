#!/usr/bin/env python3
from __future__ import annotations

import os
import re
import json
import logging
from datetime import datetime, timezone
from typing import Dict, Any, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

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


class OutboundRequest(BaseModel):
	phoneNumber: str
	agentId: Optional[str] = None
	promptId: Optional[str] = None
	voice: Optional[str] = None
	dryRun: Optional[bool] = None


_statuses: Dict[str, Dict[str, Any]] = {}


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
  <title>Outbound Call QA</title>
  <style>
    body { font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; margin: 2rem; }
    .card { max-width: 560px; padding: 1.5rem; border: 1px solid #ddd; border-radius: 12px; }
    input { width: 100%; padding: 0.75rem; font-size: 1rem; border-radius: 8px; border: 1px solid #ccc; }
    button { margin-top: 0.75rem; padding: 0.6rem 1rem; font-size: 1rem; border-radius: 8px; border: 0; background: #2563eb; color: #fff; cursor: pointer; }
    button:disabled { background: #94a3b8; cursor: not-allowed; }
    pre { background: #0b1020; color: #cbd5e1; padding: 1rem; border-radius: 8px; overflow: auto; }
  </style>
  <script>
    async function submitForm() {
      const phone = document.getElementById('phone').value.trim();
      const out = document.getElementById('out');
      out.textContent = 'Submitting...';
      try {
        const resp = await fetch('/api/calls/outbound', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ phoneNumber: phone })
        });
        const data = await resp.json();
        out.textContent = JSON.stringify(data, null, 2);
        if (data.callId) {
          pollStatus(data.callId);
        }
      } catch (e) { out.textContent = String(e); }
    }
    async function pollStatus(callId) {
      const out = document.getElementById('out');
      const timer = setInterval(async () => {
        try {
          const r = await fetch('/api/calls/' + callId + '/status');
          const s = await r.json();
          out.textContent = JSON.stringify(s, null, 2);
          if (s.status === 'COMPLETED' || s.status === 'FAILED') {
            clearInterval(timer);
          }
        } catch (e) { /* ignore */ }
      }, 2000);
    }
  </script>
</head>
<body>
  <div class='card'>
    <h2>Outbound Call QA</h2>
    <p>Enter E.164 phone number (e.g. +447470367649):</p>
    <input id='phone' type='tel' placeholder='+447470367649' />
    <button onclick='submitForm()'>Call</button>
    <h3>Status</h3>
    <pre id='out'></pre>
  </div>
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
	# TODO: validate signature if provided by ElevenLabs
	call_id = event.get("callId") or event.get("sessionId") or event.get("id")
	status = event.get("status") or event.get("state")
	if call_id and status:
		_statuses[call_id] = {"callId": call_id, "status": status, "updatedAt": _now_iso()}
	return {"ok": True}


@app.get("/api/calls/{call_id}/status")
async def get_status(call_id: str) -> Dict[str, Any]:
	obj = _statuses.get(call_id)
	if not obj:
		raise HTTPException(status_code=404, detail="Not found")
	return obj


