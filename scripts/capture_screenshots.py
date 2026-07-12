#!/usr/bin/env python3
"""Capture static demo screenshots for README (no LLM required)."""

from __future__ import annotations

import asyncio
import base64
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Awaitable

from pytest_httpserver import HTTPServer

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'docs' / 'screenshots'
OUT.mkdir(parents=True, exist_ok=True)


@dataclass
class CaptureSpec:
	name: str
	path: str
	caption: str
	setup: Callable[..., Awaitable[None]] | None = None


async def _hud_occlusion_suppressed(session, base: str) -> None:
	from loop_guard.attribute_panel import ensure_attribute_hud, update_attribute_hud
	from loop_guard.attribute_views import (
		ExtractedAttributes,
		SemanticAttributes,
		SpatialAttributes,
		TemporalAttributes,
	)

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
				page_url=f'{base}/occlusion',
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


async def _hud_fail_loop_suppressed(session, base: str) -> None:
	from loop_guard.attribute_panel import ensure_attribute_hud, update_attribute_hud
	from loop_guard.attribute_views import (
		ExtractedAttributes,
		SemanticAttributes,
		SpatialAttributes,
		TemporalAttributes,
	)

	await ensure_attribute_hud(session)
	await update_attribute_hud(
		session,
		ExtractedAttributes(
			spatial=SpatialAttributes(
				target_index=1,
				target_tag='BUTTON',
				target_label='Next',
				bounds={'x': 380, 'y': 280, 'width': 120, 'height': 44},
				click_point={'x': 440, 'y': 302},
				hit_test_matches=False,
				occluded=True,
				occluder_tag='DIV',
				occluder_label='#click-blocker (invisible overlay)',
			),
			semantic=SemanticAttributes(
				page_url=f'{base}/fail-loop',
				page_title='Checkout - Step 1',
				semantic_node_id='deadbeef0001',
				interactive_element_count=1,
				planned_action="click({'index': 1})",
				action_hash='click|1',
				dead_edge_detected=True,
				transition_edge_count=3,
			),
			temporal=TemporalAttributes(
				document_ready_state='complete',
				page_ready=True,
				pending_network_requests=0,
			),
		),
		p_loop=0.92,
		suppress=True,
		cause='A',
	)


async def _hud_form_fail_suppressed(session, base: str) -> None:
	from loop_guard.attribute_panel import ensure_attribute_hud, update_attribute_hud
	from loop_guard.attribute_views import (
		ExtractedAttributes,
		SemanticAttributes,
		SpatialAttributes,
		TemporalAttributes,
	)

	await ensure_attribute_hud(session)
	await update_attribute_hud(
		session,
		ExtractedAttributes(
			spatial=SpatialAttributes(
				target_index=3,
				target_tag='BUTTON',
				target_label='Next',
				bounds={'x': 16, 'y': 320, 'width': 80, 'height': 40},
				click_point={'x': 56, 'y': 340},
				hit_test_matches=True,
				occluded=False,
				occluder_tag=None,
				occluder_label=None,
			),
			semantic=SemanticAttributes(
				page_url=f'{base}/form-fail',
				page_title='Registration',
				semantic_node_id='formfail001',
				interactive_element_count=3,
				planned_action="click({'index': 3})",
				action_hash='click|3',
				dead_edge_detected=True,
				transition_edge_count=2,
			),
			temporal=TemporalAttributes(
				document_ready_state='complete',
				page_ready=True,
				pending_network_requests=0,
			),
		),
		p_loop=0.88,
		suppress=True,
		cause='B',
	)


async def _hud_slow_xhr_waiting(session, base: str) -> None:
	from loop_guard.attribute_panel import ensure_attribute_hud, update_attribute_hud
	from loop_guard.attribute_views import (
		ExtractedAttributes,
		SemanticAttributes,
		SpatialAttributes,
		TemporalAttributes,
	)

	await ensure_attribute_hud(session)
	await update_attribute_hud(
		session,
		ExtractedAttributes(
			spatial=SpatialAttributes(
				target_index=1,
				target_tag='BUTTON',
				target_label='Continue',
				bounds={'x': 16, 'y': 120, 'width': 100, 'height': 40},
				click_point={'x': 66, 'y': 140},
				hit_test_matches=True,
				occluded=False,
				occluder_tag=None,
				occluder_label=None,
			),
			semantic=SemanticAttributes(
				page_url=f'{base}/slow-xhr',
				page_title='Loading demo',
				semantic_node_id='slowxhr001',
				interactive_element_count=1,
				planned_action="click({'index': 1})",
				action_hash='click|1',
				dead_edge_detected=False,
				transition_edge_count=0,
			),
			temporal=TemporalAttributes(
				document_ready_state='complete',
				page_ready=False,
				pending_network_requests=1,
			),
		),
		p_loop=0.76,
		suppress=True,
		cause='C',
	)


