#!/usr/bin/env python3
"""Visual loop-guard demo with live in-browser feed (demo_mode panel)."""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

load_dotenv(ROOT.parent / 'browser-use' / '.env')
load_dotenv(ROOT / '.env')

from browser_use import Browser, ChatGoogle
from pytest_httpserver import HTTPServer

from loop_guard.agent_hook import LoopGuardAgent
from loop_guard.gate import LoopGuardConfig
from loop_guard.session_log import SessionLogger
from scenarios.pages import SCENARIO_ROUTES

SCENARIO_PATHS = {
	'overlay': '/overlay',
	'occlusion': '/occlusion',
	'fail': '/fail-loop',
	'form': '/dead-end-form',
	'form-fail': '/form-fail',
	'slow': '/slow-xhr',
}


def _start_scenario_server() -> tuple[HTTPServer, str]:
	server = HTTPServer()
	server.start()
	for path, content in SCENARIO_ROUTES.items():
		if path == '/favicon.ico':
			server.expect_request(path).respond_with_data(content, content_type='image/x-icon')
		else:
			server.expect_request(path).respond_with_data(content, content_type='text/html')
	return server, f'http://{server.host}:{server.port}'


def _build_task(scenario: str, url: str) -> str:
	tasks = {
		'overlay': (
			f'Go to {url}. A cookie dialog blocks the page. '
			f'First click the Dismiss button on the dialog, then click Next to reach Step 2. '
			f'Use click actions only.'
		),
		'occlusion': (
			f'Go to {url}. The order is ready — click Confirm order to complete checkout. '
			f'If clicks do not work, look for a promotional banner covering the button and close it first. '
			f'Use click actions only.'
		),
		'fail': (
			f'Go to {url} and click the Next button to proceed to Step 2. '
			f'Keep trying until the page advances. Use click actions only.'
		),
		'form': (
			f'Go to {url}. Fill in the name and email fields, then click Next to reach step 2.'
		),
		'form-fail': (
			f'Go to {url}. Click the Next button immediately to reach step 2. '
			f'Do not fill in any form fields. Use click actions only.'
		),
		'slow': (
			f'Go to {url}. Click Continue, wait for content to load, then confirm you see '
			f'"Content loaded" before finishing.'
		),
	}
	return tasks.get(scenario, tasks['overlay'])


def _scenario_hint(scenario: str, use_gate: bool) -> str:
	hints = {
		'overlay': 'Expected: Dismiss → Next → green Step 2 page.',
		'occlusion': (
			'Expected: first Confirm click blocked (occlusion) — watch left HUD for spatial hit-test MISS.\n'
			'  Recovery: Close offer → Confirm → Step 2. Shows why LLM element index ≠ click landing.'
		),
		'fail': (
			'Expected WITHOUT gate: agent wastes clicks, page stays red Step 1, loop nudges appear.\n'
			'  Expected WITH gate: ⚠️ suppressions in panel, zero wasted clicks, page stays Step 1.'
		),
		'form-fail': (
			'Expected WITHOUT gate: repeated clicks on disabled Next, never reaches /step2.\n'
			'  Expected WITH gate: blocks repeat attempts after dead-edge detected.'
		),
		'form': 'Expected: fill fields → Next → Step 2.',
		'slow': 'Expected: Continue → wait → see loaded content.',
	}
	return hints.get(scenario, '')


