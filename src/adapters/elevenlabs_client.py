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
        if not self._api_key:
            logger.warning("ELEVENLABS_API_KEY is not set; running in dry-run mode")
            self._connected = True
            return
        
        try:
            # Test connection by fetching available agents
            response = requests.get(f"{self._base_url}/conversational-ai/agents", headers=self._headers)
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
        if not self._connected:
            raise RuntimeError("ElevenLabsClient not connected")
        logger.info("Signal to ElevenLabs session %s: %s", session_id, payload)

    async def start_outbound_call(self, phone_number: Optional[str] = None) -> str:
        """Starts an outbound call using ElevenLabs Conversational AI API.
        
        Requires:
        - ELEVENLABS_API_KEY set
        - Agent assigned to Twilio number in ElevenLabs console
        - Phone number in E.164 format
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
            # Get available agents to find the one assigned to our Twilio number
            agents_response = requests.get(f"{self._base_url}/conversational-ai/agents", headers=self._headers)
            if agents_response.status_code != 200:
                raise RuntimeError(f"Failed to fetch agents: {agents_response.status_code}")
            
            agents = agents_response.json()
            if not agents:
                raise RuntimeError("No agents found in ElevenLabs account")
            
            # Use first available agent (you can customize this logic)
            agent_id = agents[0]["agent_id"]
            logger.info("Using agent %s for outbound call", agent_id)
            
            # Get phone numbers to find our Twilio number
            numbers_response = requests.get(f"{self._base_url}/conversational-ai/phone-numbers", headers=self._headers)
            if numbers_response.status_code != 200:
                raise RuntimeError(f"Failed to fetch phone numbers: {numbers_response.status_code}")
            
            numbers = numbers_response.json()
            if not numbers:
                raise RuntimeError("No phone numbers found in ElevenLabs account")
            
            # Find our Twilio number (you can customize this logic)
            twilio_number = None
            for number in numbers:
                if number.get("provider") == "twilio":
                    twilio_number = number["phone_number"]
                    break
            
            if not twilio_number:
                raise RuntimeError("No Twilio phone number found in ElevenLabs account")
            
            logger.info("Using Twilio number %s for outbound call", twilio_number)
            
            # Initiate outbound call
            call_payload = {
                "agent_id": agent_id,
                "phone_number": phone_number,
                "from_phone_number": twilio_number
            }
            
            call_response = requests.post(
                f"{self._base_url}/conversational-ai/phone-numbers/{twilio_number}/outbound-call",
                headers=self._headers,
                json=call_payload
            )
            
            if call_response.status_code == 200:
                call_data = call_response.json()
                call_id = call_data.get("call_id", f"call-{int(os.urandom(4).hex(), 16)}")
                logger.info("Outbound call initiated successfully: %s", call_id)
                return call_id
            else:
                error_msg = f"Failed to initiate call: {call_response.status_code} - {call_response.text}"
                logger.error(error_msg)
                raise RuntimeError(error_msg)
                
        except Exception as exc:
            logger.error("Failed to start outbound call: %s", exc)
            raise
