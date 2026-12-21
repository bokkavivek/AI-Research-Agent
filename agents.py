"""Research -> verify/analyze -> report. Three grounded CrewAI agents with metrics."""
import os
import re
import sys
import time
import warnings
from dataclasses import dataclass
from datetime import datetime

from crewai import LLM, Agent, Crew, Process, Task
from dotenv import load_dotenv

from tools import search_many

warnings.filterwarnings("ignore", message="A function callback cannot be saved")
load_dotenv()

MAX_TOPIC_CHARS = 200
MAX_CONTEXT_CHARS = 4800  # prevents Groq 413/429 and cuts token overhead


class ResearchError(Exception):
    """Error whose message is safe to show to the user."""


@dataclass
class ResearchOutput:
    report: str
    latency_ms: int
    total_tokens: int
    prompt_tokens: int
    completion_tokens: int
    sources_count: int
    model_used: str


def _normalize_model(model: str) -> str:
    model = (model or "").strip()
    if model and not model.startswith("groq/"):
        model = f"groq/{model}"
    return model


def get_llm(env_var: str = "GROQ_MODEL", fallback_var: str = "GROQ_MODEL") -> LLM:
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key or key.startswith("your_"):
        raise ResearchError(
            "GROQ_API_KEY is missing. Copy .env.example to .env and add your key."
        )

    raw_model = os.getenv(env_var, "").strip() or os.getenv(fallback_var, "").strip()
    if not raw_model or raw_model.startswith("choose_"):
        raise ResearchError(
            "GROQ_MODEL is missing. Run `python list_models.py` and set one in .env."
        )

    model = _normalize_model(raw_model)
    try:
        max_tokens = int(os.getenv("MAX_OUTPUT_TOKENS", "1000"))
    except ValueError:
        max_tokens = 1000

    return LLM(
        model=model,
        api_key=key,
        temperature=0.2,
        max_tokens=max_tokens,
        reasoning_effort="none",  # disables thinking tokens for faster, cheaper runs
    )


def make_agents(fast_llm: LLM, writer_llm: LLM, verbose: bool = False):
    researcher = Agent(
        role="Researcher",
        goal="Extract the most important current facts about {topic}, each with a source link, source type, and date.",
        backstory=(
            "You read retrieved web pages and snippets carefully. You prefer official sites, "
            "company announcements, government sources, and established news. You never state anything without a link."
        ),
        llm=fast_llm,
        verbose=verbose,
        allow_delegation=False,
        max_iter=1,
        tools=[],
    )
    analyst = Agent(
        role="Fact-Checker & Analyst",
        goal="Keep only reliable, current, well-linked facts from the researcher's findings.",
        backstory=(
            "You are a skeptical editor. You review every claim, number, date, and URL extracted by the researcher. "
            "You immediately drop anything vague, unsupported, outdated, unlinked, or repeated, "
            "and rank what remains by importance to a general reader."
        ),
        llm=fast_llm,
        verbose=verbose,
        allow_delegation=False,
        max_iter=1,
        tools=[],
    )
    writer = Agent(
        role="Report Writer",
        goal="Write a clear, professional Markdown report about {topic} as of {today}.",
        backstory=(
            "You write reports for ordinary readers in plain language. You use only the verified "
            "facts you are given, and you never describe your own process."
        ),
        llm=writer_llm,
        verbose=verbose,
        allow_delegation=False,
        max_iter=1,
        tools=[],
    )
    return researcher, analyst, writer


def make_tasks(researcher, analyst, writer, notify):
    research_task = Task(
        description=(
            "Topic: {topic}. Date: {today}.\n\n"
            "Search results:\n{search_results}\n\n"
            "Pick 6-8 key facts about {topic} from these results. For each fact, give the claim, "
            "the source name, the exact full URL, and the publication date (or 'date not stated'). "
            "Prefer 'full_page' sources over 'snippet' sources when available. "
            "Never invent facts, numbers, dates, or links."
        ),
        expected_output="6-8 facts with claim, source name, exact URL, and date.",
        agent=researcher,
        callback=lambda _o: notify("Cross-checking claims against sources..."),
    )
    analysis_task = Task(
        description=(
            "Topic: {topic}. Date: {today}.\n\n"
            "Review the researcher's extracted facts. Keep ONLY specific, current facts (as of {today}) "
            "that include an exact source name and URL. "
            "Remove vague, exaggerated, outdated, unlinked, or repeated items. "
            "Rank the remaining facts by importance and keep the exact source name and URL with each fact. "
            "Do not add facts or links that were not in the researcher's output."
        ),
        expected_output="3-6 ranked, verified facts with source name, exact URL, and date.",
        agent=analyst,
        context=[research_task],
        callback=lambda _o: notify("Writing your report..."),
    )
    write_task = Task(
        description=(
            "Write a report about {topic} as of {today}, using ONLY the verified facts from the analysis.\n\n"
            "Structure, in Markdown:\n"
            "# Title\n"
            "## Summary (2-3 sentences that answer the topic directly)\n"
            "## Key Findings (3-6 bullets, each with its date and a link like [Source name](URL))\n"
            "## What This Means (2-3 practical sentences for the reader)\n"
            "## Sources (a short list of the links used)\n\n"
            "Keep it under 400 words. If the verified facts are limited, say so in one sentence. "
            "Do not mention research, analysis, verification, agents, or any internal process. "
            "Do not add facts that are not in the analysis."
        ),
        expected_output="A complete Markdown report with summary, key findings with links, practical meaning, and sources.",
        agent=writer,
        context=[analysis_task],
    )
    return research_task, analysis_task, write_task