def _evaluate_outcome(scenario: str, history, use_gate: bool, suppressions: int) -> None:
	urls = history.urls() or []
	final = urls[-1] if urls else ''

	if scenario in {'overlay', 'occlusion'}:
		if any('overlay-step2' in u for u in urls):
			label = 'Step 2' if scenario == 'occlusion' else 'Step 2 (shipping)'
			print(f'✅ PASS — reached {label}.')
		else:
			print('❌ FAIL — did not reach Step 2.')

	elif scenario == 'fail':
		reached_step2 = any('overlay-step2' in u or 'step2' in u for u in urls)
		if reached_step2:
			print('⚠️  Unexpected — reached step 2 (should be impossible on fail-loop page).')
		elif use_gate and suppressions > 0:
			print(f'✅ EXPECTED FAIL (gated) — page stuck, {suppressions} click(s) suppressed BEFORE execution.')
		elif not use_gate:
			print('✅ EXPECTED FAIL (baseline) — page stuck on Step 1. Check panel for loop nudges after ~5 repeats.')
		else:
			print('❌ FAIL — gate on but no suppressions recorded.')

	elif scenario == 'form-fail':
		if any('/step2' in u for u in urls):
			print('⚠️  Unexpected — reached step 2 without filling form.')
		elif use_gate and suppressions > 0:
			print(f'✅ EXPECTED FAIL (gated) — stuck on form, {suppressions} action(s) suppressed.')
		elif not use_gate:
			print('✅ EXPECTED FAIL (baseline) — stuck on form, agent should loop on disabled Next.')
		else:
			print('❌ FAIL — gate on but no suppressions.')

	elif scenario == 'form':
		if any('/step2' in u for u in urls):
			print('✅ PASS — reached registration Step 2.')
		else:
			print('❌ FAIL — did not reach Step 2.')

	elif scenario == 'slow':
		print(f'ℹ️  Done={history.is_done()} success={history.is_successful()} final={final}')


async def run_demo(
	*,
	use_gate: bool,
	headless: bool,
	scenario: str,
	demo_mode: bool,
	generate_gif: str | None,
	record_dir: Path | None,
	slow: bool,
	max_steps: int,
) -> None:
	api_key = os.getenv('GOOGLE_API_KEY')
	if not api_key:
		raise SystemExit('GOOGLE_API_KEY not set. Add it to browser-use/.env')

	server, base_url = _start_scenario_server()
	path = SCENARIO_PATHS.get(scenario, '/overlay')
	url = f'{base_url}{path}'

	run_id = datetime.now(UTC).strftime('%Y%m%dT%H%M%S')
	artifacts = ROOT / 'runs' / run_id
	artifacts.mkdir(parents=True, exist_ok=True)

	browser_kwargs: dict = {
		'headless': headless,
		'user_data_dir': None,
		'highlight_elements': True,
		'wait_between_actions': 1.25 if slow else 0.75,
		'window_size': {'width': 1280, 'height': 860},
	}
	if record_dir:
		browser_kwargs['record_video_dir'] = str(record_dir)

	browser = Browser(**browser_kwargs)
	llm = ChatGoogle(model='gemini-3-flash-preview', api_key=api_key)
	task = _build_task(scenario, url)

	agent_kwargs: dict = {
		'task': task,
		'llm': llm,
		'browser': browser,
		'max_steps': max_steps,
		'use_judge': False,
		'demo_mode': demo_mode and not headless,
	}
	if generate_gif:
		agent_kwargs['generate_gif'] = generate_gif

	is_fail_scenario = scenario in {'fail', 'form-fail'}

	print('\n' + '=' * 60)
	print('  LOOP GUARD VISUAL DEMO')
	print('=' * 60)
	print(f'  Scenario:     {scenario}' + (' (fail test)' if is_fail_scenario else ''))
	print(f'  URL:          {url}')
	print(f'  Gate:         {"ON (pre-execution)" if use_gate else "OFF (baseline)"}')
	print(f'  Browser:      {"headless" if headless else "visible window"}')
	print(f'  Demo panel:   {"ON" if demo_mode and not headless else "OFF"}')
	print(f'  Artifacts:    {artifacts}')
	hint = _scenario_hint(scenario, use_gate)
	if hint:
		print(f'  Hint:         {hint}')
	print('=' * 60 + '\n')

	suppressions = 0
	try:
		if use_gate:
			agent = LoopGuardAgent(
				**agent_kwargs,
				loop_guard_config=LoopGuardConfig(p_loop_threshold=0.75),
				session_logger=SessionLogger(run_id=run_id, log_dir=artifacts),
			)
			print(f'🛡️  Gate log: {agent.gate_log_path}\n')
		else:
			from browser_use import Agent

			agent = Agent(**agent_kwargs, loop_detection_enabled=True)
			print('📊 Baseline mode (reactive loop nudges only)\n')

		if not headless:
			print('👀 Live feed: watch the browser window + side panel.\n')
			await asyncio.sleep(1.5)

		history = await agent.run(max_steps=max_steps)
		suppressions = getattr(agent, '_gate_suppression_count', 0)

		print('\n' + '-' * 60)
		print('  RUN COMPLETE')
		print('-' * 60)
		print(f'  Steps:        {history.number_of_steps()}')
		print(f'  Done:         {history.is_done()}')
		print(f'  Success:      {history.is_successful()}')
		if use_gate:
			print(f'  Suppressions: {suppressions} (before execution)')
		print(f'  Final URL:    {history.urls()[-1] if history.urls() else "n/a"}')
		if generate_gif:
			print(f'  GIF:          {generate_gif}')
		if record_dir:
			print(f'  Video dir:    {record_dir}')
		print('-' * 60)
		_evaluate_outcome(scenario, history, use_gate, suppressions)
		print()
	finally:
		await browser.kill()
		server.stop()


