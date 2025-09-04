#!/usr/bin/env python3
import os
import sys
import pytest

# Ensure 'src' package is importable when running tests from repo root
ROOT = os.path.dirname(__file__)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def pytest_configure(config):
    config.addinivalue_line("markers", "asyncio: mark test as asyncio-based")


@pytest.fixture(scope="session")
def api_key():
    key = os.getenv("ELEVENLABS_API_KEY")
    if not key:
        pytest.skip("ELEVENLABS_API_KEY not set; skipping tests requiring external ElevenLabs API")
    return key


@pytest.fixture(scope="session")
def agent_id():
    agent = os.getenv("ELEVENLABS_AGENT_ID")
    if not agent:
        pytest.skip("ELEVENLABS_AGENT_ID not set; skipping agent-dependent tests")
    return agent


@pytest.fixture(scope="session")
def base_url():
    # Default QA webapp URL; can be overridden via env
    return os.getenv("QA_WEBAPP_URL", "http://localhost:8001")


def pytest_collection_modifyitems(config, items):
    """Skip E2E/network tests by default unless RUN_E2E=1 is set."""
    run_e2e = os.getenv("RUN_E2E", "0").lower() in ("1", "true", "yes")
    if run_e2e:
        return
    skip_e2e = pytest.mark.skip(reason="E2E/network tests skipped by default; set RUN_E2E=1 to enable")
    for item in items:
        # Skip tests under simulation/, docs/, and E2E tests by default (network/real API usage)
        path = str(item.fspath)
        if "/simulation/" in path or "/docs/" in path or "test_qa_webapp_e2e.py" in path:
            item.add_marker(skip_e2e)