def _friendly_error(exc: Exception) -> ResearchError:
    text = f"{type(exc).__name__} {exc}".lower()
    if any(s in text for s in ("model_not_found", "does not exist", "notfound")):
        msg = "The Groq model in GROQ_MODEL was not found. Run `python list_models.py` and pick one."
    elif any(s in text for s in ("authentication", "invalid api key", "401")):
        msg = "Groq rejected the API key. Check GROQ_API_KEY in your .env file."
    elif any(s in text for s in ("ratelimit", "rate limit", "429", "413", "too large")):
        msg = "Groq rate/size limit reached. Wait a minute or lower MAX_SEARCH_RESULTS."
    elif any(s in text for s in ("connection", "timeout", "timed out", "network", "resolve")):
        msg = "Network problem. Check your internet connection and retry."
    elif "tool_use_failed" in text or "failed_generation" in text:
        msg = "The model produced an invalid response. Please try again."
    else:
        msg = f"Unexpected error ({type(exc).__name__}). Run with verbose=True to see details."
    return ResearchError(msg)


def _extract_usage(result) -> tuple[int, int, int]:
    """Safely read (total, prompt, completion) tokens from CrewAI output."""
    usage = getattr(result, "token_usage", None)
    if not usage:
        return 0, 0, 0
    total = int(getattr(usage, "total_tokens", 0) or 0)
    prompt = int(getattr(usage, "prompt_tokens", 0) or 0)
    completion = int(getattr(usage, "completion_tokens", 0) or 0)
    if total == 0 and (prompt or completion):
        total = prompt + completion
    return total, prompt, completion


def _count_unique_urls(search_results: str) -> int:
    urls = re.findall(r"^URL:\s*(https?://\S+)", search_results, flags=re.MULTILINE)
    return len(set(urls))


def run_research_with_metrics(topic: str, on_step=None, verbose: bool = False) -> ResearchOutput:
    """Run grounded research -> verification -> report and return report + run metrics."""
    topic = (topic or "").strip()
    if not topic:
        raise ResearchError("Please enter a research topic.")
    if len(topic) > MAX_TOPIC_CHARS:
        raise ResearchError(f"Topic is too long (max {MAX_TOPIC_CHARS} characters).")

    notify = on_step or (lambda _stage: None)
    now = datetime.now()
    today, year = now.strftime("%B %d, %Y"), now.strftime("%Y")
    t0 = time.perf_counter()

    try:
        notify("Searching and reading current sources...")
        search_results = search_many([
            f"{topic} {year}",
            f"{topic} latest news {year}",
        ])[:MAX_CONTEXT_CHARS]

        sources_count = _count_unique_urls(search_results)
        if sources_count == 0:
            raise ResearchError(
                "No live web sources were retrieved. Please wait a moment and try again."
            )

        fast_llm = get_llm("GROQ_FAST_MODEL", "GROQ_MODEL")
        writer_llm = get_llm("GROQ_MODEL", "GROQ_MODEL")
        model_used = getattr(writer_llm, "model", os.getenv("GROQ_MODEL", ""))

        researcher, analyst, writer = make_agents(fast_llm, writer_llm, verbose)
        research_task, analysis_task, write_task = make_tasks(
            researcher, analyst, writer, notify
        )

        crew = Crew(
            agents=[researcher, analyst, writer],
            tasks=[research_task, analysis_task, write_task],
            process=Process.sequential,
            verbose=verbose,
        )
        result = crew.kickoff(inputs={
            "topic": topic,
            "today": today,
            "search_results": search_results,
        })
    except ResearchError:
        raise
    except Exception as exc:
        raise _friendly_error(exc) from None

    report = (getattr(result, "raw", "") or "").strip()
    if not report:
        raise ResearchError("The report came back empty. Please try again.")

    latency_ms = int((time.perf_counter() - t0) * 1000)
    total_tokens, prompt_tokens, completion_tokens = _extract_usage(result)

    return ResearchOutput(
        report=report,
        latency_ms=latency_ms,
        total_tokens=total_tokens,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        sources_count=sources_count,
        model_used=str(model_used),
    )


def run_research(topic: str, on_step=None, verbose: bool = False) -> str:
    """Backward-compatible wrapper returning only the Markdown report."""
    return run_research_with_metrics(topic, on_step=on_step, verbose=verbose).report


if __name__ == "__main__":
    try:
        out = run_research_with_metrics(
            " ".join(sys.argv[1:]),
            on_step=lambda s: print(f"[step] {s}"),
        )
        print(out.report)
        print(
            f"\n--- Metrics: {out.latency_ms/1000:.1f}s | "
            f"{out.total_tokens} total ({out.prompt_tokens} in / {out.completion_tokens} out) | "
            f"{out.sources_count} sources | {out.model_used} ---"
        )
    except ResearchError as e:
        print(f"Error: {e}")