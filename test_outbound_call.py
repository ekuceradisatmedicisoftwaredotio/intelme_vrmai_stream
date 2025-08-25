#!/usr/bin/env python3
"""
Test script to initiate an actual outbound call using ElevenLabs SDK
"""

import os
import time
import httpx
from elevenlabs.core.client_wrapper import SyncClientWrapper
from elevenlabs.conversational_ai.client import ConversationalAiClient
from elevenlabs.types.outbound_call_recipient import OutboundCallRecipient

def test_outbound_call():
    """Test initiating an actual outbound call"""
    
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
        
        # Create outbound call recipient
        recipient = OutboundCallRecipient(
            phone_number="+447470367649"  # Your test number
        )
        
        # Get current timestamp for scheduling
        current_time = int(time.time())
        
        print(f"\n🚀 Initiating outbound call to {recipient.phone_number}...")
        print(f"   Agent: {tester_agent.name}")
        print(f"   Phone Number: {phone_number.phone_number}")
        print(f"   Scheduled Time: {current_time} (now)")
        
        # Create the batch call (this initiates the outbound call)
        batch_call = client_instance.batch_calls.create(
            call_name="Test Outbound Call",
            agent_id=tester_agent.agent_id,
            agent_phone_number_id=phone_number.phone_number_id,
            recipients=[recipient],
            scheduled_time_unix=current_time
        )
        
        print(f"✅ Outbound call initiated successfully!")
        print(f"   Batch Call ID: {batch_call.batch_call_id}")
        print(f"   Status: {batch_call.status}")
        
        # Get the batch call details
        print("\n📋 Batch Call Details:")
        call_details = client_instance.batch_calls.get(batch_call.batch_call_id)
        print(f"   Status: {call_details.status}")
        print(f"   Recipients: {len(call_details.recipients)}")
        
        for recipient_info in call_details.recipients:
            print(f"     - {recipient_info.phone_number}: {recipient_info.status}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_outbound_call()
