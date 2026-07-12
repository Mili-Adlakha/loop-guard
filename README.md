# Loop Guard

**Pre-execution loop prediction for AI browser agents** — a proof-of-concept built on [browser-use](https://github.com/browser-use/browser-use).

Most agents only detect loops *after* repeated failures (action hash repetition, stagnation nudges). Loop Guard **scores the next planned action before it executes**, using browser-level signals the task LLM cannot see, and **suppresses** high-risk clicks before they touch the page.

> Research context: browser-native loop *prediction* (not detection).  
> Attribution: Mili Adlakha, Samsung Research, Noida, India.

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

```mermaid
flowchart TB
  subgraph task_layer [Task layer]
    User[User task]
    LLM[Gemini / task LLM]
  end

  subgraph loop_guard [Loop Guard — this repo]
    Planner[Action planner hook]
    Extractor[Extractor Engine]
    Context[Context State Engine]
    Risk[Risk Intelligence Engine]
    Gate{Pre-execution gate}
    Resolver[Convergence Resolver]
    HUD[Attribute HUD]
  end

  subgraph browser_use [browser-use]
    Agent[LoopGuardAgent]
    CDP[CDP / Chromium]
  end

  User --> LLM
  LLM --> Planner
  Planner --> Gate
  Extractor --> Risk
  Context --> Risk
  Gate -->|p_loop low| CDP
  Gate -->|p_loop high| Resolver
  Resolver --> LLM
  Risk --> Gate
  Gate --> HUD
  Agent --> Planner
  CDP --> Extractor
  CDP --> Context
```

### Component map (patent-aligned blocks)

| Module | Role |
|--------|------|
| `loop_guard/agent_hook.py` | `LoopGuardAgent` — intercepts `_execute_actions()` before CDP runs |
| `loop_guard/extractor.py` | **Spatial** hit-test, bounds, occlusion; **temporal** readyState / network; **semantic** fingerprints |
| `loop_guard/context_map.py` | Semantic nodes + action-labeled transition edges (dead-edge detection) |
| `loop_guard/risk_engine.py` | Fuses feasibility + history into `p_loop` |
| `loop_guard/gate.py` | Pre-execution gate — suppress or clear |
| `loop_guard/resolver.py` | Typed corrective instructions (Blocked / Wrong approach / Temporary / Stale) |
| `loop_guard/attribute_panel.py` | In-page HUD for live attribute inspection |

### Control flow (one agent step)

```
1. browser-use builds page state (DOM, screenshot, selector map)
2. Task LLM returns planned action(s)
3. Loop Guard extracts spatial / semantic / temporal attributes
4. Risk engine computes p_loop
5. IF p_loop ≥ threshold → suppress, inject correction, skip CDP
   ELSE → browser-use executes action via CDP
6. Transition graph updated for history-based prediction on next step
```

**Key differentiator:** step 5 runs *before* step 6. Reactive loop detectors run *after* step 6.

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

## Is the LLM really executing the steps?

**Yes**, in `run_demo.py`:

1. **Gemini** (`gemini-3-flash-preview`) receives the task + browser state each step and returns structured actions (click, input, etc.).
2. **browser-use** executes cleared actions through CDP.
3. **Loop Guard** only blocks *before* CDP — it does not replace the LLM.

The initial `navigate` to a URL in the task is auto-added by browser-use when it detects a URL in the task string. Everything after that is LLM-planned unless suppressed by the gate.

Gate decision logs are written to `runs/<timestamp>/` as JSONL with `"timing": "pre_execution"`.

---

## CDP vs browser-core (POC note)

This POC uses **CDP stand-ins** for browser-core signals (hit-test, occlusion, readyState). A production Samsung Browser integration would read compositor-accurate hit-test and engine-level network attribution directly. The control-flow property — **evaluate before execute** — is the same.

---

## Project layout

```
loop-guard/
├── loop_guard/          # Core gate, extractor, context map, HUD
├── scenarios/           # Local test pages (pytest-httpserver)
├── tests/               # CI tests (mock LLM + real browser)
├── docs/screenshots/    # README visuals
├── run_demo.py          # Visual demo runner
└── scripts/             # Screenshot capture for docs
```

---

## License

MIT — see [LICENSE](LICENSE).

## Acknowledgments

Built on [browser-use](https://github.com/browser-use/browser-use). Research framing: pre-execution loop prediction for Samsung Browser (Samsung Research, Noida, India).
