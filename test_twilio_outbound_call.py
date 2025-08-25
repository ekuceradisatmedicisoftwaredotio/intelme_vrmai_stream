#!/usr/bin/env python3
"""
Test script to initiate an outbound call using ElevenLabs Twilio API
"""

import os
import httpx
from elevenlabs.core.client_wrapper import SyncClientWrapper
from elevenlabs.conversational_ai.client import ConversationalAiClient

def test_twilio_outbound_call():
    """Test initiating an outbound call using Twilio API"""
    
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
        
        # Get agent ID (using "Tester 1" which has the phone number)
        print("\n📋 Getting agent details...")
        agents = client_instance.agents.list()
        tester_agent = None
        for agent in agents.agents:
            if agent.name == "Tester 1":
                tester_agent = agent
                break
        
        if not tester_agent:
            print("❌ Tester 1 agent not found")
            return
        
        print(f"✅ Found agent: {tester_agent.name} (ID: {tester_agent.agent_id})")
        
        # Get phone number ID
        print("\n📞 Getting phone number details...")
        phone_numbers = client_instance.phone_numbers.list()
        if not phone_numbers:
            print("❌ No phone numbers found")
            return
        
        phone_number = phone_numbers[0]  # Use the first available phone number
        print(f"✅ Found phone number: {phone_number.phone_number} (ID: {phone_number.phone_number_id})")
        
        print(f"\n🚀 Initiating Twilio outbound call to +447470367649...")
        print(f"   Agent: {tester_agent.name}")
        print(f"   From Phone Number: {phone_number.phone_number}")
        print(f"   To Phone Number: +447470367649")
        
        # Use the Twilio outbound_call method
        outbound_call = client_instance.twilio.outbound_call(
            agent_id=tester_agent.agent_id,
            agent_phone_number_id=phone_number.phone_number_id,
            to_number="+447470367649"
        )
        
        print(f"✅ Outbound call initiated successfully!")
        print(f"   Call ID: {outbound_call.conversation_id}")
        print(f"   Success: {outbound_call.success}")
        print(f"   Message: {outbound_call.message}")
        if hasattr(outbound_call, 'call_sid'):
            print(f"   Call SID: {outbound_call.call_sid}")
        
        # Get conversation details
        print("\n📋 Conversation Details:")
        conversation = client_instance.conversations.get(outbound_call.conversation_id)
        print(f"   Status: {conversation.status}")
        print(f"   Start Time: {conversation.start_time_unix_secs}")
        print(f"   Direction: {conversation.direction}")
        
        # Check what attributes the conversation has
        print(f"\n📋 Conversation object attributes:")
        print(f"   Type: {type(conversation)}")
        print(f"   Available attributes: {[attr for attr in dir(conversation) if not attr.startswith('_')]}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_twilio_outbound_call()
