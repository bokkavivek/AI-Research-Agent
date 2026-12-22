# 🔎 AI Research Agent

A multi-agent AI system that turns any topic into a structured, source-cited Markdown research report. Three specialized agents (**Researcher**, **Fact-Checker & Analyst**, and **Report Writer**) work in sequence using **CrewAI**, **Google Gemini 3.5 Flash-Lite** for fast LLM inference, and **Tavily Search API** for clean, AI-ready web retrieval. Users can try up to 3 guest queries, sign up/log in from a **Streamlit** app, and save their private report history to **Neon (serverless PostgreSQL)**.

**Live Demo:** [ai-research-agent-z1xk.onrender.com](https://ai-research-agent-z1xk.onrender.com/)

## Features

- **Three-agent pipeline:** Researcher → Fact-Checker & Analyst → Report Writer
- **Live grounded search:** Tavily Search API with fail-fast URL verification (aborts before LLM spend if zero unique URLs are found)
- **Performance & cost optimization:** Migrated from Groq + DuckDuckGo to Gemini 3.5 Flash-Lite + Tavily, reducing latency by **88.8%** (`123.6s → 13.9s`) and token usage by **43.3%** (`13,805 → 7,833` tokens)
- **Guest mode & auth:** 3-query guest limit with an `@st.dialog` login modal, user sign-up and login with `bcrypt`-hashed passwords
- **Persistent storage:** Private per-user report history stored in **Neon (serverless PostgreSQL)** via `psycopg2`
- **Live observability:** Displays per-run telemetry (latency, prompt/completion token split, unique source count, and active model) in both the UI and CLI
- **Streamlit dashboard:** Interactive input, per-agent progress status, and one-click Markdown report download
- **Production resilience:** Structured error handling for invalid API keys, rate limits (`429`), payload caps (`413`), missing/retired models (`404`), network failures, empty topics, and database errors
- **Secret safety:** API keys and database credentials stay in `.env` / Render environment variables and are never exposed in the UI or logs

## Performance Benchmarks

Tested on the query `"Impact of AI on healthcare"`:

| Version | Stack | Latency | Total Tokens | Split (`in` / `out`) | Sources | vs. Baseline |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Baseline** | Groq + DuckDuckGo | `123.6s` | `13,805` | — | `7` | — |
| **v1** | Groq + DuckDuckGo (2 queries, 4.8k cap) | `32.9s` | `9,753` | `6,842` / `2,911` | `6` | -73.4% latency, -29.4% tokens |
| **v2** | Groq + DuckDuckGo (no dup context) | `42.9s` | `6,910` | `4,588` / `2,322` | `6` | -65.3% latency, -49.9% tokens |
| **v3 (Current)** | **Gemini 3.5 Flash-Lite + Tavily** | **`13.9s`** | **`7,833`** | **`5,318` / `2,515`** | **`5`** | **-88.8% latency, -43.3% tokens** |

## Architecture

```mermaid
flowchart LR
    U[User topic] --> T[Tavily Search API<br/>tools.py]
    T -->|deduped URLs + snippets| R[Researcher<br/>extracts facts]
    R -->|findings + URLs| A[Fact-Checker & Analyst<br/>audits claims]
    A -->|verified insights| W[Report Writer]
    W --> O[Markdown report + Metrics]
    O --> DB[(Neon PostgreSQL<br/>users + reports)]
    R & A & W -.-> L[(Gemini 3.5 Flash-Lite)]


    ## Key Highlights

- Built a 3-agent research pipeline (**Researcher → Fact-Checker → Writer**) using **CrewAI**, **Gemini 3.5 Flash-Lite**, and **Tavily** for cited Markdown reports with fail-fast URL checks.
- Integrated **Google Gemini 3.5 Flash-Lite** for grounded synthesis and **Neon (serverless PostgreSQL)** to securely store user credentials and private report history.
- Migrated from **Groq + DuckDuckGo** (123.6s, 13,805 tokens) to **Gemini 3.5 Flash-Lite + Tavily** (13.9s, 7,833 tokens), cutting latency by **88.8%** and tokens by **43.3%** for faster live responses.
- Added a 3-query guest limit, `bcrypt` auth, and live latency/token metrics in **Streamlit**, deployed on **Render**.