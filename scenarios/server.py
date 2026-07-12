"""HTTP server fixture for loop-guard scenario pages."""

from __future__ import annotations

import pytest
from pytest_httpserver import HTTPServer

from scenarios.pages import SCENARIO_ROUTES


@pytest.fixture(scope='session')
def scenario_server() -> HTTPServer:
	server = HTTPServer()
	server.start()
	for path, content in SCENARIO_ROUTES.items():
		if path == '/favicon.ico':
			server.expect_request(path).respond_with_data(content, content_type='image/x-icon')
		else:
			server.expect_request(path).respond_with_data(content, content_type='text/html')
	yield server
	server.stop()


@pytest.fixture(scope='session')
def scenario_base_url(scenario_server: HTTPServer) -> str:
	return f'http://{scenario_server.host}:{scenario_server.port}'
