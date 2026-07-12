"""Unit tests for risk engine scoring."""

from loop_guard.context_map import ContextMap
from loop_guard.risk_engine import fuse_scores, score_feasibility, score_transition_history
from loop_guard.views import FeasibilityEvidence, PlannedAction


def test_score_feasibility_occluded():
	evidence = FeasibilityEvidence(
		index_valid=True,
		element_visible=True,
		hit_test_matches=False,
		occluded=True,
		hit_element_tag='DIV',
		target_element_tag='BUTTON',
	)
	score, cause, reason = score_feasibility(evidence)
	assert score >= 0.9
	from loop_guard.views import ErrorCause

	assert cause == ErrorCause.BLOCKED
	assert 'overlay' in reason.lower() or 'different element' in reason.lower()


def test_score_feasibility_clear():
	evidence = FeasibilityEvidence(
		index_valid=True,
		element_visible=True,
		hit_test_matches=True,
		occluded=False,
		page_ready=True,
	)
	score, cause, _ = score_feasibility(evidence)
	assert score == 0.0
	assert cause is None


def test_dead_edge_transition_history():
	from loop_guard.context_map import TransitionEdge

	ctx = ContextMap()
	ctx.current_node_id = 'node_a'
	ctx.edges = [TransitionEdge(from_node='node_a', action_hash='click|5', to_node='node_a')]
	planned = PlannedAction(action_name='click', params={'index': 5}, raw_action=None)
	score, cause, reason = score_transition_history(planned, ctx)
	assert score >= 0.8
	assert cause.value == 'B'
	assert 'no progress' in reason


def test_fuse_scores_respects_threshold():
	assert fuse_scores(0.95, 0.0) >= 0.75
	assert fuse_scores(0.0, 0.0) < 0.75
