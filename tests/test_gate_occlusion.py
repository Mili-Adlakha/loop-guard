"""Integration tests: pre-execution gate blocks occluded clicks."""

import json

import pytest
from browser_use.agent.views import AgentOutput
from browser_use.browser import BrowserProfile, BrowserSession
from browser_use.llm.views import ChatInvokeCompletion
from browser_use.tools.service import Tools
from unittest.mock import AsyncMock

from loop_guard.agent_hook import LoopGuardAgent
from loop_guard.gate import LoopGuard, LoopGuardConfig
from loop_guard.extractor import parse_planned_action


def _make_mock_llm_with_click(index: int):
	tools = Tools()
	ActionModel = tools.registry.create_action_model()
	AgentOutputWithActions = AgentOutput.type_with_custom_actions(ActionModel)

	click_json = json.dumps(
		{
			'thinking': 'Click Next',
			'evaluation_previous_goal': 'Starting',
			'memory': 'On checkout step 1',
			'next_goal': 'Click Next button',
			'action': [{'click': {'index': index}}],
		}
	)
	done_json = json.dumps(
		{
			'thinking': 'Done',
			'evaluation_previous_goal': 'Done',
			'memory': 'Done',
			'next_goal': 'Complete',
			'action': [{'done': {'text': 'Finished', 'success': True}}],
		}
	)
	sequence = [click_json, done_json]
	call_index = {'i': 0}

	llm = AsyncMock()
	llm.model = 'mock-llm'
	llm._verified_api_keys = True
	llm.provider = 'mock'
	llm.name = 'mock'
	llm.model_name = 'mock'

	async def mock_ainvoke(*args, **kwargs):
		output_format = kwargs.get('output_format') or (args[1] if len(args) >= 2 else None)
		action_json = sequence[min(call_index['i'], len(sequence) - 1)]
		call_index['i'] += 1
		if output_format is None:
			return ChatInvokeCompletion(completion=action_json, usage=None)
		parsed = AgentOutputWithActions.model_validate_json(action_json)
		return ChatInvokeCompletion(completion=parsed, usage=None)

	llm.ainvoke = mock_ainvoke
	return llm


def _find_next_button_index(selector_map: dict) -> int:
	for index, node in selector_map.items():
		text = (node.get_all_children_text() if hasattr(node, 'get_all_children_text') else '') or ''
		attrs = node.attributes or {}
		combined = f'{node.node_name} {text} {attrs.get("id", "")}'.lower()
		if 'next' in combined and node.node_name.upper() == 'BUTTON':
			return index
	# fallback: first button
	for index, node in selector_map.items():
		if node.node_name.upper() == 'BUTTON':
			return index
	raise ValueError('No button found in selector map')


@pytest.fixture
async def headless_browser():
	session = BrowserSession(
		browser_profile=BrowserProfile(
			headless=True,
			user_data_dir=None,
			keep_alive=True,
		),
	)
	await session.start()
	yield session
	await session.kill()
	await session.event_bus.stop(clear=True, timeout=5)


@pytest.mark.asyncio
async def test_gate_blocks_overlay_click(scenario_base_url, headless_browser):
	"""Pre-execution gate should suppress click on occluded Next button (attempt 1)."""
	from browser_use.tools.service import Tools

	await headless_browser.navigate_to(f'{scenario_base_url}/overlay-gated')
	tools = Tools()

	browser_state = await headless_browser.get_browser_state_summary(include_screenshot=False)
	selector_map = browser_state.dom_state.selector_map
	assert selector_map, 'Expected interactive elements on overlay page'
	next_index = _find_next_button_index(selector_map)

	ActionModel = tools.registry.create_action_model()
	click_action = ActionModel(**{'click': {'index': next_index}})

	guard = LoopGuard(config=LoopGuardConfig(p_loop_threshold=0.75))
	verdict = await guard.evaluate_action(click_action, browser_state, headless_browser)

	assert verdict.suppress is True
	assert verdict.p_loop >= 0.75
	assert verdict.cause is not None
	assert verdict.cause.value == 'A'
	assert 'overlay' in verdict.corrective_instruction.lower() or 'occlud' in verdict.corrective_instruction.lower()


@pytest.mark.asyncio
async def test_loop_guard_agent_suppresses_before_execution(scenario_base_url, headless_browser):
	"""LoopGuardAgent must not execute click when gate fires."""
	await headless_browser.navigate_to(f'{scenario_base_url}/overlay-gated')

	browser_state = await headless_browser.get_browser_state_summary(include_screenshot=False)
	next_index = _find_next_button_index(browser_state.dom_state.selector_map)

	llm = _make_mock_llm_with_click(next_index)
	agent = LoopGuardAgent(
		task='Click the Next button to proceed to step 2',
		llm=llm,
		browser_session=headless_browser,
		max_steps=1,
		use_judge=False,
	)

	await agent.run(max_steps=1)

	assert agent._gate_suppression_count >= 1
	assert agent.state.last_result is not None
	result_text = ' '.join(
		r.long_term_memory or r.extracted_content or '' for r in (agent.state.last_result or [])
	)
	assert 'Loop Guard' in result_text or 'Pre-execution gate' in result_text
	# Page should still be step 1 — click never executed
	assert '/overlay' in (await headless_browser.get_current_page_url())
