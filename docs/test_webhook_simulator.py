#!/usr/bin/env python3
"""
ElevenLabs Webhook Simulator for Testing
========================================

This script simulates ElevenLabs webhook calls to test the end-to-end flow
without needing actual phone calls.

Usage:
    python docs/test_webhook_simulator.py --url http://localhost:8000
"""

import asyncio
import aiohttp
import json
import time
import argparse
from datetime import datetime, timezone

# Sample conversation script
CONVERSATION_SCRIPT = [
    {"sender": "agent", "text": "Hello! Thank you for calling. How can I help you today?", "delay": 1},
    {"sender": "customer", "text": "Hi, I'm interested in refinancing my mortgage.", "delay": 2},
    {"sender": "agent", "text": "Great! I'd be happy to help you with that. What's your current interest rate?", "delay": 1.5},
    {"sender": "customer", "text": "It's currently at 4.5%, and I'm hoping to get something better.", "delay": 2.5},
    {"sender": "agent", "text": "That's a good rate, but we might be able to do better. What's the current balance on your loan?", "delay": 2},
    {"sender": "customer", "text": "About $350,000 remaining, and I have about 20 years left on the term.", "delay": 3},
    {"sender": "agent", "text": "Perfect. With current market rates, we could potentially get you down to around 3.8%. Would you like me to run some numbers?", "delay": 2},
    {"sender": "customer", "text": "Yes, that sounds great! How much would that save me monthly?", "delay": 1.5},
    {"sender": "agent", "text": "Based on a $350,000 loan at 3.8% for 20 years, your monthly payment would be approximately $2,065, saving you about $125 per month.", "delay": 3},
    {"sender": "customer", "text": "Wow, that's a significant saving! What do I need to do to get started?", "delay": 2},
    {"sender": "agent", "text": "I'll need to gather some financial information and we can start the pre-approval process. Do you have time for a few questions?", "delay": 2.5},
    {"sender": "customer", "text": "Absolutely! I'm ready to proceed.", "delay": 1},
]

async def send_webhook(session, base_url, webhook_data):
    """Send a single webhook request"""
    url = f"{base_url}/api/calls/webhook/elevenlabs"
    headers = {
        "Content-Type": "application/json",
        "x-elevenlabs-signature": "webhook-secret-d2211b59ae580c8e865adfb026df5be5"
    }
    
    try:
        async with session.post(url, json=webhook_data, headers=headers) as response:
            result = await response.json()
            print(f"✅ Sent: {webhook_data['sender']}: {webhook_data['text'][:50]}...")
            return response.status == 200
    except Exception as e:
        print(f"❌ Error sending webhook: {e}")
        return False

async def simulate_conversation(base_url, conversation_id="test-conv-123"):
    """Simulate a complete conversation with realistic timing"""
    print(f"🎤 Starting conversation simulation...")
    print(f"📞 Conversation ID: {conversation_id}")
    print(f"🌐 Target URL: {base_url}")
    print("-" * 60)
    
    async with aiohttp.ClientSession() as session:
        for i, turn in enumerate(CONVERSATION_SCRIPT):
            # Create webhook payload
            webhook_data = {
                "conversation_id": conversation_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "sender": turn["sender"],
                "text": turn["text"],
                "metadata": {
                    "confidence": 0.95 if turn["sender"] == "agent" else 0.87,
                    "language": "en",
                    "duration_seconds": len(turn["text"]) // 10,  # Rough estimate
                    "turn_number": i + 1
                }
            }
            
            # Send webhook
            success = await send_webhook(session, base_url, webhook_data)
            if not success:
                print(f"❌ Failed to send webhook for turn {i + 1}")
                break
            
            # Wait before next turn (simulate real conversation timing)
            await asyncio.sleep(turn["delay"])
    
    print("-" * 60)
    print("🎉 Conversation simulation completed!")

async def test_single_webhook(base_url):
    """Send a single test webhook"""
    print("🧪 Sending single test webhook...")
    
    webhook_data = {
        "conversation_id": "test-single-123",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "sender": "customer",
        "text": "This is a test webhook message to verify the system is working.",
        "metadata": {
            "confidence": 0.95,
            "language": "en",
            "duration_seconds": 3
        }
    }
    
    async with aiohttp.ClientSession() as session:
        success = await send_webhook(session, base_url, webhook_data)
        if success:
            print("✅ Test webhook sent successfully!")
        else:
            print("❌ Test webhook failed!")

async def main():
    parser = argparse.ArgumentParser(description="ElevenLabs Webhook Simulator")
    parser.add_argument("--url", default="http://localhost:8000", help="Base URL of the test server")
    parser.add_argument("--mode", choices=["single", "conversation"], default="conversation", 
                       help="Test mode: single webhook or full conversation")
    parser.add_argument("--conversation-id", default=f"test-conv-{int(time.time())}", 
                       help="Conversation ID to use")
    
    args = parser.parse_args()
    
    print("🎯 ElevenLabs Webhook Simulator")
    print("=" * 60)
    
    if args.mode == "single":
        await test_single_webhook(args.url)
    else:
        await simulate_conversation(args.url, args.conversation_id)

if __name__ == "__main__":
    asyncio.run(main())


