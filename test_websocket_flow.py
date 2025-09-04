#!/usr/bin/env python3
"""
Test script to verify the complete webhook and WebSocket flow
"""

import asyncio
import websockets
import httpx
import json
import time

async def test_websocket_connection():
    """Test WebSocket connection to the QA webapp"""
    print("🔌 Testing WebSocket connection...")
    
    try:
        # Connect to WebSocket directly on LoadBalancer IP
        async with websockets.connect('ws://74.162.195.162/ws') as websocket:
            print("✅ WebSocket connected successfully!")
            
            # Wait for any messages
            print("📡 Waiting for messages...")
            try:
                message = await asyncio.wait_for(websocket.recv(), timeout=5.0)
                print(f"📨 Received message: {message}")
            except asyncio.TimeoutError:
                print("⏰ No messages received in 5 seconds (this is normal)")
            
            print("✅ WebSocket test completed successfully!")
            
    except Exception as e:
        print(f"❌ WebSocket connection failed: {e}")
        return False
    
    return True

async def test_webhook_flow():
    """Test the complete webhook flow"""
    print("\n🔄 Testing webhook flow...")
    
    # Test data
    test_data = {
        "callId": "test-websocket-123",
        "text": "Hello from test script! This should appear in real-time.",
        "sender": "customer",
        "timestamp": "2025-01-27T10:00:00Z",
        "metadata": {"test": True}
    }
    
    try:
        # Send webhook to QA webapp
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "http://74.162.195.162/api/calls/webhook/elevenlabs",
                json=test_data,
                timeout=10.0
            )
            
            if response.status_code == 200:
                print("✅ Webhook sent successfully!")
                print(f"📊 Response: {response.json()}")
            else:
                print(f"❌ Webhook failed with status {response.status_code}")
                print(f"📊 Response: {response.text}")
                return False
                
    except Exception as e:
        print(f"❌ Webhook test failed: {e}")
        return False
    
    return True

async def test_complete_flow():
    """Test the complete flow: WebSocket + Webhook"""
    print("🚀 Testing complete real-time flow...")
    
    # First establish WebSocket connection
    websocket_task = asyncio.create_task(test_websocket_connection())
    
    # Wait a bit for connection to establish
    await asyncio.sleep(2)
    
    # Then send webhook data
    webhook_task = asyncio.create_task(test_webhook_flow())
    
    # Wait for both to complete
    websocket_result = await websocket_task
    webhook_result = await webhook_task
    
    if websocket_result and webhook_result:
        print("\n🎉 Complete flow test successful!")
        print("📝 The transcript should now appear in real-time on the website")
        return True
    else:
        print("\n❌ Complete flow test failed!")
        return False

async def main():
    """Main test function"""
    print("🧪 Testing ElevenLabs WebSocket and Webhook Integration")
    print("=" * 60)
    
    # Test individual components
    print("\n1️⃣ Testing WebSocket connectivity...")
    websocket_ok = await test_websocket_connection()
    
    print("\n2️⃣ Testing webhook endpoint...")
    webhook_ok = await test_webhook_flow()
    
    # Test complete flow
    if websocket_ok and webhook_ok:
        print("\n3️⃣ Testing complete real-time flow...")
        await test_complete_flow()
    
    print("\n" + "=" * 60)
    print("🏁 Test completed!")

if __name__ == "__main__":
    asyncio.run(main())



