"""LoopGuardAgent: browser-use Agent with pre-execution prediction gate."""

from __future__ import annotations

from typing import Any

from browser_use.agent.service import Agent
from browser_use.agent.views import ActionResult
from browser_use.browser.views import BrowserStateSummary

from loop_guard.gate import LoopGuard, LoopGuardConfig
from loop_guard.session_log import SessionLogger


class LoopGuardAgent(Agent):
	"""Agent subclass that gates planned actions before execution.

	Patent differentiator: prediction before execution — high-risk actions are
	suppressed before they touch the page, and a typed corrective instruction
	is fed back into the next LLM step.
	"""

	def __init__(
		self,
		*args: Any,
		loop_guard: LoopGuard | None = None,
		loop_guard_config: LoopGuardConfig | None = None,
		session_logger: SessionLogger | None = None,
		**kwargs: Any,
	):
		# Disable reactive loop nudges — we replace with pre-execution gate
		kwargs.setdefault('loop_detection_enabled', False)
		super().__init__(*args, **kwargs)
		self.loop_guard = loop_guard or LoopGuard(
			config=loop_guard_config,
			logger=session_logger or SessionLogger(),
		)
		self._gate_browser_state: BrowserStateSummary | None = None
		self._gate_suppression_count = 0

	@property
	def gate_log_path(self):
		return self.loop_guard.logger.log_path

	async def _prepare_context(self, step_info=None) -> BrowserStateSummary:
		browser_state = await super()._prepare_context(step_info)
		self._gate_browser_state = browser_state
		self.loop_guard.context_map.observe_state(browser_state)
		return browser_state

	async def _execute_actions(self) -> None:
		if self.state.last_model_output is None:
			raise ValueError('No model output to execute actions from')

		browser_state = self._gate_browser_state
		if browser_state is None:
			browser_state = await self.browser_session.get_browser_state_summary(include_screenshot=False)

		batch = await self.loop_guard.evaluate_batch(
			actions=self.state.last_model_output.action,
			browser_state=browser_state,
			browser_session=self.browser_session,
			step=self.state.n_steps,
		)

		if not batch.cleared and batch.blocking_verdict is not None:
			verdict = batch.blocking_verdict
			self._gate_suppression_count += 1
			panel_msg = (
				f'🛡️ LOOP GUARD — suppressed {verdict.planned_action.action_name} BEFORE execution\n'
				f'p_loop={verdict.p_loop:.2f} | cause={verdict.cause}\n'
				f'{verdict.reason}'
			)
			self.logger.warning(
				f'🛡️ Loop Guard suppressed {verdict.planned_action.action_name} '
				f'(p_loop={verdict.p_loop:.2f}, cause={verdict.cause}) before execution'
			)
			await self._demo_mode_log(panel_msg, 'warning', {'tag': 'loop-guard', 'step': self.state.n_steps})
			if verdict.attributes is not None:
				await self._demo_mode_log(
					verdict.attributes.format_panel_text(),
					'info',
					{'tag': 'loop-guard-attributes', 'step': self.state.n_steps},
				)
			self.state.last_result = [
				ActionResult(
					long_term_memory=verdict.corrective_instruction,
					extracted_content=(
					 f'Pre-execution gate blocked action: {verdict.reason} '
					 f'(p_loop={verdict.p_loop:.2f}). No browser interaction occurred.'
					),
					include_extracted_content_only_once=True,
				)
			]
			return

		result = await self.multi_act(self.state.last_model_output.action)
		self.state.last_result = result

		# Record transitions for history-based prediction on subsequent steps
		if self._gate_browser_state is not None:
			post_state = await self.browser_session.get_browser_state_summary(include_screenshot=False)
			for action in self.state.last_model_output.action:
				self.loop_guard.record_executed_transition(action, post_state)
