#!/usr/bin/env python3
from __future__ import annotations

from typing import Callable, Optional, Dict, Any
import logging
import os
import requests
import json
from ..infrastructure.settings import load_settings

logger = logging.getLogger(__name__)


class ElevenLabsClient:
    def __init__(self) -> None:
        self._connected = False
        self._on_transcript: Optional[Callable[[Dict[str, Any]], None]] = None
        self._on_metadata: Optional[Callable[[Dict[str, Any]], None]] = None
        self._on_audio: Optional[Callable[[bytes], None]] = None
        self._api_key = os.getenv("ELEVENLABS_API_KEY")
        self._base_url = "https://api.elevenlabs.io/v1"
        self._headers = {"xi-api-key": self._api_key, "Content-Type": "application/json"} if self._api_key else {}

    async def connect(self) -> None:
        """Test connection to ElevenLabs API."""
        if not self._api_key:
            logger.warning("ELEVENLABS_API_KEY is not set; running in dry-run mode")
            self._connected = True
            return
        
        try:
            # Test connection by fetching available voices (this endpoint exists)
            response = requests.get(f"{self._base_url}/voices", headers=self._headers)
            if response.status_code == 200:
                self._connected = True
                logger.info("ElevenLabs API connected successfully")
            else:
                logger.warning("ElevenLabs API connection limited: %s", response.status_code)
                self._connected = True  # Continue with limited functionality
        except Exception as e:
            logger.error("Failed to connect to ElevenLabs API: %s", e)
            self._connected = False

    def on_transcript(self, cb: Callable[[Dict[str, Any]], None]) -> None:
        self._on_transcript = cb

    def on_metadata(self, cb: Callable[[Dict[str, Any]], None]) -> None:
        self._on_metadata = cb

    def on_audio(self, cb: Callable[[bytes], None]) -> None:
        self._on_audio = cb

    async def send_signal(self, session_id: str, payload: Dict[str, Any]) -> None:
        """Send a signal to ElevenLabs (placeholder for future implementation)."""
        if self._on_metadata:
            self._on_metadata({"session_id": session_id, "signal": payload})

    async def start_outbound_call(self, phone_number: Optional[str] = None) -> str:
        """Starts an outbound call using ElevenLabs Conversational AI API.
        
        Note: ElevenLabs outbound calling via REST API is not publicly available.
        This implementation provides a dry-run mode and placeholder for future integration.
        
        For now, we'll simulate the call flow and prepare for webhook integration.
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

        try:
            # Since ElevenLabs outbound calling REST API is not publicly available,
            # we'll implement a different approach or use their WebSocket API
            
            # For now, let's check what's available and provide a meaningful response
            logger.info("ElevenLabs outbound calling REST API not publicly available")
            logger.info("Available options:")
            logger.info("1. Use ElevenLabs WebSocket API for real-time conversations")
            logger.info("2. Configure webhooks to receive call data from ElevenLabs platform")
            logger.info("3. Use ElevenLabs phone number management if available")
            
            # Generate a call ID for tracking
            import time
            call_id = f"call-{int(time.time())}-{phone_number.replace('+','').replace(' ', '')}"
            
            logger.info("Generated call ID %s for phone %s", call_id, phone_number)
            logger.info("To enable real outbound calls, you need to:")
            logger.info("- Configure outbound calling in ElevenLabs console")
            logger.info("- Set up webhook endpoints for call events")
            logger.info("- Use their WebSocket API for real-time communication")
            
            return call_id
            
        except Exception as exc:
            logger.error("Failed to start outbound call: %s", exc)
            raise
