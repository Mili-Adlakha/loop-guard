"""Pre-execution gate: evaluate planned actions before they touch the page."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from loop_guard.context_map import ContextMap
from loop_guard.extractor import extract_all_attributes, extract_feasibility_evidence, parse_planned_action
from loop_guard.resolver import build_corrective_instruction
from loop_guard.risk_engine import fuse_scores, score_feasibility, score_transition_history
from loop_guard.session_log import SessionLogger
from loop_guard.views import ErrorCause, FeasibilityEvidence, GateBatchResult, GateVerdict

if TYPE_CHECKING:
	from browser_use.browser.session import BrowserSession
	from browser_use.browser.views import BrowserStateSummary


@dataclass
class LoopGuardConfig:
	"""Tunable thresholds (illustrative until empirically grounded)."""

	p_loop_threshold: float = 0.75
	gate_click_input_only: bool = True
	structural_weight: float = 0.6
	show_attribute_hud: bool = True


class LoopGuard:
	"""Risk Intelligence Engine + pre-execution gate (patent blocks 5 + 9)."""

	def __init__(
		self,
		config: LoopGuardConfig | None = None,
		context_map: ContextMap | None = None,
		logger: SessionLogger | None = None,
	):
		self.config = config or LoopGuardConfig()
		self.context_map = context_map or ContextMap()
		self.logger = logger or SessionLogger()

	async def evaluate_action(
		self,
		action: Any,
		browser_state: BrowserStateSummary,
		browser_session: BrowserSession,
	) -> GateVerdict:
		planned = parse_planned_action(action)
		self.context_map.observe_state(browser_state)

		if self.config.gate_click_input_only and planned.action_name not in {'click', 'input'}:
			return GateVerdict(
				suppress=False,
				p_loop=0.0,
				planned_action=planned,
				reason='Action type not gated in Phase 1',
			)

		evidence = await extract_feasibility_evidence(planned, browser_state, browser_session)
		attributes = await extract_all_attributes(
			planned, browser_state, browser_session, self.context_map, evidence=evidence
		)
		s_feasibility, cause_f, reason_f = score_feasibility(evidence)
		s_history, cause_h, reason_h = score_transition_history(planned, self.context_map)

		p_loop = fuse_scores(s_feasibility, s_history, structural_weight=self.config.structural_weight)
		cause = cause_f or cause_h
		reason = reason_f or reason_h or 'Low loop risk'

		if s_feasibility >= s_history:
			pass  # cause/reason already from feasibility
		elif cause_h:
			cause = cause_h
			reason = reason_h

		suppress = p_loop >= self.config.p_loop_threshold
		verdict = GateVerdict(
			suppress=suppress,
			p_loop=p_loop,
			cause=cause,
			reason=reason,
			planned_action=planned,
			evidence=evidence,
			attributes=attributes,
			scores={'feasibility': s_feasibility, 'history': s_history},
		)
		if suppress:
			verdict.corrective_instruction = build_corrective_instruction(verdict)

		if self.config.show_attribute_hud:
			from loop_guard.attribute_panel import update_attribute_hud

			await update_attribute_hud(
				browser_session,
				attributes,
				p_loop=p_loop,
				suppress=suppress,
				cause=cause.value if cause else None,
			)

		return verdict

	async def evaluate_batch(
		self,
		actions: list[Any],
		browser_state: BrowserStateSummary,
		browser_session: BrowserSession,
		step: int = 0,
	) -> GateBatchResult:
		verdicts: list[GateVerdict] = []
		for action in actions:
			verdict = await self.evaluate_action(action, browser_state, browser_session)
			verdicts.append(verdict)
			if verdict.suppress:
				if self.logger:
					self.logger.log_gate_decision(step, verdict.model_dump(), cleared=False)
				return GateBatchResult(cleared=False, verdicts=verdicts, blocking_verdict=verdict)

		if self.logger:
			self.logger.log_gate_decision(step, {'actions': len(actions), 'p_loop_max': 0.0}, cleared=True)
		return GateBatchResult(cleared=True, verdicts=verdicts)

	def record_executed_transition(self, action: Any, post_state: BrowserStateSummary) -> None:
		"""Update context map after a cleared action executes."""
		planned = parse_planned_action(action)
		self.context_map.record_transition(planned.action_hash, post_state)
		if self.logger:
			self.logger.log_context_map(-1, self.context_map.to_dict())
