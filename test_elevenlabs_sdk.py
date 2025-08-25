#!/usr/bin/env python3
"""
Test script to explore ElevenLabs SDK for outbound calling functionality
"""

import os
import httpx
from elevenlabs.core.client_wrapper import SyncClientWrapper
from elevenlabs.conversational_ai.client import ConversationalAiClient

def test_elevenlabs_sdk():
    """Test the ElevenLabs SDK to find outbound calling functionality"""
    
    # Get API key from environment
    api_key = os.getenv("ELEVENLABS_API_KEY")
    if not api_key:
        print("❌ ELEVENLABS_API_KEY not set")
        return
    
    print("🔑 API Key found")
    
    try:
        # Create httpx client
        httpx_client = httpx.Client()
        
        # Create client wrapper
        client_wrapper = SyncClientWrapper(
            api_key=api_key,
            base_url="https://api.elevenlabs.io",
            httpx_client=httpx_client
        )
        
        # Initialize the client
        client_instance = ConversationalAiClient(client_wrapper=client_wrapper)
        print("✅ Client initialized successfully")
        
        # List available agents
        print("\n📋 Available Agents:")
        agents = client_instance.agents.list()
        print(f"Found {len(agents.agents)} agents")
        for agent in agents.agents:
            print(f"  - {agent.name} (ID: {agent.agent_id})")
        
        # List phone numbers
        print("\n📞 Available Phone Numbers:")
        phone_numbers = client_instance.phone_numbers.list()
        print(f"Phone numbers response type: {type(phone_numbers)}")
        print(f"Phone numbers content: {phone_numbers}")
        
        # Check batch calls functionality
        print("\n🚀 Batch Calls Client:")
        batch_client = client_instance.batch_calls
        print(f"Batch calls client: {type(batch_client)}")
        print(f"Available methods: {[m for m in dir(batch_client) if not m.startswith('_')]}")
        
        # Try to list batch calls
        try:
            print("\n📋 Batch Calls:")
            batch_calls = batch_client.list()
            print(f"Batch calls response: {batch_calls}")
        except Exception as e:
            print(f"Error listing batch calls: {e}")
        
        # Check conversations functionality
        print("\n💬 Conversations Client:")
        conv_client = client_instance.conversations
        print(f"Conversations client: {type(conv_client)}")
        print(f"Available methods: {[m for m in dir(conv_client) if not m.startswith('_')]}")
        
        # Try to list conversations
        try:
            print("\n📋 Conversations:")
            conversations = conv_client.list()
            print(f"Conversations response: {conversations}")
        except Exception as e:
            print(f"Error listing conversations: {e}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_elevenlabs_sdk()
