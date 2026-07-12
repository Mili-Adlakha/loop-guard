"""Extracted page attributes for the loop-guard attribute HUD (patent block 3)."""

from pydantic import BaseModel, ConfigDict, Field


class SpatialAttributes(BaseModel):
	model_config = ConfigDict(extra='forbid')

	target_index: int | None = None
	target_tag: str | None = None
	target_label: str | None = None
	bounds: dict[str, float] | None = None
	click_point: dict[str, int] | None = None
	hit_test_matches: bool = True
	occluded: bool = False
	occluder_tag: str | None = None
	occluder_label: str | None = None
	in_viewport: bool = True


class SemanticAttributes(BaseModel):
	model_config = ConfigDict(extra='forbid')

	page_url: str = ''
	page_title: str = ''
	semantic_node_id: str | None = None
	interactive_element_count: int = 0
	planned_action: str = ''
	action_hash: str = ''
	dead_edge_detected: bool = False
	transition_edge_count: int = 0


class TemporalAttributes(BaseModel):
	model_config = ConfigDict(extra='forbid')

	document_ready_state: str = 'complete'
	page_ready: bool = True
	pending_network_requests: int = 0
	evaluation_timing: str = 'pre_execution'


class ExtractedAttributes(BaseModel):
	"""Three-channel feature extraction aligned with patent Extractor Engine."""

	model_config = ConfigDict(extra='forbid')

	spatial: SpatialAttributes = Field(default_factory=SpatialAttributes)
	semantic: SemanticAttributes = Field(default_factory=SemanticAttributes)
	temporal: TemporalAttributes = Field(default_factory=TemporalAttributes)

	def format_panel_text(self) -> str:
		s = self.spatial
		m = self.semantic
		t = self.temporal
		b = s.bounds or {}
		cp = s.click_point or {}
		lines = [
			'── SPATIAL ──',
			f'target: [{s.target_index}] {s.target_tag} "{s.target_label or ""}"',
			f'bounds: x={b.get("x", 0):.0f} y={b.get("y", 0):.0f} w={b.get("width", 0):.0f} h={b.get("height", 0):.0f}',
			f'click point: ({cp.get("x", 0)}, {cp.get("y", 0)})',
			f'hit-test match: {s.hit_test_matches} | occluded: {s.occluded}',
			f'occluder: {s.occluder_tag or "none"} "{s.occluder_label or ""}"',
			'── SEMANTIC ──',
			f'node: {m.semantic_node_id or "n/a"} | interactives: {m.interactive_element_count}',
			f'action: {m.planned_action} | hash: {m.action_hash}',
			f'dead edge: {m.dead_edge_detected} | edges: {m.transition_edge_count}',
			'── TEMPORAL ──',
			f'readyState: {t.document_ready_state} | pending net: {t.pending_network_requests}',
			f'timing: {t.evaluation_timing}',
		]
		return '\n'.join(lines)

	def format_html(self) -> str:
		"""HTML snippet for in-page HUD."""
		s = self.spatial
		m = self.semantic
		t = self.temporal
		b = s.bounds or {}
		cp = s.click_point or {}
		occ_cls = 'bad' if s.occluded or not s.hit_test_matches else 'ok'

		def row(label: str, value: str, cls: str = '') -> str:
			c = f' class="{cls}"' if cls else ''
			return f'<tr{c}><td>{label}</td><td>{value}</td></tr>'

		return f"""
<div class="lg-section">Spatial</div>
<table>{row('Target', f'[{s.target_index}] &lt;{s.target_tag}&gt; {s.target_label or ""}')}
{row('Bounds', f'x={b.get("x",0):.0f} y={b.get("y",0):.0f} {b.get("width",0):.0f}×{b.get("height",0):.0f}')}
{row('Click point', f'({cp.get("x",0)}, {cp.get("y",0)})')}
{row('Hit-test', 'MATCH' if s.hit_test_matches else 'MISS', occ_cls)}
{row('Occluded', str(s.occluded), 'bad' if s.occluded else 'ok')}
{row('Occluder', f'&lt;{s.occluder_tag or "-"}&gt; {s.occluder_label or ""}', 'bad' if s.occluded else '')}</table>
<div class="lg-section">Semantic</div>
<table>{row('Node ID', m.semantic_node_id or 'n/a')}
{row('Interactives', str(m.interactive_element_count))}
{row('Planned action', m.planned_action)}
{row('Dead edge', str(m.dead_edge_detected), 'bad' if m.dead_edge_detected else 'ok')}</table>
<div class="lg-section">Temporal</div>
<table>{row('readyState', t.document_ready_state)}
{row('Pending network', str(t.pending_network_requests))}
{row('Eval timing', t.evaluation_timing)}</table>
"""
