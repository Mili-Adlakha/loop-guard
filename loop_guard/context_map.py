"""Context state engine: semantic nodes and action-labeled transition edges."""

from __future__ import annotations

import hashlib

from pydantic import BaseModel, ConfigDict, Field

from loop_guard.extractor import semantic_node_fingerprint

if True:
	from browser_use.browser.views import BrowserStateSummary


class TransitionEdge(BaseModel):
	model_config = ConfigDict(extra='forbid')

	from_node: str
	action_hash: str
	to_node: str | None = None  # None = no transition recorded yet


class ContextMap(BaseModel):
	"""In-memory session graph (vector DB deferred to Phase 4)."""

	model_config = ConfigDict(extra='forbid')

	current_node_id: str | None = None
	nodes: dict[str, str] = Field(default_factory=dict)  # node_id -> fingerprint
	edges: list[TransitionEdge] = Field(default_factory=list)

	def _node_id_for_fingerprint(self, fingerprint: str) -> str:
		return hashlib.sha256(fingerprint.encode()).hexdigest()[:12]

	def observe_state(self, browser_state: BrowserStateSummary) -> str:
		"""Register or revisit a semantic node; return node id."""
		fingerprint = semantic_node_fingerprint(browser_state)
		node_id = self._node_id_for_fingerprint(fingerprint)
		self.nodes[node_id] = fingerprint
		self.current_node_id = node_id
		return node_id

	def record_transition(self, action_hash: str, post_state: BrowserStateSummary) -> None:
		"""Record edge after an action executes (for transition-history prediction)."""
		if self.current_node_id is None:
			return
		post_fingerprint = semantic_node_fingerprint(post_state)
		post_node_id = self._node_id_for_fingerprint(post_fingerprint)
		self.nodes[post_node_id] = post_fingerprint

		for edge in self.edges:
			if edge.from_node == self.current_node_id and edge.action_hash == action_hash:
				edge.to_node = post_node_id
				self.current_node_id = post_node_id
				return

		self.edges.append(
			TransitionEdge(from_node=self.current_node_id, action_hash=action_hash, to_node=post_node_id)
		)
		self.current_node_id = post_node_id

	def has_dead_edge(self, action_hash: str) -> bool:
		"""True if this action from current node previously produced no progress."""
		if self.current_node_id is None:
			return False
		for edge in self.edges:
			if edge.from_node != self.current_node_id or edge.action_hash != action_hash:
				continue
			if edge.to_node is None:
				continue
			# Revisit same node = dead edge (no semantic progress)
			if edge.to_node == self.current_node_id:
				return True
		return False

	def to_dict(self) -> dict:
		return {
			'current_node_id': self.current_node_id,
			'nodes': self.nodes,
			'edges': [e.model_dump() for e in self.edges],
		}
