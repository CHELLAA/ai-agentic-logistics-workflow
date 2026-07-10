# Autonomous Logistics Disruption Handler

A production-grade multi-agent system that autonomously handles logistics disruptions (delays, breakdowns, port closures, weather events) using LangGraph orchestration. The system analyzes disruptions, evaluates alternative carriers/routes, executes reroutes, and notifies stakeholders — all without human intervention.

Includes a trajectory-based evaluation framework comparing **Azure OpenAI GPT-5.1**, **Google Gemini 2.5 Flash**, and **Llama 3.1 8B (Ollama)** on identical disruption scenarios.

## Business Problem

Logistics disruptions — vehicle breakdowns, port closures, severe weather, labour strikes — cost the global supply chain industry an estimated **$56 billion annually**. In India alone, the logistics sector faces 15–20% efficiency loss due to inadequate disruption management.

Current state:
- Manual rerouting takes **2–3 hours** per incident (phone calls, carrier negotiations, record updates)
- No 24/7 autonomous resolution capability in most mid-size logistics companies
- Missed SLAs trigger 5–15% penalty clauses; customer churn after delivery failure reaches 30–40%

This system reduces resolution time from hours to **under 10 seconds** — fully autonomously.

## System Architecture

```
                    ┌─────────────┐
                    │   ALERT     │
                    │   INPUT     │
                    └──────┬──────┘
                           │
                    ┌──────▼──────┐
                    │  INGESTION  │  Parse & validate alert
                    │    AGENT    │  Assess initial severity
                    └──────┬──────┘
                           │
                    ┌──────▼──────┐
                    │  ANALYSIS   │  LLM-powered root cause analysis
                    │    AGENT    │  Impact scoring & urgency assessment
                    └──────┬──────┘
                           │
                ┌──────────┼──────────┐
                │ reroute  │          │ no reroute
                │ needed   │          │ needed
                │          │          │
         ┌──────▼──────┐   │   ┌──────▼──────┐
         │    ROUTE     │   │   │ NOTIFICATION│
         │  EVALUATOR   │   │   │    AGENT    │
         │    AGENT     │   │   └─────────────┘
         └──────┬──────┘   │
                │          │
         ┌──────▼──────┐   │
         │  EXECUTION  │   │
         │    AGENT    │   │
         └──────┬──────┘   │
                │          │
        ┌───────┼───────┐  │
        │       │       │  │
     SUCCESS  RETRY  MAX_RETRIES
        │       │       │
 ┌──────▼───┐   │  ┌────▼─────┐
 │ NOTIFY   │   │  │ ESCALATE │
 │ AGENT    │   │  │ (human)  │
 └──────────┘   │  └──────────┘
                │
         ┌──────▼──────┐
         │    ROUTE     │  (self-healing loop)
         │  EVALUATOR   │
         └─────────────┘
```

## Tech Stack

| Technology | Purpose |
|---|---|
| Python 3.14 | Runtime |
| LangGraph | Multi-agent graph orchestration |
| LangChain | Tool definitions & LLM wrappers |
| langchain-openai | AzureChatOpenAI integration |
| langchain-google-genai | Google Gemini integration |
| langchain-ollama | Local Ollama Llama integration |
| Azure OpenAI Service | GPT-5.1 (closed-source model) |
| Google Gemini | Gemini 2.5 Flash (alternative model) |
| Ollama + Llama 3.1 8B | Open-source local model evaluation |
| Pydantic v2 | Data models & state schemas |
| Rich | Terminal UI & trajectory tables |
| python-dotenv | Environment variable management |
| pytest | Unit testing |
| SQLite (stdlib `sqlite3`) | Persistent execution, notification, and trajectory storage |

## Prerequisites

- Python 3.14+
- Azure OpenAI Service with a GPT-5.1 deployment
- Google AI API key for Gemini access
- Ollama running locally with a pulled Llama model (for `--model llama` and 3-model evaluation)
- pip or uv for package management

## Installation & Setup

```bash
# Clone the repository
git clone <repo-url>
cd ai-logistics-agent

# Create virtual environment
python -m venv .venv

# Activate (Windows)
.venv\Scripts\activate

# Activate (macOS/Linux)
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Copy environment template and rename
# Windows:
copy .env.example .env
# macOS/Linux:
cp .env.example .env

# Edit .env with your actual API keys and configuration
# (see Environment Variables section below)
```

