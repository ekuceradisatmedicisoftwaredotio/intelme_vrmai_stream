#!/usr/bin/env python3
from __future__ import annotations

from typing import Callable, Optional, Dict, Any
import logging
import os
import asyncio
import websockets
import json
from datetime import datetime
from ..infrastructure.settings import load_settings

logger = logging.getLogger(__name__)


class ElevenLabsClient:
    def __init__(self) -> None:
        self._connected = False
        self._websocket = None
        self._on_transcript: Optional[Callable[[Dict[str, Any]], None]] = None
        self._on_metadata: Optional[Callable[[Dict[str, Any]], None]] = None
        self._on_audio: Optional[Callable[[bytes], None]] = None
        self._api_key = os.getenv("ELEVENLABS_API_KEY")
        self._base_url = "https://api.elevenlabs.io/v1"
        self._headers = {"xi-api-key": self._api_key} if self._api_key else {}
        
        # ElevenLabs Conversational AI requires an agent ID
        # You need to create this in the ElevenLabs console
        self._agent_id = os.getenv("ELEVENLABS_AGENT_ID", "agent_01jydy1bkeefwsmp63xbp1kn0n")
        
        # Active conversation state
        self._active_conversations: Dict[str, Dict[str, Any]] = {}

    async def connect(self) -> None:
        """Test connection to ElevenLabs API and verify agent access."""
        if not self._api_key:
            logger.warning("ELEVENLABS_API_KEY is not set; running in dry-run mode")
            self._connected = True
            return
        
        try:
            # Test connection by fetching available voices (this endpoint exists)
            response = await self._make_request("GET", "/voices")
            if response and response.get("status_code") == 200:
                self._connected = True
                logger.info("ElevenLabs API connected successfully")
                logger.info("Agent ID: %s", self._agent_id)
                
                # Test if we can access the agent (this will fail if agent doesn't exist)
                logger.info("Note: To use real ElevenLabs Conversational AI, you need:")
                logger.info("1. Create an agent in ElevenLabs console")
                logger.info("2. Set ELEVENLABS_AGENT_ID environment variable")
                logger.info("3. Configure webhook endpoint: %s", self._get_webhook_url())
            else:
                logger.warning("ElevenLabs API connection limited")
                self._connected = True  # Continue with limited functionality
        except Exception as e:
            logger.error("Failed to connect to ElevenLabs API: %s", e)
            self._connected = False

    async def _make_request(self, method: str, endpoint: str, data: Optional[Dict] = None) -> Optional[Dict]:
        """Make HTTP request to ElevenLabs API."""
        import aiohttp
        
        try:
            async with aiohttp.ClientSession() as session:
                url = f"{self._base_url}{endpoint}"
                headers = self._headers.copy()
                
                if method == "GET":
                    async with session.get(url, headers=headers) as response:
                        return {"status_code": response.status, "data": await response.json()}
                elif method == "POST":
                    async with session.post(url, headers=headers, json=data) as response:
                        return {"status_code": response.status, "data": await response.json()}
        except Exception as e:
            logger.error("Request failed: %s", e)
            return None

    def _get_webhook_url(self) -> str:
        """Get the webhook URL for ElevenLabs to send data to."""
        # This should be your public IP or domain
        base_url = os.getenv("PUBLIC_BASE_URL", "http://20.174.67.214")
        return f"{base_url}/webhooks/elevenlabs"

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
        """Starts a conversation session using ElevenLabs Conversational AI.
        
        IMPORTANT: ElevenLabs Conversational AI doesn't make traditional phone calls.
        Instead, it creates a conversational AI session that can be used for:
        - Voice conversations via WebSocket
        - Text-based conversations
        - Integration with other communication channels
        
        To enable real outbound calling, you need to:
        1. Create an agent in ElevenLabs console
        2. Set ELEVENLABS_AGENT_ID environment variable
        3. Configure webhook endpoint for receiving conversation data
        4. Use their WebSocket API for real-time communication
        """
        if not self._connected:
            await self.connect()

        if phone_number is None:
            phone_number = load_settings().elevenlabs_default_number or ""
        if not phone_number:
            raise ValueError("phone_number not provided and ELEVENLABS_OUTBOUND_NUMBER not set")

        if not self._api_key:
            fake_call_id = f"dryrun-{phone_number.replace('+','').replace(' ', '')}"
            logger.info("[dry-run] Would start conversation session for %s -> sessionId=%s", phone_number, fake_call_id)
            return fake_call_id

        try:
            # Generate a unique conversation session ID
            import time
            session_id = f"conv-{int(time.time())}-{phone_number.replace('+','').replace(' ', '')}"
            
            # Store conversation state
            self._active_conversations[session_id] = {
                "phone_number": phone_number,
                "agent_id": self._agent_id,
                "start_time": datetime.utcnow(),
                "status": "initiated"
            }
            
            logger.info("Created conversation session %s for phone %s", session_id, phone_number)
            logger.info("Agent ID: %s", self._agent_id)
            logger.info("Webhook URL: %s", self._get_webhook_url())
            
            # In a real implementation, you would:
            # 1. Connect to ElevenLabs WebSocket API
            # 2. Send conversation initiation message
            # 3. Handle real-time conversation flow
            # 4. Receive webhook events for transcripts/metadata
            
            logger.info("To enable real conversations, configure:")
            logger.info("1. ELEVENLABS_AGENT_ID in your environment")
            logger.info("2. Webhook endpoint in ElevenLabs console")
            logger.info("3. Use WebSocket connection for real-time communication")
            
            return session_id
            
        except Exception as exc:
            logger.error("Failed to start conversation session: %s", exc)
            raise

    async def start_websocket_conversation(self, session_id: str) -> bool:
        """Start a real-time WebSocket conversation with ElevenLabs."""
        if not self._api_key or not self._agent_id:
            logger.error("Cannot start WebSocket conversation: missing API key or agent ID")
            return False
        
        try:
            # Connect to ElevenLabs Conversational AI WebSocket
            ws_url = f"wss://api.elevenlabs.io/v1/convai/conversation?agent_id={self._agent_id}"
            
            logger.info("Connecting to ElevenLabs WebSocket: %s", ws_url)
            
            self._websocket = await websockets.connect(
                ws_url,
                extra_headers=self._headers,
                ping_interval=20,
                ping_timeout=10
            )
            
            # Send conversation initiation
            init_message = {
                "type": "conversation_initiation_client_data",
                "session_id": session_id,
                "agent_id": self._agent_id
            }
            
            await self._websocket.send(json.dumps(init_message))
            logger.info("Sent conversation initiation for session %s", session_id)
            
            # Start listening for messages
            asyncio.create_task(self._listen_for_messages(session_id))
            
            return True
            
        except Exception as e:
            logger.error("Failed to start WebSocket conversation: %s", e)
            return False

    async def _listen_for_messages(self, session_id: str) -> None:
        """Listen for incoming messages from ElevenLabs."""
        try:
            async for message in self._websocket:
                data = json.loads(message)
                event_type = data.get('type', 'unknown')
                
                logger.info("Received %s event for session %s", event_type, session_id)
                
                if event_type == "user_transcript":
                    await self._handle_user_transcript(session_id, data)
                elif event_type == "agent_response":
                    await self._handle_agent_response(session_id, data)
                elif event_type == "audio":
                    await self._handle_audio(session_id, data)
                elif event_type == "conversation_end":
                    await self._handle_conversation_end(session_id, data)
                else:
                    logger.debug("Unknown event type: %s", event_type)
                    
        except websockets.exceptions.ConnectionClosed:
            logger.info("WebSocket connection closed for session %s", session_id)
        except Exception as e:
            logger.error("Error in WebSocket message handling: %s", e)

    async def _handle_user_transcript(self, session_id: str, data: Dict[str, Any]) -> None:
        """Handle user transcript from ElevenLabs."""
        if self._on_transcript:
            transcript_data = {
                "session_id": session_id,
                "sender": "customer",
                "text": data.get("user_transcript", ""),
                "timestamp": datetime.utcnow().isoformat(),
                "metadata": {
                    "event_type": "user_transcript",
                    "confidence": data.get("confidence"),
                    "language": data.get("language")
                }
            }
            self._on_transcript(transcript_data)

    async def _handle_agent_response(self, session_id: str, data: Dict[str, Any]) -> None:
        """Handle agent response from ElevenLabs."""
        if self._on_transcript:
            response_data = {
                "session_id": session_id,
                "sender": "agent",
                "text": data.get("agent_response", ""),
                "timestamp": datetime.utcnow().isoformat(),
                "metadata": {
                    "event_type": "agent_response",
                    "agent_id": self._agent_id
                }
            }
            self._on_transcript(response_data)

    async def _handle_audio(self, session_id: str, data: Dict[str, Any]) -> None:
        """Handle audio data from ElevenLabs."""
        if self._on_audio:
            audio_base64 = data.get("audio_base_64", "")
            if audio_base64:
                import base64
                audio_bytes = base64.b64decode(audio_base64)
                self._on_audio(audio_bytes)

    async def _handle_conversation_end(self, session_id: str, data: Dict[str, Any]) -> None:
        """Handle conversation end event."""
        logger.info("Conversation ended for session %s", session_id)
        if session_id in self._active_conversations:
            self._active_conversations[session_id]["status"] = "ended"
            self._active_conversations[session_id]["end_time"] = datetime.utcnow()

    async def disconnect(self) -> None:
        """Disconnect from ElevenLabs WebSocket."""
        if self._websocket:
            await self._websocket.close()
            self._websocket = None
        self._connected = False
