#!/usr/bin/env python3
"""Capture static demo screenshots for README (no LLM required)."""

from __future__ import annotations

import asyncio
from pathlib import Path

from pytest_httpserver import HTTPServer

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'docs' / 'screenshots'
OUT.mkdir(parents=True, exist_ok=True)


async def main() -> None:
	from browser_use.browser import BrowserProfile, BrowserSession
	from loop_guard.attribute_panel import ensure_attribute_hud, update_attribute_hud
	from loop_guard.attribute_views import (
		ExtractedAttributes,
		SemanticAttributes,
		SpatialAttributes,
		TemporalAttributes,
	)
	from scenarios.pages import SCENARIO_ROUTES

	server = HTTPServer()
	server.start()
	for path, content in SCENARIO_ROUTES.items():
		if path == '/favicon.ico':
			server.expect_request(path).respond_with_data(content, content_type='image/x-icon')
		else:
			server.expect_request(path).respond_with_data(content, content_type='text/html')
	base = f'http://{server.host}:{server.port}'

	session = BrowserSession(
		browser_profile=BrowserProfile(
			headless=True,
			user_data_dir=None,
			window_size={'width': 1280, 'height': 860},
		),
	)
	await session.start()

	for name, path in [
		('01-occlusion-page', '/occlusion'),
		('02-overlay-success', '/overlay'),
	]:
		await session.navigate_to(f'{base}{path}')
		await asyncio.sleep(0.5)
		if path == '/occlusion':
			await ensure_attribute_hud(session)
			await update_attribute_hud(
				session,
				ExtractedAttributes(
					spatial=SpatialAttributes(
						target_index=3,
						target_tag='BUTTON',
						target_label='Confirm order',
						bounds={'x': 380, 'y': 720, 'width': 520, 'height': 48},
						click_point={'x': 640, 'y': 744},
						hit_test_matches=False,
						occluded=True,
						occluder_tag='DIV',
						occluder_label='#promo-bar "Free express shipping"',
					),
					semantic=SemanticAttributes(
						page_url=f'{base}{path}',
						page_title='Checkout',
						semantic_node_id='a1b2c3d4e5f6',
						interactive_element_count=2,
						planned_action="click({'index': 3})",
						action_hash='click|3',
						dead_edge_detected=False,
						transition_edge_count=0,
					),
					temporal=TemporalAttributes(
						document_ready_state='complete',
						page_ready=True,
						pending_network_requests=0,
					),
				),
				p_loop=0.95,
				suppress=True,
				cause='A',
			)
			await asyncio.sleep(0.3)

		page = await session.get_current_page()
		assert page is not None
		session_id = await page._ensure_session()
		result = await session.cdp_client.send.Page.captureScreenshot(
			params={'format': 'png'},
			session_id=session_id,
		)
		import base64

		(OUT / f'{name}.png').write_bytes(base64.b64decode(result['data']))
		print(f'Wrote {OUT / f"{name}.png"}')

	await session.kill()
	server.stop()


if __name__ == '__main__':
	asyncio.run(main())
