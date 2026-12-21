"""Streamlit frontend for the AI Research Agent."""
import re

import streamlit as st

from agents import ResearchError, run_research_with_metrics
from db import (
    DatabaseError,
    create_user,
    delete_report,
    get_user_reports,
    init_db,
    save_report,
    verify_user,
)

STEPS = ["Researcher", "Fact-Checker & Analyst", "Report Writer"]
EXAMPLES = [
    "Impact of AI on healthcare",
    "Electric vehicle adoption in India",
    "Retrieval-Augmented Generation trends",
]
MAX_GUEST_QUERIES = 3

st.set_page_config(page_title="AI Research Agent By Vivek", page_icon="🔎", layout="wide")

st.markdown(
    """
    <style>
    .block-container {padding-top: 2rem; max-width: 1000px;}
    .step {padding: .55rem .9rem; border-radius: .5rem; margin-bottom: .4rem;
           border: 1px solid rgba(128,128,128,.35);}
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------- Database setup ----------
try:
    init_db()
    db_ready = True
except DatabaseError as e:
    db_ready = False
    st.error(str(e))
    st.stop()

# ---------- Session state ----------
st.session_state.setdefault("guest_queries", 0)
st.session_state.setdefault("topic_input", "")
is_logged_in = "user_id" in st.session_state


# ---------- Login / sign-up popup ----------
@st.dialog("Log in or create an account")
def login_dialog(reason: str = ""):
    if reason:
        st.info(reason)
    else:
        st.write("Log in to unlock unlimited research and save your report history.")

    tab_login, tab_signup = st.tabs(["Log in", "Sign up"])

    with tab_login:
        with st.form("login_form"):
            u = st.text_input("Username", key="login_user", max_chars=50)
            p = st.text_input("Password", type="password", key="login_pass")
            if st.form_submit_button("Log in", type="primary"):
                try:
                    uid = verify_user(u.strip().lower(), p)
                except DatabaseError as e:
                    st.error(str(e))
                    uid = None
                if uid:
                    st.session_state.user_id = uid
                    st.session_state.username = u.strip().lower()
                    st.rerun()
                elif u and p:
                    st.error("Incorrect username or password.")

    with tab_signup:
        with st.form("signup_form"):
            u = st.text_input(
                "Choose a username",
                key="signup_user",
                max_chars=50,
                help="Letters, numbers, and underscores, 3-50 characters.",
            )
            p = st.text_input(
                "Choose a password",
                type="password",
                key="signup_pass",
                help="At least 8 characters.",
            )
            p2 = st.text_input("Confirm password", type="password", key="signup_pass2")
            if st.form_submit_button("Create account"):
                name = u.strip().lower()
                if not re.fullmatch(r"[a-z0-9_]{3,50}", name):
                    st.error("Username must be 3-50 characters: letters, numbers, or underscores.")
                elif len(p) < 8:
                    st.error("Password must be at least 8 characters.")
                elif p != p2:
                    st.error("Passwords do not match.")
                else:
                    try:
                        new_user_id = create_user(name, p)
                        st.session_state.user_id = new_user_id
                        st.session_state.username = name
                        st.rerun()
                    except DatabaseError as e:
                        st.error(str(e))


# ---------- Sidebar ----------
with st.sidebar:
    st.header("Account")
    if is_logged_in:
        st.write(f"Logged in as **{st.session_state.username}**")
        if st.button("Log out"):
            for key in ["user_id", "username", "report", "report_topic", "report_metrics"]:
                st.session_state.pop(key, None)
            st.rerun()
    else:
        left = max(0, MAX_GUEST_QUERIES - st.session_state.guest_queries)
        st.write(f"Guest mode · **{left} / {MAX_GUEST_QUERIES}** free queries left")
        if st.button("Log in / Sign up", type="primary", use_container_width=True):
            login_dialog()

    st.divider()
    st.header("About")
    st.write(
        "A multi-agent system built with **CrewAI** and **Groq**. "
        "Three specialised agents retrieve, fact-check, and write structured reports."
    )
    st.subheader("Agents")
    st.markdown(
        "1. **Researcher**: searches the web and extracts page text\n"
        "2. **Fact-Checker & Analyst**: verifies claims against raw sources\n"
        "3. **Report Writer**: writes the final cited report"
    )
    st.caption(
        "Reports are AI-generated from retrieved web sources. "
        "Verify critical claims using the listed links."
    )

# ---------- Main UI ----------
st.title("🔎 AI Research Agent By Vivek")
st.write(
    "Enter a topic and three specialised AI agents will research it, "
    "verify claims against sources, and write a structured report."
)

EXAMPLES_COLS = st.columns(len(EXAMPLES))
for col, ex in zip(EXAMPLES_COLS, EXAMPLES):
    if col.button(ex, use_container_width=True):
        st.session_state.topic_input = ex

topic = st.text_input(
    "Research topic",
    key="topic_input",
    placeholder="e.g. Future of renewable energy in India",
    max_chars=200,
)
run = st.button("Run research", type="primary")


def render_steps(box, done, status_text="", failed=False):
    lines = []
    current = next((s for s in STEPS if s not in done), None)
    for name in STEPS:
        if name in done:
            icon, state = "✅", "done"
        elif not failed and name == current:
            icon, state = "⏳", status_text or "working..."
        else:
            icon, state = "⚪", "waiting"
        lines.append(f'<div class="step">{icon} <b>{name}</b>: {state}</div>')
    box.markdown("".join(lines), unsafe_allow_html=True)


def render_metrics(metrics: dict):
    latency_s = (metrics.get("latency_ms") or 0) / 1000
    total_tokens = metrics.get("total_tokens") or 0
    sources_count = metrics.get("sources_count") or 0
    model_used = (metrics.get("model_used") or "").replace("groq/", "") or "n/a"

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Latency", f"{latency_s:.1f}s")
    c2.metric("Tokens", f"{total_tokens:,}")
    c3.metric("Sources", str(sources_count))
    c4.metric("Model", model_used[:22])


if run:
    if not is_logged_in and st.session_state.guest_queries >= MAX_GUEST_QUERIES:
        login_dialog("You've used all 3 free guest queries. Log in or sign up to continue.")
    elif not topic.strip():
        st.warning("Please enter a research topic.")
    else:
        st.session_state.pop("report", None)
        st.session_state.pop("report_metrics", None)
        done = set()
        box = st.empty()
        render_steps(box, done, "starting...")

        def on_step(msg: str):
            low = msg.lower()
            if "cross-checking" in low or "verifying" in low:
                done.add(STEPS[0])
            elif "writing" in low:
                done.update(STEPS[:2])
            render_steps(box, done, msg)

        try:
            with st.spinner("Agents are working..."):
                output = run_research_with_metrics(topic, on_step=on_step)
            render_steps(box, set(STEPS))

            metrics = {
                "latency_ms": output.latency_ms,
                "total_tokens": output.total_tokens,
                "prompt_tokens": output.prompt_tokens,
                "completion_tokens": output.completion_tokens,
                "sources_count": output.sources_count,
                "model_used": output.model_used,
            }
            st.session_state.report = output.report
            st.session_state.report_topic = topic.strip()
            st.session_state.report_metrics = metrics

            if is_logged_in:
                try:
                    save_report(
                        st.session_state.user_id,
                        topic.strip(),
                        output.report,
                        **metrics,
                    )
                    st.toast("Report saved to your history.")
                except Exception:
                    st.warning("The report was generated but could not be saved.")
            else:
                st.session_state.guest_queries += 1
                left = max(0, MAX_GUEST_QUERIES - st.session_state.guest_queries)
                if left > 0:
                    st.toast(f"{left} free guest {'query' if left == 1 else 'queries'} remaining.")
                else:
                    st.info(
                        "You've used all 3 free guest queries. "
                        "Log in or sign up to keep researching and save your history."
                    )
        except ResearchError as e:
            render_steps(box, done, failed=True)
            st.error(str(e))
        except Exception as e:
            render_steps(box, done, failed=True)
            st.error(f"Something went wrong ({type(e).__name__}). Please try again.")

if st.session_state.get("report"):
    st.divider()
    st.subheader("Research report")
    if st.session_state.get("report_metrics"):
        render_metrics(st.session_state.report_metrics)
    st.markdown(st.session_state.report)
    slug = re.sub(
        r"[^a-z0-9]+", "_", st.session_state.get("report_topic", "report").lower()
    ).strip("_")
    st.download_button(
        "Download report (.md)",
        data=st.session_state.report,
        file_name=f"{slug[:50] or 'report'}.md",
        mime="text/markdown",
    )

# ---------- Past reports ----------
with st.sidebar:
    st.divider()
    st.subheader("Your past reports")
    if not is_logged_in:
        st.caption("Log in to save, search, and revisit your past reports.")
    else:
        user_id = st.session_state.user_id
        history_search = st.text_input(
            "Search history",
            key="history_search",
            placeholder="Filter by topic...",
            label_visibility="collapsed",
        )
        try:
            history = get_user_reports(user_id, search=history_search)
        except Exception:
            history = []
            st.error("Could not load your history.")

        if not history:
            st.caption("No matching reports." if history_search.strip() else "No reports yet.")

        for row in history:
            with st.expander(row["topic"][:60]):
                st.markdown(row["report"])
                lat_s = (row.get("latency_ms") or 0) / 1000
                tok = row.get("total_tokens") or 0
                src = row.get("sources_count") or 0
                meta = f"{row['created_at']:%d %b %Y, %H:%M}"
                if lat_s or tok or src:
                    meta += f" · {lat_s:.1f}s · {tok:,} tok · {src} src"
                st.caption(meta)
                if st.button("Delete report", key=f"del_{row['id']}", use_container_width=True):
                    try:
                        delete_report(row["id"], user_id)
                        st.toast("Report deleted.")
                        st.rerun()
                    except Exception:
                        st.error("Could not delete report.")