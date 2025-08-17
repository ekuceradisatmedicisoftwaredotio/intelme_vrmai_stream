#!/usr/bin/env python3
from __future__ import annotations

from typing import Callable, Optional, Dict, Any
import logging
import os
from ..infrastructure.settings import load_settings

logger = logging.getLogger(__name__)


class ElevenLabsClient:
    def __init__(self) -> None:
        self._connected = False
        self._on_transcript: Optional[Callable[[Dict[str, Any]], None]] = None
        self._on_metadata: Optional[Callable[[Dict[str, Any]], None]] = None
        self._on_audio: Optional[Callable[[bytes], None]] = None
        self._api_key = os.getenv("ELEVENLABS_API_KEY")

    async def connect(self) -> None:
        # Placeholder: integrate SDK/WebSocket here, or reuse simulation code wired in
        if not self._api_key:
            logger.warning("ELEVENLABS_API_KEY is not set; running in dry-run mode")
        self._connected = True
        logger.info("ElevenLabs client connected (dry-run=%s)", not bool(self._api_key))

    def on_transcript(self, cb: Callable[[Dict[str, Any]], None]) -> None:
        self._on_transcript = cb

    def on_metadata(self, cb: Callable[[Dict[str, Any]], None]) -> None:
        self._on_metadata = cb

    def on_audio(self, cb: Callable[[bytes], None]) -> None:
        self._on_audio = cb

    async def send_signal(self, session_id: str, payload: Dict[str, Any]) -> None:
        # Placeholder: send instruction back to ElevenLabs agent
        if not self._connected:
            raise RuntimeError("ElevenLabsClient not connected")
        logger.info("Signal to ElevenLabs session %s: %s", session_id, payload)

    async def start_outbound_call(self, phone_number: Optional[str] = None) -> str:
        """Starts an outbound call.

        In dry-run (no ELEVENLABS_API_KEY), returns a fake callId and logs intent.
        In real mode, attempts to import the ElevenLabs SDK and place a call.
        """
        if not self._connected:
            await self.connect()

        if phone_number is None:
            phone_number = load_settings().elevenlabs_default_number or ""
        if not phone_number:
            raise ValueError("phone_number not provided and ELEVENLABS_OUTBOUND_NUMBER not set")

        if not self._api_key:
            fake_call_id = f"dryrun-{phone_number.replace('+','').replace(' ', '')}"
            logger.info("[dry-run] Would start outbound call to %s -> callId=%s", phone_number, fake_call_id)
            return fake_call_id

        # Best-effort optional import to avoid hard dependency in unit tests
        try:
            import os as _os
            _os.environ.setdefault("ELEVENLABS_API_KEY", self._api_key)
            # NOTE: Replace this block with actual ElevenLabs SDK invocation when available
            # For now we log and return a pseudo-ID to keep the pipeline safe.
            real_call_id = f"pending-{phone_number.replace('+','').replace(' ', '')}"
            logger.info("[real-mode] ElevenLabs SDK integration pending; returning placeholder callId=%s", real_call_id)
            return real_call_id
        except Exception as exc:  # pragma: no cover - defensive
            logger.error("Failed to start outbound call: %s", exc)
            raise
