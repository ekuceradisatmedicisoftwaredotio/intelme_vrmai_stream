#!/usr/bin/env python3
"""
Test webhook with valid signature to verify forwarding works
"""

import hmac
import hashlib
import httpx
import json

def test_webhook_with_signature():
    """Test the main webhook endpoint with valid signature"""
    
    # Test data
    test_data = {
        "session_id": "conv_1201k3r6svwkey3v7rccvwxvapqc",  # Use your actual call ID
        "timestamp": "2025-01-27T12:25:28Z",
        "sender": "customer",
        "text": "Hello, this is a test transcript from ElevenLabs",
        "metadata": {
            "confidence": 0.95,
            "language": "en",
            "duration_seconds": 5
        }
    }
    
    # Webhook secret (this should match what's in your environment)
    webhook_secret = "webhook-secret-d2211b59ae580c8e865adfb026df5be5"
    
    # Create signature
    body = json.dumps(test_data).encode('utf-8')
    signature = hmac.new(webhook_secret.encode('utf-8'), body, hashlib.sha256).hexdigest()
    
    print(f"🔐 Testing webhook with signature: {signature[:16]}...")
    print(f"📤 Sending data: {json.dumps(test_data, indent=2)}")
    
    try:
        # Send to main webhook endpoint
        response = httpx.post(
            "https://streamllm-apim.azure-api.net/webhooks/elevenlabs",
            json=test_data,
            headers={
                "Content-Type": "application/json",
                "x-elevenlabs-signature": signature
            },
            timeout=10.0
        )
        
        print(f"📥 Response Status: {response.status_code}")
        print(f"📥 Response Body: {response.text}")
        
        if response.status_code == 200:
            print("✅ Webhook accepted successfully!")
            print("🔄 Data should now be forwarded to QA webapp")
            return True
        else:
            print(f"❌ Webhook failed with status {response.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ Webhook test failed: {e}")
        return False

if __name__ == "__main__":
    print("🧪 Testing ElevenLabs Webhook with Valid Signature")
    print("=" * 60)
    
    success = test_webhook_with_signature()
    
    if success:
        print("\n🎯 Next steps:")
        print("1. Check QA webapp logs for webhook forwarding")
        print("2. Verify WebSocket connections are established")
        print("3. Check if transcripts appear on the website")
    else:
        print("\n❌ Webhook test failed - check configuration")
    
    print("\n" + "=" * 60)