## Environment Variables

Copy `.env.example` to `.env` and configure:

| Variable | Description | Example |
|---|---|---|
| `AZURE_OPENAI_API_KEY` | Your Azure OpenAI API key | `abc123...` |
| `AZURE_OPENAI_ENDPOINT` | Your Azure OpenAI resource endpoint | `https://your-resource.openai.azure.com/` |
| `AZURE_OPENAI_DEPLOYMENT_NAME` | Your model deployment name in Azure | `gpt-5.1` |
| `AZURE_OPENAI_API_VERSION` | Azure OpenAI API version | `2024-12-01-preview` |
| `GOOGLE_API_KEY` | Your Google AI API key | `AIza...` |
| `GEMINI_MODEL` | Gemini model to use | `gemini-2.0-flash` |
| `OLLAMA_BASE_URL` | Ollama server URL | `http://localhost:11434` |
| `OLLAMA_MODEL` | Ollama model tag | `llama3.1:8b` |
| `LOG_LEVEL` | Logging verbosity | `INFO` |
| `DB_PATH` | Path for SQLite runtime database | `data/logistics.db` |

## Running the System

```bash
# Run a single scenario with Azure GPT-5.1
python main.py --scenario 0 --model azure

# Run a single scenario with Google Gemini
python main.py --scenario 2 --model gemini

# Run a scenario with both models sequentially
python main.py --scenario 1 --model both

# Run a single scenario with local Llama (Ollama)
python main.py --scenario 3 --model llama

# Run a scenario with all models (azure + gemini + llama)
python main.py --scenario 1 --model all

# Available scenarios (0-14):
#   0: Truck breakdown near Nagpur (HIGH)
#   1: Traffic delay Chennai→Bangalore (MEDIUM)
#   2: Port closure in Mumbai (CRITICAL)
#   3: Flooding in Odisha (HIGH)
#   4: Minor maintenance near Gurgaon (LOW)
#   5-14: Additional mixed-severity and edge-case scenarios
```

## Running Evaluation

```bash
# Full model comparison across all 15 scenarios (Azure + Gemini + Llama)
python main.py --evaluate

# This will:
# 1. Run each scenario through Azure GPT-5.1
# 2. Run each scenario through Google Gemini
# 3. Run each scenario through Llama (Ollama)
# 4. Calculate trajectory metrics for all models
# 5. Print a side-by-side comparison table
# 6. Save results to evaluation/results/comparison_TIMESTAMP.json
```

## Running Tests

```bash
# Run all tests
pytest tests/ -v

# Run specific test files
pytest tests/test_tools.py -v
pytest tests/test_agents.py -v
pytest tests/test_evaluation.py -v
```

## Project Structure

```
ai-logistics-agent/
├── README.md                          # This file
├── requirements.txt                   # Python dependencies
├── .env.example                       # Environment variable template
├── .gitignore                         # Git ignore rules
├── main.py                            # CLI entry point
├── config/
│   ├── settings.py                    # Pydantic settings (singleton)
│   └── llm_factory.py                 # LLM factory (azure/gemini)
├── state/
│   └── graph_state.py                 # GraphState TypedDict
├── agents/
│   ├── ingestion_agent.py             # Alert parsing & validation
│   ├── analysis_agent.py              # LLM-powered disruption analysis
│   ├── route_evaluator_agent.py       # Carrier lookup & route optimization
│   ├── execution_agent.py             # Reroute execution with self-healing
│   └── notification_agent.py          # Stakeholder notifications
├── tools/
│   ├── carrier_lookup_tool.py         # Alternative carrier search
│   ├── route_optimizer_tool.py        # Route optimization with distance matrix
│   └── notification_tool.py           # Notification dispatch
├── graph/
│   └── workflow.py                    # LangGraph StateGraph definition
├── evaluation/
│   ├── trajectory_logger.py           # SQLite-backed trajectory logging
│   ├── metrics.py                     # 8 evaluation metrics
│   └── model_comparator.py            # Side-by-side model comparison
├── data/
│   ├── mock_alerts.json               # 15 disruption scenarios
│   ├── carrier_database.json          # 8 mock carriers
│   └── logistics.db                   # Auto-created SQLite runtime database
├── tests/
│   ├── test_agents.py                 # Agent unit tests
│   ├── test_tools.py                  # Tool unit tests
│   └── test_evaluation.py             # Metrics unit tests
└── report/
    └── research_report.md             # Research findings
```