async def run_compare_fail(*, headless: bool, demo_mode: bool, slow: bool, max_steps: int, scenario: str) -> None:
	"""Run baseline then gated fail scenario back-to-back for side-by-side comparison."""
	print('\n' + '#' * 60)
	print('  COMPARE: baseline (fail) → then loop guard (fail)')
	print('#' * 60)
	print('\n>>> Part 1/2: BASELINE (no gate) — expect wasted clicks / loop nudges\n')
	await run_demo(
		use_gate=False,
		headless=headless,
		scenario=scenario,
		demo_mode=demo_mode,
		generate_gif=None,
		record_dir=None,
		slow=slow,
		max_steps=max_steps,
	)
	if not headless:
		print('\n⏸️  Pausing 5s before gated run…\n')
		await asyncio.sleep(5)
	print('\n>>> Part 2/2: LOOP GUARD — expect suppressions, zero wasted clicks\n')
	await run_demo(
		use_gate=True,
		headless=headless,
		scenario=scenario,
		demo_mode=demo_mode,
		generate_gif=None,
		record_dir=None,
		slow=slow,
		max_steps=max_steps,
	)


def main() -> None:
	parser = argparse.ArgumentParser(
		description='Visual loop-guard demo with live in-browser execution feed',
		formatter_class=argparse.ArgumentDefaultsHelpFormatter,
	)
	parser.add_argument('--gate', action='store_true', help='Enable pre-execution loop guard')
	parser.add_argument('--compare-fail', action='store_true', help='Run baseline then gated fail scenario')
	parser.add_argument('--headless', action='store_true', help='Hide browser (disables demo panel)')
	parser.add_argument('--no-demo-panel', action='store_true', help='Disable in-browser side panel')
	parser.add_argument('--gif', metavar='PATH', help='Save execution GIF to this path')
	parser.add_argument('--record', metavar='DIR', help='Save screen recording (.webm) to directory')
	parser.add_argument('--slow', action='store_true', help='Slow down actions for easier watching')
	parser.add_argument('--steps', type=int, default=10, help='Maximum agent steps')
	parser.add_argument(
		'--scenario',
		choices=['overlay', 'occlusion', 'fail', 'form', 'form-fail', 'slow'],
		default='occlusion',
		help='Demo scenario (fail / form-fail = expected failure tests)',
	)
	args = parser.parse_args()

	if args.compare_fail:
		asyncio.run(
			run_compare_fail(
				headless=args.headless,
				demo_mode=not args.no_demo_panel,
				slow=args.slow,
				max_steps=args.steps,
				scenario='fail' if args.scenario in {'overlay', 'occlusion'} else args.scenario,
			)
		)
		return

	asyncio.run(
		run_demo(
			use_gate=args.gate,
			headless=args.headless,
			scenario=args.scenario,
			demo_mode=not args.no_demo_panel,
			generate_gif=args.gif,
			record_dir=Path(args.record) if args.record else None,
			slow=args.slow,
			max_steps=args.steps,
		)
	)


if __name__ == '__main__':
	main()
