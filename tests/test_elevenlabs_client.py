import pytest

from src.adapters.elevenlabs_client import ElevenLabsClient

@pytest.mark.asyncio
async def test_elevenlabs_client_connect_and_signal():
	client = ElevenLabsClient()
	await client.connect()
	await client.send_signal("test-session", {"hello": "world"})
	assert getattr(client, "_connected", False) is True


@pytest.mark.asyncio
async def test_outbound_call_dry_run_no_api_key(monkeypatch):
	monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
	monkeypatch.setenv("ELEVENLABS_OUTBOUND_NUMBER", "+44 7470 367649")
	client = ElevenLabsClient()
	await client.connect()
	call_id = await client.start_outbound_call()
	assert call_id.startswith("dryrun-")
