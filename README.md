Here is your complete **`README.md`** for **AI Research Agent**, styled to match your **CareerMatch AI** layout and tone—with emojis, clean horizontal rules, a structured `Key Features` breakdown, a `Performance Benchmarks` table, a properly closed Mermaid diagram, `Project Highlights`, `Tech Stack` table, `Project Structure`, `Setup & Installation`, and `Author`:

```markdown
# 🔎 AI Research Agent

> **Live Demo:** [🚀 Open AI Research Agent](https://ai-research-agent-z1xk.onrender.com/)

A multi-agent AI research system built with **CrewAI**, **Google Gemini 3.5 Flash-Lite**, **Tavily Search API**, **Neon (serverless PostgreSQL)**, and **Streamlit**.

Enter any topic to run a sequential **3-agent pipeline** (*Researcher → Fact-Checker & Analyst → Report Writer*) that retrieves grounded web sources, audits claims, and generates a concise, source-cited Markdown report—complete with **live latency/token telemetry**, a **3-query guest limit**, and **private per-user report history**.

---

## ✨ Key Features

### 🤖 1. Three-Agent Sequential Research Pipeline
- **Researcher:** Calls the **Tavily Search API** to retrieve clean, deduplicated URLs and snippets, extracting core facts with fail-fast URL verification (aborts before LLM spend if zero unique URLs are found).
- **Fact-Checker & Analyst:** Audits extracted claims, removes duplicate context, and synthesizes verified insights.
- **Report Writer:** Produces a structured, source-cited Markdown report (`Introduction`, `Key Findings`, `Analysis`, `Conclusion`, and `Sources`).

### ⚡ 2. Performance & Cost Optimization (v3)
- Migrated from **Groq + DuckDuckGo** to **Google Gemini 3.5 Flash-Lite + Tavily Search API**, cutting end-to-end latency by **88.8%** (`123.6s → 13.9s`) and total token usage by **43.3%** (`13,805 → 7,833` tokens).
- Trimmed search breadth, eliminated duplicate inter-agent context, and capped per-call output tokens for fast, reliable production runs.

### 🔐 3. Guest Mode, Authentication & Private Report History
- **3-query guest limit** with an `@st.dialog` login modal so visitors can test the app immediately before signing up.
- Secure user sign-up and login with **`bcrypt`-hashed passwords**.
- **Neon (serverless PostgreSQL)** persists per-user report history privately via `psycopg2`—users only see their own saved reports.

### 📊 4. Live Observability & Production Resilience
- Displays per-run telemetry (**latency, prompt/completion token split, unique source count, and active model**) in both the Streamlit UI and CLI.
- One-click **Markdown report download** from the dashboard.
- Structured error handling for rate limits (`429`), payload caps (`413`), missing/retired models (`404`), invalid API keys, empty topics, and database errors.
- All secrets remain strictly in `.env` / Render environment variables and are never exposed in the UI or logs.

---

## 📊 Performance Benchmarks

Tested on the query `"Impact of AI on healthcare"`:

| Version | Stack | Latency | Total Tokens | Split (`in` / `out`) | Sources | vs. Baseline |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Baseline** | Groq + DuckDuckGo | `123.6s` | `13,805` | — | `7` | — |
| **v1** | Groq + DuckDuckGo (2 queries, 4.8k cap) | `32.9s` | `9,753` | `6,842` / `2,911` | `6` | -73.4% latency, -29.4% tokens |
| **v2** | Groq + DuckDuckGo (no dup context) | `42.9s` | `6,910` | `4,588` / `2,322` | `6` | -65.3% latency, -49.9% tokens |
| **v3 (Current)** | **Gemini 3.5 Flash-Lite + Tavily** | **`13.9s`** | **`7,833`** | **`5,318` / `2,515`** | **`5`** | **-88.8% latency, -43.3% tokens** |

---

## 🏗️ System Architecture

```mermaid
flowchart LR
    U[User topic] --> T[Tavily Search API<br/>tools.py]
    T -->|deduped URLs + snippets| R[Researcher<br/>extracts facts]
    R -->|findings + URLs| A[Fact-Checker & Analyst<br/>audits claims]
    A -->|verified insights| W[Report Writer]
    W --> O[Markdown report + Metrics]
    O --> DB[(Neon PostgreSQL<br/>users + reports)]
    R & A & W -.-> L[(Gemini 3.5 Flash-Lite)]
```

---

## 🏆 Project Highlights

- **Built a 3-agent research pipeline** (*Researcher → Fact-Checker → Writer*) using **CrewAI**, **Gemini 3.5 Flash-Lite**, and **Tavily** for cited Markdown reports with fail-fast URL checks.
- **Integrated Google Gemini 3.5 Flash-Lite** for grounded synthesis and **Neon (serverless PostgreSQL)** to securely store user credentials and private report history.
- **Migrated from Groq + DuckDuckGo** (`123.6s`, `13,805` tokens) to **Gemini 3.5 Flash-Lite + Tavily** (`13.9s`, `7,833` tokens), cutting latency by **88.8%** and tokens by **43.3%** for faster live responses.
- **Added a 3-query guest limit**, `bcrypt` auth, and live latency/token metrics in **Streamlit**, deployed on **Render**.

---

## 🛠️ Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Frontend UI** | Streamlit (interactive dashboard, `@st.dialog` auth modal) |
| **Agent Orchestration** | CrewAI (`Agent`, `Task`, `Crew`, `Process`, `LLM`) |
| **LLM Inference** | Google Gemini 3.5 Flash-Lite (`google-genai`) |
| **Web Search** | Tavily Search API (`tavily-python`) |
| **Database** | Neon (serverless PostgreSQL) via `psycopg2` |
| **Security & Config** | `bcrypt`, `python-dotenv` |
| **Deployment** | Render |

---

## 📁 Project Structure

```text
AI-Research-Agent/
├── app.py                     # Streamlit UI (guest limit, auth modal, research, history)
├── agents.py                  # LLM config, 3-agent pipeline, crew, metrics
├── db.py                      # Neon PostgreSQL connection, users, saved reports
├── tools.py                   # Tavily search tool & fail-fast URL verification
├── requirements.txt           # Project dependencies
├── .env.example               # Safe template for required API keys
├── .gitignore                 # Excludes .venv/, .env, __pycache__/
└── README.md
```

---

## ⚡ Setup & Installation

### 1. Clone the repository
```bash
git clone [https://github.com/bokkavivek/AI-Research-Agent.git](https://github.com/bokkavivek/AI-Research-Agent.git)
cd AI-Research-Agent
```

### 2. Create & activate a virtual environment
*(Python 3.10–3.13 recommended; CrewAI does not support Python 3.14 yet)*

**Windows PowerShell:**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Mac / Linux:**
```bash
python -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure environment variables
Create a `.env` file in the root directory:
```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini/gemini-3.5-flash-lite
TAVILY_API_KEY=your_tavily_api_key_here
DATABASE_URL=postgresql://user:pass@host/neondb?sslmode=require
```

### 5. Run the app
**Streamlit app:**
```bash
streamlit run app.py
```

**CLI mode:**
```bash
python agents.py "Impact of AI on healthcare"
```

---

## 👤 Author
**Vivek Bokka** — [GitHub](https://github.com/bokkavivek)

```