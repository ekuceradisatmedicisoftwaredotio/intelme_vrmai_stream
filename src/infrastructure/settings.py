#!/usr/bin/env python3
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Settings:
    # OpenAI
    openai_api_key: Optional[str] = None
    openai_organization: Optional[str] = None
    openai_model: str = "gpt-4o"
    openai_embedding_model: str = "text-embedding-3-large"
    
    # Azure
    azure_service_bus_connection: Optional[str] = None
    azure_service_bus_topic: str = "rm-events"
    azure_service_bus_subscription: str = "reasoner-workers"
    azure_cosmos_connection: Optional[str] = None
    azure_cosmos_database: str = "streamllm"
    azure_cosmos_container: str = "conversations"
    
    # Pinecone
    pinecone_api_key: Optional[str] = None
    pinecone_environment: str = "gcp-starter"
    pinecone_index: str = "streamllm"
    
    # Redis
    redis_url: str = "redis://localhost:6379"
    
    # ElevenLabs
    elevenlabs_enabled: bool = os.getenv("ELEVENLABS_ENABLED", "false").lower() in ("1", "true", "yes")
    elevenlabs_api_key: Optional[str] = None
    elevenlabs_default_number: Optional[str] = None
    elevenlabs_webhook_secret: Optional[str] = None
    elevenlabs_agent_id: Optional[str] = None
    
    # Public URL for webhooks
    public_base_url: str = os.getenv("PUBLIC_BASE_URL", "http://localhost:8000")

    # LangSmith (optional)
    langsmith_api_key: Optional[str] = None
    langsmith_project: Optional[str] = None


def load_settings() -> Settings:
    return Settings(
        openai_api_key=os.getenv("OPENAI_API_KEY"),
        openai_organization=os.getenv("OPENAI_ORGANIZATION"),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o"),
        openai_embedding_model=os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-large"),
        azure_service_bus_connection=os.getenv("AZURE_SERVICE_BUS_CONNECTION"),
        azure_service_bus_topic=os.getenv("AZURE_SERVICE_BUS_TOPIC", "rm-events"),
        azure_service_bus_subscription=os.getenv("AZURE_SERVICE_BUS_SUBSCRIPTION", "reasoner-workers"),
        azure_cosmos_connection=os.getenv("AZURE_COSMOS_CONNECTION"),
        azure_cosmos_database=os.getenv("AZURE_COSMOS_DATABASE", "streamllm"),
        azure_cosmos_container=os.getenv("AZURE_COSMOS_CONTAINER", "conversations"),
        pinecone_api_key=os.getenv("PINECONE_API_KEY"),
        pinecone_environment=os.getenv("PINECONE_ENVIRONMENT", "gcp-starter"),
        pinecone_index=os.getenv("PINECONE_INDEX", "streamllm"),
        redis_url=os.getenv("REDIS_URL", "redis://localhost:6379"),
        elevenlabs_enabled=os.getenv("ELEVENLABS_ENABLED", "false").lower() in ("1", "true", "yes"),
        elevenlabs_api_key=os.getenv("ELEVENLABS_API_KEY"),
        elevenlabs_default_number=os.getenv("ELEVENLABS_OUTBOUND_NUMBER"),
        elevenlabs_webhook_secret=os.getenv("ELEVENLABS_WEBHOOK_SECRET"),
        elevenlabs_agent_id=os.getenv("ELEVENLABS_AGENT_ID"),
        public_base_url=os.getenv("PUBLIC_BASE_URL", "http://localhost:8000"),
        langsmith_api_key=os.getenv("LANGSMITH_API_KEY"),
        langsmith_project=os.getenv("LANGSMITH_PROJECT"),
    )
