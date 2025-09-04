#!/usr/bin/env python3
import os
import sys

# Ensure 'src' package is importable when running tests from repo root
ROOT = os.path.dirname(os.path.dirname(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import os
import pytest

# Enable pytest-asyncio auto mode for async tests that forget the marker
def pytest_configure(config):
    config.addinivalue_line("markers", "asyncio: mark test as asyncio-based")


@pytest.fixture(scope="session")
def api_key():
    key = os.getenv("ELEVENLABS_API_KEY")
    if not key:
        pytest.skip("ELEVENLABS_API_KEY not set; skipping integration tests depending on it")
    return key


@pytest.fixture(scope="session")
def agent_id():
    agent = os.getenv("ELEVENLABS_AGENT_ID")
    if not agent:
        pytest.skip("ELEVENLABS_AGENT_ID not set; skipping agent integration tests")
    return agent


@pytest.fixture(scope="session")
def base_url():
    # Default to local API for webhook simulator docs test
    return os.getenv("QA_WEBAPP_URL", "http://localhost:8001")
