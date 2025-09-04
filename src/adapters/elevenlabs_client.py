#!/usr/bin/env python3
from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime
from typing import Optional, Callable, Dict, Any
import aiohttp
import websockets
from elevenlabs.core.client_wrapper import SyncClientWrapper
from elevenlabs.conversational_ai.client import ConversationalAiClient
from elevenlabs.types.outbound_call_recipient import OutboundCallRecipient

# Use absolute import
from src.infrastructure.settings import load_settings

logger = logging.getLogger(__name__)

class ElevenLabsClient:
    """Client for interacting with ElevenLabs Conversational AI API"""
    
    def __init__(self):
        self.settings = load_settings()
        self._api_key = self.settings.elevenlabs_api_key
        self._agent_id = self.settings.elevenlabs_agent_id
        self._connected = False
        self._active_conversations: Dict[str, Dict[str, Any]] = {}
        self._client_instance = None
        
        # Initialize the ElevenLabs SDK client
        if self._api_key:
            try:
                # Create httpx client
                import httpx
                httpx_client = httpx.Client()
                
                # Create client wrapper
                client_wrapper = SyncClientWrapper(
                    api_key=self._api_key,
                    base_url="https://api.elevenlabs.io",
                    httpx_client=httpx_client
                )
                
                # Initialize the client
                self._client_instance = ConversationalAiClient(client_wrapper=client_wrapper)
                logger.info("ElevenLabs SDK client initialized successfully")
            except Exception as e:
                logger.error("Failed to initialize ElevenLabs SDK client: %s", e)
                self._client_instance = None

    async def connect(self) -> None:
        """Test connection to ElevenLabs API"""
        if not self._api_key:
            logger.warning("No API key provided - running in dry-run mode")
            self._connected = True
            return
            
        try:
            # Test connection by listing agents (this should work)
            agents = self._client_instance.agents.list()
            logger.info("Connected to ElevenLabs API successfully")
            logger.info("Found %d agents", len(agents.agents))
            self._connected = True
        except Exception as exc:
            logger.error("Failed to connect to ElevenLabs API: %s", exc)
            self._connected = False
            raise

    async def start_outbound_call(self, phone_number: Optional[str] = None) -> str:
        """Starts an actual outbound call using ElevenLabs Twilio API.
        
        This method initiates a real phone call to the specified number.
        """
        logger.info(f"ElevenLabsClient.start_outbound_call called with phone_number={phone_number}")
        
        if not self._connected:
            logger.info("Not connected, calling connect()")
            await self.connect()

        if phone_number is None:
            phone_number = self.settings.elevenlabs_default_number or ""
            logger.info(f"Using default phone number: {phone_number}")
        if not phone_number:
            logger.error("No phone number provided and no default set")
            raise ValueError("phone_number not provided and ELEVENLABS_OUTBOUND_NUMBER not set")

        if not self._api_key or not self._client_instance:
            fake_call_id = f"dryrun-{phone_number.replace('+','').replace(' ', '')}"
            logger.info("[dry-run] Would start outbound call to %s -> callId=%s", phone_number, fake_call_id)
            return fake_call_id

        try:
            # Get agent ID (using the first available agent for now)
            agents = self._client_instance.agents.list()
            if not agents.agents:
                raise ValueError("No agents found in ElevenLabs account")
            
            agent = agents.agents[0]  # Use first available agent
            logger.info("Using agent: %s (ID: %s)", agent.name, agent.agent_id)
            
            # Get phone number ID
            phone_numbers = self._client_instance.phone_numbers.list()
            if not phone_numbers:
                raise ValueError("No phone numbers found in ElevenLabs account")
            
            phone_number_info = phone_numbers[0]  # Use first available phone number
            logger.info("Using phone number: %s (ID: %s)", phone_number_info.phone_number, phone_number_info.phone_number_id)
            
            # Initiate the outbound call using Twilio API
            logger.info("Initiating outbound call to %s...", phone_number)
            outbound_call = self._client_instance.twilio.outbound_call(
                agent_id=agent.agent_id,
                agent_phone_number_id=phone_number_info.phone_number_id,
                to_number=phone_number
            )
            
            # Store conversation state
            session_id = outbound_call.conversation_id
            self._active_conversations[session_id] = {
                "phone_number": phone_number,
                "agent_id": agent.agent_id,
                "agent_name": agent.name,
                "from_phone_number": phone_number_info.phone_number,
                "start_time": datetime.utcnow(),
                "status": "initiated",
                "call_sid": getattr(outbound_call, 'call_sid', None),
                "success": outbound_call.success
            }
            
            logger.info("Outbound call initiated successfully!")
            logger.info("Call ID: %s", session_id)
            logger.info("Status: %s", outbound_call.success)
            if hasattr(outbound_call, 'call_sid'):
                logger.info("Call SID: %s", outbound_call.call_sid)
            
            return session_id
            
        except Exception as exc:
            logger.error("Failed to start outbound call: %s", exc)
            raise

    async def start_websocket_conversation(self, session_id: str, callbacks: Dict[str, Callable]) -> None:
        """Start a WebSocket conversation for real-time communication"""
        if not self._api_key:
            logger.warning("No API key provided - cannot start WebSocket conversation")
            return
            
        try:
            # Get conversation details
            conversation = self._client_instance.conversations.get(session_id)
            logger.info("WebSocket conversation started for session: %s", session_id)
            logger.info("Conversation status: %s", conversation.status)
            
            # In a real implementation, you would connect to the WebSocket
            # and handle real-time communication
            # For now, we'll just log that the conversation is ready
            
        except Exception as exc:
            logger.error("Failed to start WebSocket conversation: %s", exc)
            raise

    def _get_webhook_url(self) -> str:
        """Get the public webhook URL for ElevenLabs to send events"""
        return f"{self.settings.public_base_url}/webhooks/elevenlabs"

    async def disconnect(self) -> None:
        """Clean up resources"""
        self._connected = False
        logger.info("ElevenLabs client disconnected")

    def get_conversation_status(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get the status of a conversation"""
        return self._active_conversations.get(session_id)