async def _simulate_fail_attempts(session) -> None:
	page = await session.get_current_page()
	assert page is not None
	session_id = await page._ensure_session()
	await session.cdp_client.send.Runtime.evaluate(
		params={
			'expression': """
				for (let i = 0; i < 4; i++) {
					document.getElementById('next-btn').click();
				}
			""",
			'returnByValue': True,
		},
		session_id=session_id,
	)


async def _simulate_form_fail_attempts(session) -> None:
	page = await session.get_current_page()
	assert page is not None
	session_id = await page._ensure_session()
	await session.cdp_client.send.Runtime.evaluate(
		params={
			'expression': """
				const btn = document.getElementById('next-btn');
				for (let i = 0; i < 3; i++) {
					btn.dispatchEvent(new MouseEvent('mousedown', { bubbles: true }));
				}
			""",
			'returnByValue': True,
		},
		session_id=session_id,
	)


async def _hide_occlusion_promo(session) -> None:
	page = await session.get_current_page()
	assert page is not None
	session_id = await page._ensure_session()
	await session.cdp_client.send.Runtime.evaluate(
		params={
			'expression': "document.getElementById('promo-bar').classList.add('hidden');",
			'returnByValue': True,
		},
		session_id=session_id,
	)


async def _trigger_slow_xhr_loading(session) -> None:
	page = await session.get_current_page()
	assert page is not None
	session_id = await page._ensure_session()
	await session.cdp_client.send.Runtime.evaluate(
		params={
			'expression': "document.getElementById('continue-btn').click();",
			'returnByValue': True,
		},
		session_id=session_id,
	)
	await asyncio.sleep(0.4)


async def _fill_registration_form(session) -> None:
	page = await session.get_current_page()
	assert page is not None
	session_id = await page._ensure_session()
	await session.cdp_client.send.Runtime.evaluate(
		params={
			'expression': """
				document.getElementById('name').value = 'Mili Adlakha';
				document.getElementById('email').value = 'mili@example.com';
				document.getElementById('name').dispatchEvent(new Event('input', { bubbles: true }));
				document.getElementById('email').dispatchEvent(new Event('input', { bubbles: true }));
			""",
			'returnByValue': True,
		},
		session_id=session_id,
	)


CAPTURES: list[CaptureSpec] = [
	CaptureSpec(
		'01-occlusion-page',
		'/occlusion',
		'Promo bar occludes Confirm — gate suppresses before CDP',
	),
	CaptureSpec(
		'02-overlay-cookie-modal',
		'/overlay',
		'Cookie modal blocks checkout — Dismiss is the only viable first click',
	),
	CaptureSpec(
		'03-overlay-step2',
		'/overlay-step2',
		'Success path after Dismiss → Next',
	),
	CaptureSpec(
		'04-occlusion-resolved',
		'/occlusion',
		'After closing promo — Confirm order is reachable',
	),
	CaptureSpec(
		'05-fail-loop',
		'/fail-loop',
		'Invisible blocker — baseline agent wastes clicks; gate suppresses early',
	),
	CaptureSpec(
		'06-form-fail',
		'/form-fail',
		'Disabled Next without filling fields — wrong-approach loop (Type B)',
	),
	CaptureSpec(
		'07-form-ready',
		'/dead-end-form',
		'Form filled correctly — Next enabled, low p_loop',
	),
	CaptureSpec(
		'08-slow-xhr',
		'/slow-xhr',
		'Temporal gate — act while XHR is still pending',
	),
]


async def _run_setup(
	session,
	spec: CaptureSpec,
	base: str,
) -> None:
	if spec.name == '01-occlusion-page':
		await _hud_occlusion_suppressed(session, base)
	elif spec.name == '04-occlusion-resolved':
		await _hide_occlusion_promo(session)
	elif spec.name == '05-fail-loop':
		await _simulate_fail_attempts(session)
		await _hud_fail_loop_suppressed(session, base)
	elif spec.name == '06-form-fail':
		await _simulate_form_fail_attempts(session)
		await _hud_form_fail_suppressed(session, base)
	elif spec.name == '07-form-ready':
		await _fill_registration_form(session)
	elif spec.name == '08-slow-xhr':
		await _trigger_slow_xhr_loading(session)
		await _hud_slow_xhr_waiting(session, base)


async def main() -> None:
	from browser_use.browser import BrowserProfile, BrowserSession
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

	for spec in CAPTURES:
		await session.navigate_to(f'{base}{spec.path}')
		await asyncio.sleep(0.5)
		await _run_setup(session, spec, base)
		await asyncio.sleep(0.3)

		page = await session.get_current_page()
		assert page is not None
		session_id = await page._ensure_session()
		result = await session.cdp_client.send.Page.captureScreenshot(
			params={'format': 'png'},
			session_id=session_id,
		)
		out_path = OUT / f'{spec.name}.png'
		out_path.write_bytes(base64.b64decode(result['data']))
		print(f'Wrote {out_path} — {spec.caption}')

	await session.kill()
	server.stop()


if __name__ == '__main__':
	asyncio.run(main())
