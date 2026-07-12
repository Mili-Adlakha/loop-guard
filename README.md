# Loop Guard

**Pre-execution loop prediction for AI browser agents** — a proof-of-concept built on [browser-use](https://github.com/browser-use/browser-use).

AI browser agents plan actions from what the **task LLM can see**: DOM text, element indices, and optional screenshots. They cannot see what the **browser engine knows** — compositor hit-test results, occlusion layers, pending network work, or whether an identical action already failed on this page state.

That gap produces **silent loops**: the model picks the right element index, the click executes, nothing changes, and the agent retries the same action until step budget or reactive heuristics kick in.

Loop Guard closes the gap by inserting a **pre-execution gate** between LLM planning and CDP execution. Each planned `click` / `input` is scored with browser-level signals and session transition history. High-risk actions are **suppressed before they touch the page**, and a typed corrective instruction is injected into the next LLM turn.

> **Research context:** browser-native loop *prediction* (not post-hoc detection).  
> **Attribution:** Mili Adlakha, Samsung Research, Noida, India.  
> **Product framing:** Samsung Browser — evaluate before execute.

### Prediction vs reactive detection

| | Reactive loop detection (typical agents) | Loop Guard (this repo) |
|---|------------------------------------------|-------------------------|
| **When** | After action executes and state is re-read | Before CDP sends input events |
| **Signal** | Repeated action hashes, stagnation nudges | Hit-test, occlusion, dead edges, page readiness |
| **Cost** | Wasted clicks, API tokens, user time | One extractor pass per planned action |
| **Recovery** | Generic "you seem stuck" prompts | Typed instructions (blocked overlay, wrong approach, loading, stale index) |
| **browser-use default** | `loop_detection_enabled=True` | `LoopGuardAgent` sets it to `False` — gate replaces it |

---

## Demo at a glance

| Mode | What you see |
|------|----------------|
| **Baseline** (`run_demo.py`) | Gemini plans actions → browser-use executes → agent may waste clicks on occluded buttons |
| **Loop Guard** (`run_demo.py --gate`) | Same LLM planning → **gate evaluates before CDP** → blocked clicks never run → corrective instruction fed back |

Regenerate all README screenshots (no API key):

```bash
uv run python scripts/capture_screenshots.py
```

---

## Scenario gallery

### 1. Occlusion — spatial block (default demo)

The LLM correctly identifies **Confirm order** in the DOM, but a **promo bar covers the button**. Element index ≠ click landing point. Loop Guard suppresses before CDP runs.

![Occlusion demo with attribute HUD](docs/screenshots/01-occlusion-page.png)

*Extractor HUD shows `hit_test_matches=false`, `occluded=true`, `p_loop=0.95` → **SUPPRESSED** (Cause A: blocked target).*

After the agent closes the promo (or receives a corrective instruction to do so), the confirm button becomes reachable:

![Occlusion resolved](docs/screenshots/04-occlusion-resolved.png)

---

### 2. Overlay — cookie modal success path

Cookie modal blocks checkout. **Dismiss** is the only viable first click; then **Next** advances to Step 2.

![Cookie modal blocks checkout](docs/screenshots/02-overlay-cookie-modal.png)

![Overlay success — Step 2](docs/screenshots/03-overlay-step2.png)

Run: `uv run python run_demo.py --gate --slow --scenario overlay`

---

### 3. Fail loop — invisible blocker (no recovery)

Every **Next** click is silently intercepted. Baseline agents increment the attempt counter; Loop Guard suppresses after dead-edge detection.

![Fail loop with invisible overlay](docs/screenshots/05-fail-loop.png)

*HUD: invisible `#click-blocker`, dead-edge detected, `transition_edge_count=3` → suppress before more wasted steps.*

Run: `uv run python run_demo.py --compare-fail --slow --scenario fail`

---

### 4. Form fail — wrong approach (Type B)

**Next** is disabled until name and email are filled. Clicking the disabled button is a semantic dead-end, not a spatial block.

![Form fail — disabled Next attempts](docs/screenshots/06-form-fail.png)

Correct path — fill fields first, then Next is enabled:

![Form ready — fields filled](docs/screenshots/07-form-ready.png)

Run: `uv run python run_demo.py --gate --scenario form-fail` or `--scenario form`

---

### 5. Slow XHR — temporal gate (Type C)

Agent clicks **Continue** while async content is still loading. Temporal attributes show `page_ready=false` and pending network work.

![Slow XHR — loading in progress](docs/screenshots/08-slow-xhr.png)

Run: `uv run python run_demo.py --gate --slow --scenario slow`

---

## Architecture

Loop Guard is a thin layer on top of browser-use. It does **not** replace the task LLM — it intercepts the action batch between `_get_next_action()` and `multi_act()`, evaluates each planned interaction, and either clears the batch for CDP or returns a corrective memory without executing anything.

### System overview

```mermaid
flowchart TB
  subgraph perception [What the task LLM sees]
    DOM[DOM + selector map]
    SS[Screenshot optional]
    Task[User task string]
  end

  subgraph task_layer [Task layer]
    LLM[Gemini / task LLM]
    Plan[Structured action batch]
  end

  subgraph loop_guard [Loop Guard]
    Hook[LoopGuardAgent._execute_actions]
    Parse[Action parser]
    Extractor[Extractor Engine]
    Context[Context State Engine]
    Risk[Risk Intelligence Engine]
    Gate{Pre-execution gate<br/>p_loop ≥ threshold?}
    Resolver[Convergence Resolver]
    HUD[Attribute HUD]
    Log[Session JSONL log]
  end

  subgraph browser_core [Browser signals POC via CDP]
    Hit[elementFromPoint hit-test]
    Bounds[Element bounds + visibility]
    Ready[document.readyState]
    Net[Pending network count]
  end

  subgraph browser_use [browser-use + Chromium]
    State[BrowserStateSummary]
    CDP[CDP input events]
  end

  Task --> LLM
  DOM --> LLM
  SS --> LLM
  LLM --> Plan
  Plan --> Hook
  Hook --> Parse
  Parse --> Extractor
  State --> Extractor
  CDP --> Hit
  CDP --> Bounds
  CDP --> Ready
  CDP --> Net
  Hit --> Extractor
  Bounds --> Extractor
  Ready --> Extractor
  Net --> Extractor
  State --> Context
  Extractor --> Risk
  Context --> Risk
  Risk --> Gate
  Gate -->|clear| CDP
  Gate -->|suppress| Resolver
  Resolver -->|corrective instruction| LLM
  Gate --> HUD
  Gate --> Log
  CDP -->|post-action state| Context
```

### One agent step (sequence)

```mermaid
sequenceDiagram
  participant User
  participant LLM as Task LLM
  participant Agent as LoopGuardAgent
  participant Gate as LoopGuard
  participant Ext as Extractor
  participant Ctx as ContextMap
  participant CDP as Chromium CDP

  User->>Agent: task
  Agent->>CDP: capture BrowserStateSummary
  Agent->>Ctx: observe_state (semantic fingerprint)
  Agent->>LLM: page state + history
  LLM->>Agent: planned actions [click index=3, ...]

  Agent->>Gate: evaluate_batch(actions)
  loop each planned click/input
    Gate->>Ext: extract feasibility + attributes
    Ext->>CDP: hit-test at element center
    Ext->>Gate: spatial / temporal / semantic attrs
    Gate->>Ctx: has_dead_edge(action_hash)?
    Gate->>Gate: fuse → p_loop
  end

  alt p_loop ≥ 0.75
    Gate->>Agent: suppress + corrective instruction
    Agent->>LLM: next step sees [Loop Guard] memory
    Note over CDP: No click sent — zero wasted interaction
  else p_loop < 0.75
    Gate->>Agent: cleared
    Agent->>CDP: multi_act(actions)
    CDP->>Agent: post-action state
    Agent->>Ctx: record_transition(action_hash)
  end
```

**Hook point:** `LoopGuardAgent._execute_actions()` in `loop_guard/agent_hook.py` — runs after the LLM returns `last_model_output.action`, before `multi_act()`.

### Patent-aligned component map

| Patent block | Module | Responsibility |
|--------------|--------|----------------|
| Action planner hook | `agent_hook.py` | Subclass browser-use `Agent`; disable reactive loop detection; gate batch |
| Extractor Engine | `extractor.py` | Collect spatial, semantic, temporal attributes for a *planned* action |
| Context State Engine | `context_map.py` | Semantic node fingerprints + action-labeled transition edges |
| Risk Intelligence Engine | `risk_engine.py` + `gate.py` | Score feasibility + history → `p_loop`; threshold decision |
| Pre-execution gate | `gate.py` | Suppress or clear; attach evidence and scores to verdict |
| Convergence Resolver | `resolver.py` | Map error cause → agent-facing recovery instruction |
| Attribute panel | `attribute_panel.py` | Live in-page HUD for demo / debugging |
| Session audit | `session_log.py` | JSONL records with `"timing": "pre_execution"` |

### Signal taxonomy (Extractor Engine)

The task LLM receives flattened element indices. Loop Guard re-evaluates the **same planned action** against signals the LLM never gets:

| Dimension | Signals collected | Example failure |
|-----------|-------------------|-----------------|
| **Spatial** | Target bounds, click centroid, `elementFromPoint` hit-test, occlusion flag, occluder label | Promo bar covers Confirm — index 3 is correct, click lands on `#promo-bar` |
| **Semantic** | Page URL/title fingerprint, interactive element count, `action_hash`, dead-edge flag, transition count | Same `click\|1` from this node already returned to same node |
| **Temporal** | `document.readyState`, `page_ready`, pending network request count | Continue clicked while XHR still in flight |

All three feed the risk engine. Spatial mismatches dominate occlusion demos; history dominates fail-loop; temporal dominates slow-XHR.

### Risk scoring (`p_loop`)

For each gated action (`click`, `input` in Phase 1):

1. **Feasibility score** `s_feasibility` — from structural browser evidence:

   | Condition | Score | Cause |
   |-----------|-------|-------|
   | Invalid / stale index | 1.0 | D — Corrupted state |
   | Not visible / zero bounds | 0.85 | A — Blocked |
   | Occluded or hit-test mismatch | 0.95 | A — Blocked |
   | Page loading / many pending requests | 0.7 | C — Temporary |
   | Otherwise | 0.0 | — |

2. **History score** `s_history` — from context map:

   | Condition | Score | Cause |
   |-----------|-------|-------|
   | Dead edge: same action from this semantic node previously produced no progress | 0.9 | B — Wrong approach |
   | Otherwise | 0.0 | — |

3. **Fusion** (Phase 1 — no separate evaluator model yet):

   ```
   p_loop = min(1.0, w · max(s_feasibility, s_history) + (1−w) · max(s_feasibility, s_history))
   ```

   Default `w = 0.6` (`LoopGuardConfig.structural_weight`). Default threshold: **`p_loop ≥ 0.75` → suppress**.

Verdicts include full evidence, attribute snapshot, and a corrective string for the next LLM step.

### Error causes & corrective instructions

| Cause | Name | When | Resolver tells the agent to… |
|-------|------|------|------------------------------|
| **A** | Blocked | Overlay / occlusion intercepts click | Dismiss or close the covering element first |
| **B** | Wrong approach | Action feasible but dead transition edge | Try alternate control, fill fields, or keyboard nav |
| **C** | Temporary | Page not ready / pending network | Wait, then re-evaluate |
| **D** | Corrupted state | Stale or missing element index | Refresh browser state or navigate |

### Context map (transition history)

Each page state is hashed into a **semantic node** (URL + title + interactive element fingerprint). After a cleared action executes, Loop Guard records an **edge** `(from_node, action_hash) → to_node`.

If `to_node == from_node`, the edge is **dead** — the action did not advance task progress. The next time the LLM plans the same `action_hash` from that node, `s_history` spikes and the gate suppresses early.

This is how the fail-loop scenario stops repeated Next clicks without waiting for hash-repetition heuristics.

### Integration surface

```python
from loop_guard.agent_hook import LoopGuardAgent
from loop_guard.gate import LoopGuardConfig

agent = LoopGuardAgent(
    task="...",
    llm=llm,
    browser=browser,
    loop_guard_config=LoopGuardConfig(
        p_loop_threshold=0.75,
        gate_click_input_only=True,
        show_attribute_hud=True,
    ),
)
# loop_detection_enabled=False is set automatically
await agent.run()
```

Gate decisions are logged to `runs/<timestamp>/` as JSONL. The demo runner (`run_demo.py`) adds `demo_mode` panel output for live inspection.

### POC vs production Samsung Browser

| Signal | This POC (CDP stand-in) | Production target |
|--------|-------------------------|-------------------|
| Hit-test | `elementFromPoint` via Runtime | Compositor-accurate hit-test |
| Occlusion | DOM geometry + point probe | Layer tree / z-order from browser core |
| Network readiness | Pending request count heuristic | Engine-level request attribution |
| Semantic graph | In-memory session map | Persistent fleet priors + embeddings (Phase 3–4) |

The **control-flow invariant** is identical: *evaluate the planned action against browser truth before executing it.*

---

## Quick start

### Prerequisites

- Python 3.11+
- [uv](https://github.com/astral-sh/uv)
- Google Gemini API key ([Google AI Studio](https://aistudio.google.com/app/apikey))
- Chromium (installed via `uvx browser-use install` if needed)

### Install

```bash
git clone https://github.com/Mili-Adlakha/loop-guard.git
cd loop-guard
uv sync
cp .env.example .env
# Edit .env — set GOOGLE_API_KEY
```

### Run the visual demo

```bash
# Occlusion scenario + loop guard + live browser panel
uv run python run_demo.py --gate --slow --scenario occlusion

# Same scenario without gate (baseline — wasted clicks)
uv run python run_demo.py --slow --scenario occlusion

# Side-by-side comparison (baseline, then gated)
uv run python run_demo.py --compare-fail --slow --scenario occlusion
```

### Scenarios

| `--scenario` | Purpose |
|--------------|---------|
| `occlusion` | Promo bar covers button — **LLM understands task, click still fails** (default) |
| `overlay` | Cookie modal — dismiss then proceed (success path) |
| `fail` | Invisible blocker, no recovery — compare baseline vs gate |
| `form` | Fill form correctly → step 2 |
| `form-fail` | Wrong approach — click disabled Next without filling |
| `slow` | Temporal — act before XHR completes |

### Tests (no API key)

```bash
uv run pytest tests/ -v
```

---

## How the demo runs end-to-end

The visual demo uses a **real task LLM** (Gemini) and a **real browser** (Chromium via CDP). Loop Guard is not a scripted replay.

| Step | Component | What happens |
|------|-----------|--------------|
| 1 | pytest-httpserver | Serves scenario HTML locally (occlusion, overlay, etc.) |
| 2 | browser-use | Builds `BrowserStateSummary` — DOM, selector map, optional screenshot |
| 3 | Gemini | Returns structured actions (`click`, `input`, …) for the task |
| 4 | Loop Guard | Evaluates each action → suppress or clear |
| 5 | CDP | Executes only cleared actions |
| 6 | Context map | Records transition edges after successful execution |

browser-use auto-adds an initial `navigate` when it finds a URL in the task string. Everything after that is LLM-planned unless the gate suppresses it.

Audit trail: `runs/<timestamp>/*.jsonl` with `"timing": "pre_execution"` on every verdict.

---

## Project layout

```
loop-guard/
├── loop_guard/
│   ├── agent_hook.py      # LoopGuardAgent — pre-execution hook
│   ├── gate.py            # Gate + LoopGuardConfig
│   ├── extractor.py       # Spatial / semantic / temporal extraction
│   ├── context_map.py     # Semantic nodes + transition edges
│   ├── risk_engine.py     # p_loop scoring
│   ├── resolver.py        # Typed corrective instructions
│   ├── attribute_panel.py # In-page HUD
│   └── session_log.py     # JSONL audit log
├── scenarios/             # Local test pages (pytest-httpserver)
├── tests/                 # CI tests (mock LLM + real browser)
├── docs/screenshots/      # README visuals
├── run_demo.py            # Visual demo runner (--gate, --compare-fail)
└── scripts/               # Screenshot capture for docs
```

---

## License

MIT — see [LICENSE](LICENSE).

## Acknowledgments

Built on [browser-use](https://github.com/browser-use/browser-use). Research framing: pre-execution loop prediction for Samsung Browser (Samsung Research, Noida, India).