## Decision Log (ADR Style)

This section records production-relevant engineering decisions, including AI-tool usage, alternatives considered, risks, and operational impact.

### AI Tooling Governance
- AI tooling used: GitHub Copilot for scaffolding, repetitive boilerplate, initial test skeletons, and documentation drafts.
- Human gate: all AI-generated code was manually reviewed, edited, and validated before acceptance.
- Verification path: local scenario runs (`python main.py ...`) and automated tests (`pytest`).

### ADR-001: Centralized Model Factory
- Status: Accepted
- Decision: Use a single `get_llm(model_name)` factory abstraction for model selection.
- Rationale: keeps agents model-agnostic and prevents provider-specific coupling.
- Alternatives rejected:
       - Hardcoded model instantiation inside each agent.
       - Direct generic `ChatOpenAI` usage for Azure paths.
- Trade-off: slightly more indirection in exchange for cleaner maintainability and easier benchmark switching.
- Risk: provider-specific parameter drift can accumulate in factory code.
- Mitigation: keep provider config centralized in `config/settings.py` and factory in `config/llm_factory.py`.
- Impact: lower refactor cost when adding/removing model providers.

### ADR-002: LangGraph State-Machine Orchestration
- Status: Accepted
- Decision: Implement workflow as explicit graph nodes with conditional transitions.
- Rationale: deterministic control flow for multi-agent operations and easier failure-path reasoning.
- Alternatives rejected:
       - Linear pipeline without branch logic.
       - Implicit orchestration inside one monolithic agent.
- Trade-off: graph design overhead vs clearer runtime behavior.
- Risk: incorrect edge conditions can silently change business behavior.
- Mitigation: explicit route guards and trajectory inspection per step.
- Impact: improved debuggability and easier extension of recovery/escalation paths.

### ADR-003: Trajectory-First Evaluation
- Status: Accepted
- Decision: log each step with input/output/reasoning/tool-call/timing metadata.
- Rationale: evaluate behavior quality, not only final outcomes.
- Alternatives rejected:
       - Final-output-only scoring.
       - Sparse event logging.
- Trade-off: higher log volume and storage overhead.
- Risk: logging schema inconsistency across agents.
- Mitigation: normalized trajectory entry shape and shared metric computation.
- Impact: faster root-cause analysis and richer model comparison.

### ADR-004: SQLite Runtime Persistence
- Status: Accepted
- Decision: replace append-only file logs with SQLite tables (`executions`, `notifications`, `trajectories`).
- Rationale: queryability, durability, and easier reporting for operational reviews.
- Alternatives rejected:
       - Flat JSON/JSONL file logs.
       - In-memory-only runtime history.
- Trade-off: minimal DB lifecycle management overhead.
- Risk: contention or growth issues if writes scale without retention policy.
- Mitigation: indexed lookup paths and explicit DB path configuration.
- Impact: stronger auditability and reproducible evaluation queries.

### ADR-005: Deterministic Route Scoring in Critical Path
- Status: Accepted
- Decision: use deterministic composite scoring (reliability, time, cost) for route choice.
- Rationale: reduce non-deterministic LLM output influence for operational decisions.
- Alternatives rejected:
       - Free-form LLM ranking as primary decision signal.
       - Manual-only route selection.
- Trade-off: less expressive optimization vs higher predictability.
- Risk: heuristic weights may not match business objectives across all contexts.
- Mitigation: make weights explicit and tune using evaluation data.
- Impact: stable route selection behavior and easier performance tuning.

### ADR-006: Safety Escalation Path
- Status: Accepted
- Decision: include explicit escalation endpoint for non-recoverable flows.
- Rationale: autonomous operation requires a bounded safety fallback for edge failures.
- Alternatives rejected:
       - Infinite autonomous retries.
       - Silent failure without escalation.
- Trade-off: occasional manual intervention to preserve operational safety.
- Risk: escalation thresholds may be too aggressive or too lenient.
- Mitigation: tune retry/escalation policies with production telemetry.
- Impact: safer failure handling and clearer operational ownership boundaries.

## Evaluation Methodology

The evaluation framework compares models across 8 metrics using trajectory-based analysis:

