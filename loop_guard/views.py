"""Data models for loop-guard pre-execution prediction."""

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ErrorCause(str, Enum):
	"""Convergence resolver error types (patent block 6)."""

	BLOCKED = 'A'  # Overlay / occlusion
	WRONG_APPROACH = 'B'  # Feasible action, dead transition edge
	TEMPORARY = 'C'  # Page still loading
	CORRUPTED_STATE = 'D'  # Stale index / missing element


class PlannedAction(BaseModel):
	"""Normalized representation of an agent action before execution."""

	model_config = ConfigDict(extra='forbid')

	action_name: str
	params: dict[str, Any]
	raw_action: Any = Field(exclude=True, repr=False)

	@property
	def action_hash(self) -> str:
		index = self.params.get('index')
		if self.action_name == 'click':
			return f'click|{index}'
		if self.action_name == 'input':
			text = str(self.params.get('text', '')).strip().lower()
			return f'input|{index}|{text}'
		if self.action_name == 'navigate':
			return f'navigate|{self.params.get("url", "")}'
		return f'{self.action_name}|{sorted(self.params.items())}'


class FeasibilityEvidence(BaseModel):
	"""Browser-core stand-in signals collected before execution."""

	model_config = ConfigDict(extra='forbid')

	index_valid: bool = True
	element_visible: bool = True
	hit_test_matches: bool = True
	occluded: bool = False
	page_ready: bool = True
	pending_network_count: int = 0
	hit_element_tag: str | None = None
	target_element_tag: str | None = None
	details: list[str] = Field(default_factory=list)


class GateVerdict(BaseModel):
	"""Result of pre-execution loop-risk evaluation for one planned action."""

	model_config = ConfigDict(extra='forbid')

	suppress: bool
	p_loop: float
	cause: ErrorCause | None = None
	reason: str = ''
	corrective_instruction: str = ''
	planned_action: PlannedAction
	evidence: FeasibilityEvidence = Field(default_factory=FeasibilityEvidence)
	attributes: Any = None  # ExtractedAttributes — lazy to avoid circular import in views
	scores: dict[str, float] = Field(default_factory=dict)


class GateBatchResult(BaseModel):
	"""Evaluation result for a batch of planned actions."""

	model_config = ConfigDict(extra='forbid')

	cleared: bool
	verdicts: list[GateVerdict] = Field(default_factory=list)
	blocking_verdict: GateVerdict | None = None
