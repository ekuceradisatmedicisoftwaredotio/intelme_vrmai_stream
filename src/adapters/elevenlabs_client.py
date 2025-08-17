#!/usr/bin/env python3
from __future__ import annotations

from typing import Callable, Optional, Dict, Any
import logging
import os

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
