"""Convergence resolver: typed corrective instructions on suppression."""

from loop_guard.views import ErrorCause, GateVerdict


def build_corrective_instruction(verdict: GateVerdict) -> str:
	"""Generate agent-facing recovery instruction for a suppressed action."""
	cause = verdict.cause
	action = verdict.planned_action
	evidence = verdict.evidence

	if cause == ErrorCause.BLOCKED:
		occluder = evidence.hit_element_tag or 'another element'
		return (
			f'[Loop Guard] Pre-execution prediction blocked {action.action_name} on index '
			f'{action.params.get("index")}: an overlay or occluding element ({occluder}) would intercept '
			f'the interaction. The LLM chose the correct element index, but spatial hit-test shows the '
		 f'click would land elsewhere. Close or dismiss the covering element first, then retry.'
		)

	if cause == ErrorCause.WRONG_APPROACH:
		return (
			f'[Loop Guard] Pre-execution prediction blocked {action.action_name}: this action already '
			f'failed to advance task progress from the current page state. Try an alternate approach '
			f'(different button, keyboard navigation, or fill required fields first).'
		)

	if cause == ErrorCause.TEMPORARY:
		return (
			f'[Loop Guard] Pre-execution prediction blocked {action.action_name}: the page is still '
			f'loading ({evidence.pending_network_count} pending requests). Use wait, then re-evaluate.'
		)

	if cause == ErrorCause.CORRUPTED_STATE:
		return (
			f'[Loop Guard] Pre-execution prediction blocked {action.action_name}: element index '
			f'{action.params.get("index")} is stale or missing. Refresh browser state or navigate before retrying.'
		)

	return f'[Loop Guard] Action suppressed (p_loop={verdict.p_loop:.2f}): {verdict.reason}'
