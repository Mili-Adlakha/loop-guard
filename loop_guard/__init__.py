"""Pre-execution loop prediction for browser-use agents."""

from loop_guard.agent_hook import LoopGuardAgent
from loop_guard.gate import LoopGuard, LoopGuardConfig
from loop_guard.views import ErrorCause, GateVerdict

__all__ = ['LoopGuard', 'LoopGuardAgent', 'LoopGuardConfig', 'GateVerdict', 'ErrorCause']
