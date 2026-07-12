"""Session logging for gate decisions (timestamped before execution)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class SessionLogger:
	"""Append-only JSONL log of pre-execution gate decisions."""

	def __init__(self, run_id: str | None = None, log_dir: Path | None = None):
		self.run_id = run_id or datetime.now(UTC).strftime('%Y%m%dT%H%M%S')
		base = log_dir or Path(__file__).resolve().parent.parent / 'runs'
		base.mkdir(parents=True, exist_ok=True)
		self.log_path = base / f'{self.run_id}.jsonl'

	def log_event(self, event_type: str, payload: dict[str, Any]) -> None:
		record = {
			'timestamp': datetime.now(UTC).isoformat(),
			'event': event_type,
			'run_id': self.run_id,
			**payload,
		}
		with self.log_path.open('a', encoding='utf-8') as f:
			f.write(json.dumps(record, default=str) + '\n')

	def log_gate_decision(self, step: int, verdict_dict: dict[str, Any], cleared: bool) -> None:
		self.log_event(
			'gate_decision',
			{'step': step, 'cleared': cleared, 'verdict': verdict_dict, 'timing': 'pre_execution'},
		)

	def log_context_map(self, step: int, context_map: dict[str, Any]) -> None:
		self.log_event('context_map', {'step': step, 'graph': context_map})
