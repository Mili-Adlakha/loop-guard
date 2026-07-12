"""Extract spatial, temporal, and semantic features before action execution."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from loop_guard.views import FeasibilityEvidence, PlannedAction

if TYPE_CHECKING:
	from browser_use.browser.session import BrowserSession
	from browser_use.browser.views import BrowserStateSummary
	from loop_guard.context_map import ContextMap


def parse_planned_action(action: Any) -> PlannedAction:
	"""Convert a browser-use ActionModel into a PlannedAction."""
	action_data = action.model_dump(exclude_unset=True)
	if not action_data:
		return PlannedAction(action_name='unknown', params={}, raw_action=action)
	action_name = next(iter(action_data.keys()))
	params = action_data[action_name] or {}
	if not isinstance(params, dict):
		params = {'value': params}
	return PlannedAction(action_name=action_name, params=params, raw_action=action)


def _element_center(rect) -> tuple[int, int]:
	return int(rect.x + rect.width / 2), int(rect.y + rect.height / 2)


async def _check_occlusion(
	browser_session: BrowserSession,
	backend_node_id: int,
	x: float,
	y: float,
) -> tuple[bool, str | None]:
	"""Return (is_occluded, element_at_point_tag)."""
	cdp_session = await browser_session.get_or_create_cdp_session()
	session_id = cdp_session.session_id

	try:
		resolve_result = await cdp_session.cdp_client.send.DOM.resolveNode(
			params={'backendNodeId': backend_node_id},
			session_id=session_id,
		)
		if 'object' not in resolve_result:
			return True, None

		object_id = resolve_result['object']['objectId']
		result = await cdp_session.cdp_client.send.Runtime.callFunctionOn(
			params={
				'objectId': object_id,
				'functionDeclaration': """
				function(x, y) {
					const target = this;
					const atPoint = document.elementFromPoint(x, y);
					if (!atPoint) return { occluded: true, tag: null };
					const clickable = target === atPoint || target.contains(atPoint) || atPoint.contains(target);
					return { occluded: !clickable, tag: atPoint.tagName };
				}
				""",
				'arguments': [{'value': x}, {'value': y}],
				'returnByValue': True,
			},
			session_id=session_id,
		)
		value = result.get('result', {}).get('value') or {}
		return bool(value.get('occluded', True)), value.get('tag')
	except Exception as exc:
		return True, f'error:{exc}'


async def _occluder_label(browser_session: BrowserSession, x: float, y: float) -> str | None:
	"""Human-readable label for element at click point."""
	page = await browser_session.get_current_page()
	if page is None:
		return None
	session_id = await page._ensure_session()
	try:
		result = await browser_session.cdp_client.send.Runtime.evaluate(
			params={
				'expression': f"""
				(() => {{
					const el = document.elementFromPoint({x}, {y});
					if (!el) return '';
					const id = el.id ? '#' + el.id : '';
					const cls = el.className && typeof el.className === 'string'
						? '.' + el.className.trim().split(/\\s+/).slice(0,2).join('.') : '';
					const text = (el.innerText || el.textContent || '').trim().slice(0, 40);
					return (el.tagName + id + cls + (text ? ' "' + text + '"' : '')).trim();
				}})()
				""",
				'returnByValue': True,
			},
			session_id=session_id,
		)
		label = result.get('result', {}).get('value') or ''
		return label or None
	except Exception:
		return None


def _target_label(node) -> str:
	attrs = node.attributes or {}
	for key in ('aria-label', 'id', 'name', 'title', 'placeholder'):
		if attrs.get(key):
			return str(attrs[key])[:60]
	if hasattr(node, 'get_all_children_text'):
		text = node.get_all_children_text(max_depth=1).strip()
		if text:
			return text[:60]
	return ''


async def extract_all_attributes(
	planned: PlannedAction,
	browser_state: BrowserStateSummary,
	browser_session: BrowserSession,
	context_map: ContextMap,
	*,
	evidence: FeasibilityEvidence | None = None,
) -> 'ExtractedAttributes':
	from loop_guard.attribute_views import ExtractedAttributes, SemanticAttributes, SpatialAttributes, TemporalAttributes

	if evidence is None:
		evidence = await extract_feasibility_evidence(planned, browser_state, browser_session)

	spatial = SpatialAttributes(
		target_index=planned.params.get('index') if isinstance(planned.params.get('index'), int) else None,
		target_tag=evidence.target_element_tag,
		hit_test_matches=evidence.hit_test_matches,
		occluded=evidence.occluded,
		occluder_tag=evidence.hit_element_tag if evidence.occluded else None,
		in_viewport=evidence.element_visible,
	)

	index = planned.params.get('index')
	selector_map = browser_state.dom_state.selector_map or {}
	node = selector_map.get(index) if index is not None else None
	cx, cy = 0, 0

	if node is not None:
		spatial.target_label = _target_label(node)
		cdp_session = await browser_session.get_or_create_cdp_session()
		rect = await browser_session.get_element_coordinates(node.backend_node_id, cdp_session)
		if rect is not None:
			spatial.bounds = {'x': rect.x, 'y': rect.y, 'width': rect.width, 'height': rect.height}
			cx, cy = _element_center(rect)
			spatial.click_point = {'x': cx, 'y': cy}

	if evidence.occluded and cx and cy:
		spatial.occluder_label = await _occluder_label(browser_session, cx, cy)

	node_id = context_map.current_node_id
	ready_state = 'complete'
	page = await browser_session.get_current_page()
	if page is not None:
		session_id = await page._ensure_session()
		try:
			ready_result = await browser_session.cdp_client.send.Runtime.evaluate(
				params={'expression': 'document.readyState', 'returnByValue': True},
				session_id=session_id,
			)
			ready_state = ready_result.get('result', {}).get('value', 'complete')
		except Exception:
			pass

	return ExtractedAttributes(
		spatial=spatial,
		semantic=SemanticAttributes(
			page_url=browser_state.url or '',
			page_title=browser_state.title or '',
			semantic_node_id=node_id,
			interactive_element_count=len(selector_map),
			planned_action=f'{planned.action_name}({planned.params})',
			action_hash=planned.action_hash,
			dead_edge_detected=context_map.has_dead_edge(planned.action_hash),
			transition_edge_count=len(context_map.edges),
		),
		temporal=TemporalAttributes(
			document_ready_state=str(ready_state),
			page_ready=evidence.page_ready,
			pending_network_requests=evidence.pending_network_count,
			evaluation_timing='pre_execution',
		),
	)


async def extract_feasibility_evidence(
	planned: PlannedAction,
	browser_state: BrowserStateSummary,
	browser_session: BrowserSession,
) -> FeasibilityEvidence:
	"""Run live feasibility queries (CDP stand-in for browser-core hit-test)."""
	evidence = FeasibilityEvidence()
	details: list[str] = []

	if planned.action_name not in {'click', 'input'}:
		return evidence

	index = planned.params.get('index')
	if index is None:
		evidence.index_valid = False
		details.append('No element index on planned action')
		evidence.details = details
		return evidence

	selector_map = browser_state.dom_state.selector_map or {}
	node = selector_map.get(index)
	if node is None:
		node = await browser_session.get_element_by_index(index)
	if node is None:
		evidence.index_valid = False
		details.append(f'Element index {index} not in selector map')
		evidence.details = details
		return evidence

	evidence.target_element_tag = node.node_name
	if node.is_visible is False:
		evidence.element_visible = False
		details.append(f'Element {index} marked not visible')

	cdp_session = await browser_session.get_or_create_cdp_session()
	rect = await browser_session.get_element_coordinates(node.backend_node_id, cdp_session)
	if rect is None or rect.width <= 0 or rect.height <= 0:
		evidence.element_visible = False
		details.append(f'Element {index} has no viewport bounds')
		evidence.details = details
		return evidence

	cx, cy = _element_center(rect)
	hit_node = await browser_session.get_dom_element_at_coordinates(cx, cy)
	if hit_node is None:
		evidence.hit_test_matches = False
		details.append(f'Hit-test at ({cx}, {cy}) found no element')
	else:
		evidence.hit_element_tag = hit_node.node_name
		evidence.hit_test_matches = hit_node.backend_node_id == node.backend_node_id
		if not evidence.hit_test_matches:
			details.append(
				f'Hit-test landed on {hit_node.node_name} (backend={hit_node.backend_node_id}), '
				f'expected {node.node_name} (backend={node.backend_node_id})'
			)

	occluded, at_point_tag = await _check_occlusion(browser_session, node.backend_node_id, cx, cy)
	evidence.occluded = occluded
	if occluded and at_point_tag:
		details.append(f'elementFromPoint reports occluder tag={at_point_tag}')

	evidence.pending_network_count = len(browser_state.pending_network_requests or [])
	if evidence.pending_network_count > 0:
		evidence.page_ready = False
		details.append(f'{evidence.pending_network_count} pending network request(s)')

	page = await browser_session.get_current_page()
	if page is not None:
		session_id = await page._ensure_session()
		try:
			ready_result = await browser_session.cdp_client.send.Runtime.evaluate(
				params={'expression': 'document.readyState', 'returnByValue': True},
				session_id=session_id,
			)
			ready_state = ready_result.get('result', {}).get('value', 'complete')
			if ready_state != 'complete':
				evidence.page_ready = False
				details.append(f'document.readyState={ready_state}')
		except Exception:
			pass

	evidence.details = details
	return evidence


def semantic_node_fingerprint(browser_state: BrowserStateSummary) -> str:
	"""Rule-based semantic fingerprint for context-map node deduplication."""
	selector_map = browser_state.dom_state.selector_map or {}
	parts: list[str] = [browser_state.url or '']
	for index in sorted(selector_map.keys()):
		node = selector_map[index]
		label = node.attributes.get('id') or node.attributes.get('name') or node.attributes.get('aria-label') or ''
		parts.append(f'{index}:{node.node_name}:{label[:40]}')
	return '|'.join(parts)
