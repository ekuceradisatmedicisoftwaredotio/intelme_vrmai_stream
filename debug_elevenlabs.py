#!/usr/bin/env python3
"""
Debug script to test ElevenLabs client directly
"""

import asyncio
import os
import sys

# Add src to path
sys.path.insert(0, 'src')

async def debug_elevenlabs():
    """Debug the ElevenLabs client"""
    
    # Set environment variables
    os.environ["ELEVENLABS_API_KEY"] = "sk_df5c0882e14e088aa5fba92cd2b827555de725b49f219eb1"
    os.environ["ELEVENLABS_OUTBOUND_NUMBER"] = "+441218161973"
    
    try:
        print("🔍 Testing ElevenLabs client...")
        
        # Test import
        from adapters.elevenlabs_client import ElevenLabsClient
        print("✅ ElevenLabsClient import successful")
        
        # Test client creation
        client = ElevenLabsClient()
        print("✅ ElevenLabsClient created successfully")
        
        # Test connection
        await client.connect()
        print("✅ Connection successful")
        
        # Test outbound call
        print("\n🚀 Testing outbound call...")
        call_id = await client.start_outbound_call("+447470367649")
        print(f"✅ Outbound call successful: {call_id}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(debug_elevenlabs())