| Metric | Weight | Description |
|---|---|---|
| Tool Call Accuracy | 25% | Percentage of tool calls that succeed and return useful data |
| Reasoning Coherence | 20% | Entity overlap between agent input and reasoning output (1-5 scale) |
| Error Recovery Rate | 20% | Percentage of errors successfully recovered from |
| Step Efficiency | 15% | Optimal steps (5) vs actual steps including retries |
| Task Completion | 20% | Whether the workflow reached a terminal node |

Additional tracked metrics (not in composite score):
- Average latency per step (ms)
- Total execution time (ms)

## Key Findings: Azure GPT-5.1 vs Gemini 2.5 Flash vs Llama 3.1 8B

| Dimension | Azure GPT-5.1 | Gemini 2.5 Flash | Llama 3.1 8B (Ollama) |
|---|---|---|---|
| **Tool Calling** | Strong structured output consistency | Strong function calling support | Depends on local model behavior and prompt robustness |
| **Reasoning Quality** | Strong on complex multi-step disruptions | Competitive on straightforward scenarios | Good baseline reasoning; may need stricter prompts for parity |
| **Latency** | Moderate API round-trip latency | Generally faster API response latency | Depends on local hardware; can be very fast on tuned setups |
| **Cost** | Pay-per-token Azure pricing | Pay-per-token pricing (with free-tier options) | Local inference cost profile; no per-request API charge |
| **Error Handling** | Reliable structured fallback behavior | Good recovery with occasional schema mismatch edge cases | Requires stronger fallback and validation guards |
| **Best For** | Reliability-focused production paths | Cost-aware cloud deployments | Local/offline and open-source experimentation |

> **Note**: Actual metrics depend on your specific Azure deployment, hardware for Ollama, and scenario complexity. Run `python main.py --evaluate` to generate your own comparison.

## Example Output

Running scenario 0 with Gemini produces output like:

```
╭──────────────── Logistics Disruption Handler ────────────────╮
│ Alert: ALT-2024-001                                          │
│ Carrier: TransIndia Logistics                                │
│ Route: Mumbai -> Delhi                                       │
│ Disruption: BREAKDOWN (HIGH)                                 │
│ Model: gemini                                                │
╰──────────────────────────────────────────────────────────────╯

  Agent               Status   Duration   Tool Calls
  ingestion_agent     ✓ OK     0.0 ms     0
  analysis_agent      ✓ OK     670 ms     0
  route_evaluator     ✓ OK     5.8 ms     4
  execution_agent     ✓ OK     150 ms     1
  notification_agent  ✓ OK     7.3 ms     3

  Selected Carrier: CAR-202 (Rivigo)
  Confirmation: RR-AFF16E4486A4
  Estimated Time: 18.5 hours | Cost: Rs.80,850
  Total Pipeline: 6,723ms
  Final Status: SUCCESS
  Notifications sent to all stakeholders ✓
```

## Limitations

- **Mock carrier database:** Uses static JSON data instead of live carrier APIs; real-time availability is simulated.
- **No token/cost tracking:** Current metrics do not capture per-run token usage or monetary cost per model invocation.
- **Retry state incomplete:** `retry_count` is read in the self-healing loop but not incremented within the graph flow — retry/fallback behaviour is partially simulated.
- **Single-process execution:** No horizontal scaling or multi-tenant isolation; designed for single-operator evaluation, not production fleet management.
- **Reasoning coherence metric is heuristic:** Uses entity overlap rather than human-annotated ground-truth judgments.
- **No hallucination detection:** The framework does not yet include a dedicated metric for hallucinated tool parameters or fabricated carrier data.

## Future Work

**Short-term (30 days):**
- Deploy hybrid architecture (Gemini primary + GPT-5.1 for CRITICAL escalation)
- Integrate real carrier APIs (BlueDart, Delhivery, DTDC, GATI)
- Add human-in-the-loop approval UI for CRITICAL severity
- Add token usage and cost tracking per model invocation

**Medium-term (3–6 months):**
- Fine-tune Llama 3.1 on historical logistics disruption data to close tool accuracy gap
- Build real-time carrier availability integration with webhook-based status
- Add predictive disruption detection (identify problems before alerts arrive)
- Expand scenario library from 15 to 100+ for robust statistical evaluation
- Implement proper retry_count state management for production self-healing

**Long-term:**
- Multi-tenant deployment on LangGraph Platform
- Process mining dashboards (PM4Py integration) on production trajectory data
- Confidence calibration and risk-aware execution thresholds
- A/B model routing in production with automated promotion/rollback
