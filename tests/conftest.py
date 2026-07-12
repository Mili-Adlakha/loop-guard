"""Pytest configuration for loop-guard."""

import os
import socketserver

import pytest
from dotenv import load_dotenv

socketserver.ThreadingMixIn.block_on_close = False
socketserver.ThreadingMixIn.daemon_threads = True

load_dotenv()

os.environ.setdefault('SKIP_LLM_API_KEY_VERIFICATION', 'true')
os.environ.setdefault('ANONYMIZED_TELEMETRY', 'false')

# Re-export scenario fixtures
from scenarios.server import scenario_base_url, scenario_server  # noqa: F401, E402

pytest_plugins = []
