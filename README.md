# NeuroRoute — Self-Optimizing AI Inference Architecture (SNH'26)

NeuroRoute is a modular AI inference routing and observability platform built for **SpectoV National Hackathon 2026 (SNH-AI-02)**. Instead of sending every query to a single monolithic model, NeuroRoute dynamically constructs and executes a per-query computational graph with complexity estimation, conditional retrieval, external tool invocation, multimodal processing, independent answer verification, automatic escalation, and compute budget enforcement.

---

## 1. Problem Statement & Solution Overview

Single-model AI pipelines over-spend on simple queries and under-verify complex ones. NeuroRoute solves this by:
- **Classifying query complexity** (`EASY`, `MEDIUM`, `HARD`) before inference.
- **Dynamically constructing a per-query DAG** (`ExecutionGraph`) with conditional branches.
- **Metering tokens, latency, and estimated cost** across every model call.
- **Verifying answers independently** and escalating at most once when confidence falls below threshold.

---

## 2. Architecture & Dynamic Execution Graph

- **Backend (`backend/`)**: Python 3.11 + FastAPI, `google-genai` SDK, SQLite (local) / PostgreSQL (`DATABASE_URL` via `psycopg[binary]`).
- **Frontend (`frontend/`)**: React 18 + Vite + TypeScript + Tailwind CSS v4.
- **Dynamic Execution Planner & Executor** (`backend/app/services/execution_graph.py`):
  - Nodes: `MODALITY_DETECTION` → `COMPLEXITY_ANALYSIS` → conditional `VISION_PROCESSING` / `AUDIO_PROCESSING` → conditional `RETRIEVAL` (TF-IDF) → conditional `TOOL_EXECUTION` (`calculator`, `datetime_lookup`, `web_search`) → `MODEL_INFERENCE` → `VERIFICATION` → conditional `ESCALATION` → `TERMINATION`.
  - Unused nodes are explicitly marked `SKIPPED` with reasons; failures are isolated and persisted.

---

## 3. Routing, Confidence Estimation & Escalation

- **Three Distinct Inference Workflows** (`backend/app/services/routing_engine.py`; both production model settings `GEMINI_MODEL` and `GEMINI_FAST_MODEL` currently use `gemini-3.5-flash-lite`):
  - `LIGHTWEIGHT` (`EASY`): Fast, concise direct answer.
  - `RETRIEVAL` (`MEDIUM`): Local TF-IDF knowledge base retrieval (`LocalKnowledgeBase`) + grounded generation.
  - `ADVANCED_REASONING` (`HARD`): Structured 3-part reasoning (`Problem Breakdown`, `Trade-offs`, `Recommendation`).
- **Confidence & Verification** (`confidence_assessor.py`, `answer_verifier.py`):
  - Combines observable signals (answer completeness, query-answer lexical coverage, retrieval relevance) with an independent Gemini verification check (`PASSED` / `FAILED` / `ERROR`).
- **Automatic Escalation**:
  - If `confidence_score < CONFIDENCE_ESCALATION_THRESHOLD` (default `65`), NeuroRoute escalates **at most once** (`LIGHTWEIGHT → RETRIEVAL → ADVANCED_REASONING`).

---

## 4. Budget & Cost Management

- **Per-Request Limits** (`backend/app/services/budget_manager.py`):
  - Enforces `max_input_tokens` (`8000`), `max_output_tokens` (`4096`), `max_total_tokens` (`12000`), `max_execution_time_ms` (`30000`), and `max_estimated_cost_usd` (`0.05`) **before** each model/tool step.
  - Explicit termination reasons: `CONFIDENCE_REACHED`, `MAX_ESCALATIONS`, `BUDGET_EXHAUSTED`, `TIME_LIMIT`, `COST_LIMIT`, `ERROR`.
- **Estimated Cost**:
  - Uses configurable reference pricing (`gemini-public-2026-q4`: `gemini-3.5-flash-lite` at `$0.075` input / `$0.30` output per 1M tokens). Clearly labeled as **estimated**, never billed cost; unknown models return `None`.

---

## 5. Benchmark Methodology & Actual Results

- **Methodology** (`backend/app/services/benchmark_service.py`):
  - Runs identical representative queries (`10` queries across `EASY`, `MEDIUM`, `HARD` × `3` runs = `30` executions per pipeline, `delay_seconds=1.0`) through both NeuroRoute and a fixed-model baseline (`gemini-3.5-flash-lite` without dynamic routing, retrieval, tools, or escalation), evaluated by the same `AnswerVerifierService`.
- **Measured Results (Controlled 30-Execution Run)**:
  - **Success Rate**: NeuroRoute `20/30` (66.7%) vs. Baseline `18/30` (60.0%)
  - **Verifications Passed**: NeuroRoute `19/30` vs. Baseline `18/30`
  - **Total Tokens (Apples-to-Apples)**: NeuroRoute `32,207` vs. Baseline `42,362` (**`-24.0%`**)
  - **Estimated Total Cost (Apples-to-Apples)**: NeuroRoute `$0.00532337` vs. Baseline `$0.00787397` (**`-32.4%`**)
  - **Average Latency**: NeuroRoute `5,219.78 ms` vs. Baseline `4,504.38 ms` (`+15.9%`)
  - **Failure Classification**: `0` application-level errors in both pipelines; all failed executions (`10` NeuroRoute, `12` Baseline) were classified as `other_upstream` Gemini API errors.

> Results represent one controlled benchmark run using 10 representative queries and three repetitions per query. They demonstrate measured improvements in success rate, verification rate, token usage and estimated cost, with a latency trade-off. Results may vary with upstream API availability and workload.

---

## 6. Setup Instructions & Demo Workflow

### Backend (FastAPI)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# Set GEMINI_API_KEY in backend/.env (and optional DATABASE_URL for PostgreSQL)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Run all 52 automated tests:
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

### Frontend (React + Vite)
```powershell
cd frontend
npm install
copy .env.example .env
npm run dev
```

### Demo Workflow
1. **Overview**: Verify live backend health (`GET /api/v1/health`) and real SQLite/PostgreSQL telemetry.
2. **AI Playground**: Test an `EASY` math/date query (`"What is 15 * 4?"`), a `MEDIUM` RAG query, a `HARD` architecture query, or upload an image/audio file.
3. **Routing Visualizer**: Inspect the generated `ExecutionGraph` nodes, dependencies, latencies, and skipped branches.
4. **Confidence Monitor & Execution Traces**: Review verification outcomes, escalations, and persisted traces.
5. **Benchmark Lab**: Run `POST /api/v1/benchmark/run` to compare NeuroRoute vs. the fixed baseline.

---

## 7. Known Limitations
- **Upstream Gemini Rate/Availability**: Sequential multi-step pipelines can experience upstream Gemini `503`/`504` or rate-limit errors under heavy burst loads.
- **Latency Trade-Off:** In the controlled benchmark, NeuroRoute had 15.9% higher average latency than the fixed-routing baseline. Complexity estimation and independent verification add processing overhead, and actual latency varies with query complexity and upstream API availability.
- **Estimated Pricing**: Monetary cost is calculated from configurable reference rates (`gemini-public-2026-q4`), not live billing invoices.
