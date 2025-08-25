#!/usr/bin/env python3
"""
Test script for ElevenLabs outbound calling integration.
Run this to verify the API can initiate calls and receive webhooks.
"""

import asyncio
import os
import sys
import requests
from datetime import datetime

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

try:
    from src.adapters.elevenlabs_client import ElevenLabsClient
    from src.infrastructure.settings import load_settings
except ImportError:
    # Fallback for when running from project root
    from adapters.elevenlabs_client import ElevenLabsClient
    from infrastructure.settings import load_settings


async def test_elevenlabs_client():
    """Test the ElevenLabs client connection and outbound call capability."""
    print("🧪 Testing ElevenLabs Client...")
    
    client = ElevenLabsClient()
    
    # Test connection
    await client.connect()
    print(f"✅ Connected: {client._connected}")
    
    if not client._api_key:
        print("⚠️  No API key - running in dry-run mode")
        # Test dry-run call
        call_id = await client.start_outbound_call("+441218161973")
        print(f"📞 Dry-run call ID: {call_id}")
        return
    
    # Test real API call
    try:
        call_id = await client.start_outbound_call("+441218161973")
        print(f"📞 Real call initiated: {call_id}")
    except Exception as e:
        print(f"❌ Call failed: {e}")


def test_webhook_endpoint():
    """Test the webhook endpoint with sample data."""
    print("\n🧪 Testing Webhook Endpoint...")
    
    # Get the LoadBalancer IP
    try:
        import subprocess
        result = subprocess.run(
            ["kubectl", "get", "svc", "streamllm-public", "-n", "app-dev", "-o", "jsonpath='{.status.loadBalancer.ingress[0].ip}'"],
            capture_output=True, text=True, shell=True
        )
        if result.returncode == 0:
            ip = result.stdout.strip().strip("'")
            print(f"📍 LoadBalancer IP: {ip}")
        else:
            print("⚠️  Could not get LoadBalancer IP, using localhost")
            ip = "localhost:8000"
    except Exception:
        print("⚠️  kubectl not available, using localhost")
        ip = "localhost:8000"
    
    # Test webhook with sample data
    webhook_url = f"http://{ip}/webhooks/elevenlabs"
    sample_data = {
        "session_id": f"test-{int(datetime.utcnow().timestamp())}",
        "timestamp": datetime.utcnow().isoformat(),
        "sender": "customer",
        "text": "Hello, I'd like to refinance my mortgage",
        "metadata": {
            "agent_id": "test-agent",
            "language": "en",
            "sentiment": "positive"
        }
    }
    
    try:
        response = requests.post(webhook_url, json=sample_data, timeout=10)
        print(f"📡 Webhook response: {response.status_code}")
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Webhook successful: {result}")
        else:
            print(f"❌ Webhook failed: {response.text}")
    except Exception as e:
        print(f"❌ Webhook test failed: {e}")


def test_call_start_endpoint():
    """Test the call start endpoint."""
    print("\n🧪 Testing Call Start Endpoint...")
    
    # Get the LoadBalancer IP
    try:
        import subprocess
        result = subprocess.run(
            ["kubectl", "get", "svc", "streamllm-public", "-n", "app-dev", "-o", "jsonpath='{.status.loadBalancer.ingress[0].ip}'"],
            capture_output=True, text=True, shell=True
        )
        if result.returncode == 0:
            ip = result.stdout.strip().strip("'")
        else:
            ip = "localhost:8000"
    except Exception:
        ip = "localhost:8000"
    
    # Test call start
    call_url = f"http://{ip}/calls/start?phone=+441218161973"
    
    try:
        response = requests.post(call_url, timeout=10)
        print(f"📞 Call start response: {response.status_code}")
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Call start successful: {result}")
        else:
            print(f"❌ Call start failed: {response.text}")
    except Exception as e:
        print(f"❌ Call start test failed: {e}")


def main():
    """Run all tests."""
    print("🚀 ElevenLabs Integration Test Suite")
    print("=" * 50)
    
    # Load settings
    try:
        settings = load_settings()
        print(f"🔧 Environment: {settings.environment}")
        print(f"🔑 ElevenLabs enabled: {settings.elevenlabs_enabled}")
        print(f"📱 Default number: {settings.elevenlabs_default_number}")
    except Exception as e:
        print(f"⚠️  Settings load failed: {e}")
    
    # Run tests
    asyncio.run(test_elevenlabs_client())
    test_webhook_endpoint()
    test_call_start_endpoint()
    
    print("\n🎯 Test Summary:")
    print("- ElevenLabs client connection")
    print("- Webhook endpoint ingestion")
    print("- Call start endpoint")
    print("\nNext steps:")
    print("1. Set ELEVENLABS_API_KEY in Kubernetes secret")
    print("2. Configure webhook in ElevenLabs console")
    print("3. Test real outbound call")


if __name__ == "__main__":
    main()
