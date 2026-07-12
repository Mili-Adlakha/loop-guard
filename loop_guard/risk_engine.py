"""Risk intelligence: fuse feasibility and transition-history into p_loop."""

from __future__ import annotations

from loop_guard.context_map import ContextMap
from loop_guard.views import ErrorCause, FeasibilityEvidence, PlannedAction


def score_feasibility(evidence: FeasibilityEvidence) -> tuple[float, ErrorCause | None, str]:
	"""Structural score from browser-core stand-in signals."""
	if not evidence.index_valid:
		return 1.0, ErrorCause.CORRUPTED_STATE, 'Target element index is invalid or stale'

	if not evidence.element_visible:
		return 0.85, ErrorCause.BLOCKED, 'Target element is not visible or has zero bounds'

	if evidence.occluded or not evidence.hit_test_matches:
		reason = 'Click would land on a different element (likely overlay or occlusion)'
		return 0.95, ErrorCause.BLOCKED, reason

	if not evidence.page_ready or evidence.pending_network_count > 2:
		return 0.7, ErrorCause.TEMPORARY, 'Page still loading; action may run against stale state'

	return 0.0, None, ''


def score_transition_history(planned: PlannedAction, context_map: ContextMap) -> tuple[float, ErrorCause | None, str]:
	"""Score from action-labeled edges on the context map."""
	if context_map.has_dead_edge(planned.action_hash):
		return 0.9, ErrorCause.WRONG_APPROACH, (
			f'Action {planned.action_hash} from this semantic node previously produced no progress'
		)
	return 0.0, None, ''


def fuse_scores(
	s_feasibility: float,
	s_history: float,
	*,
	structural_weight: float = 0.6,
) -> float:
	"""Fuse structural and history scores (evaluator model deferred to Phase 3)."""
	s_structural = max(s_feasibility, s_history)
	# Phase 1: no separate evaluator model; structural dominates
	return min(1.0, structural_weight * s_structural + (1 - structural_weight) * max(s_feasibility, s_history))
