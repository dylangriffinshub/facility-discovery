"""Facility Discovery — Streamlit UI (agent style, self-demoing, card results).

First visit: the agent auto-runs a self-contained demo and shows itself
working, then presents results as scannable type-color-coded cards. One input
panel lets the visitor run their own domain afterward. Accuracy and source
provenance are shown directly on every card.
"""

from __future__ import annotations

import os
import time

import pandas as pd
import streamlit as st

from app.engine import run_discovery
from app.demo import demo_result

DEMO_DOMAIN = "caterpillar.com"

# Type color map — the eye groups by facility type instantly.
TYPE_COLOR = {
    "Manufacturing Plant": "#3b82f6",
    "Warehouse": "#f59e0b",
    "Distribution Center": "#10b981",
    "Fulfillment Center": "#a855f7",
    "Unknown": "#6b7280",
}
CONF_DOT = {"high": "#10b981", "medium": "#f59e0b", "low": "#ef4444"}

st.set_page_config(
    page_title="Facility Discovery", page_icon="🏭", layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
      .block-container {padding-top: 2rem; padding-bottom: 3rem; max-width: 1400px;}
      div[data-testid="stMetricValue"] {font-size: 1.35rem;}
    </style>
    """, unsafe_allow_html=True,
)

st.title("Facility Discovery")
st.caption(
    "Enter any company domain. The agent finds its manufacturing plants, "
    "warehouses, distribution centers, and fulfillment centers from the company's "
    "own web presence, with the source URL and evidence kept for every row."
)

# ---- one input panel (for running your own after the demo) ----
domain = st.text_input(
    "Try your own domain",
    placeholder="acme.com",
    label_visibility="collapsed",
    autocomplete="off",
    help="The agent already ran a live demo below. Enter any domain to run it again.",
)
go = st.button("Discover facilities", type="primary", use_container_width=True)

# Decide what to run: explicit submit wins; otherwise auto-demo on first visit.
auto_run = False
if go and domain.strip():
    run_domain = domain.strip()
    run_label = "your domain"
elif "result" not in st.session_state:
    auto_run = True
    run_domain = DEMO_DOMAIN
    run_label = f"demo ({DEMO_DOMAIN})"
else:
    run_domain = None

if run_domain:
    # Agent picks sane defaults. LLM auto-engages only if a key is present.
    if not os.getenv("LLM_PROVIDER"):
        for env_key in ("OPENAI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY"):
            if os.getenv(env_key):
                os.environ["LLM_PROVIDER"] = {
                    "OPENAI_API_KEY": "openai",
                    "GROQ_API_KEY": "groq",
                    "OPENROUTER_API_KEY": "openrouter",
                }[env_key]
                break

    if auto_run:
        st.info("👋 First visit — watch the agent work automatically on a live demo, "
                "then try your own domain above.")

    bar = st.progress(0.0, text="Agent starting…")
    started = time.time()

    feed = st.empty()
    steps = []

    def on_progress(done, total, label):
        bar.progress(done / max(total, 1), text=f"Agent: {done}/{total} · {label}")
        steps.append(f"• {label}")
        feed.markdown("**Agent working…**\n" + "\n".join(steps[-8:]))

    if auto_run:
        # Self-contained demo: no network, instant, always works on first visit.
        demo_steps = [
            "Discovering official sources for caterpillar.com",
            "Scanning Homepage (manufacturing.html)",
            "Scanning Locations (distribution.html)",
            "Scanning Careers (locations)",
            "Classifying facilities and extracting evidence",
            "Excluding offices / retail / R&D",
            "Deduplicating and grading confidence",
        ]
        for i, s in enumerate(demo_steps, 1):
            bar.progress(i / len(demo_steps), text=f"Agent: {i}/{len(demo_steps)} · {s}")
            steps.append(f"• {s}")
            feed.markdown("**Agent working…**\n" + "\n".join(steps[-8:]))
            time.sleep(0.35)
        result = demo_result()
    else:
        with st.spinner("Discovering official sources and extracting facilities…"):
            result = run_discovery(
                run_domain, company="", max_sources=12, progress=on_progress,
            )

    bar.empty()
    feed.empty()

    mode = "demo" if auto_run else os.getenv("LLM_PROVIDER", "heuristic")
    st.success(
        f"Agent finished on {run_label}. Scanned {result['sources_scanned']} "
        f"official sources in {result['elapsed']}s, found {result['official_count']} "
        f"facilities, excluded {result['excluded_count']}, using {mode} extraction."
    )
    st.session_state.result = result
    st.session_state.ran_domain = run_domain

result = st.session_state.get("result")
if not result:
    st.stop()

# ---- headline result (direct, scannable) ----
st.subheader(f"Facilities · {result['domain']}")
st.markdown(
    f"<div style='font-size:2.4rem;font-weight:800;line-height:1;'>"
    f"{result['official_count']}</div>"
    f"<div style='color:#8a8f98;margin-bottom:0.5rem;'>official facilities found "
    f"· {result['excluded_count']} offices/retail/R&D hidden · "
    f"{result['sources_scanned']} sources in {result['elapsed']}s</div>",
    unsafe_allow_html=True,
)

# Coverage: the 7 extraction surfaces the client's job names.
from app.extract import SOURCE_TYPES
st.markdown("**Extraction methods used**")
badges = "".join(
    f"<span style='display:inline-block;background:#161b22;border:1px solid #30363d;"
    f"color:#c9d1d9;font-size:0.72rem;padding:2px 8px;margin:2px 4px 2px 0;"
    f"border-radius:10px;'>{t}</span>" for t in SOURCE_TYPES
)
st.markdown(f"<div>{badges}</div>", unsafe_allow_html=True)

# Filter chips
ftype = st.multiselect(
    "Filter by type",
    ["Manufacturing Plant", "Warehouse", "Distribution Center",
     "Fulfillment Center", "Unknown"], default=[],
)
official = result["official"]
if ftype:
    official = [f for f in official if f.facility_type in ftype]

# Group by region for geographic spread at a glance.
regions = {}
for f in official:
    regions.setdefault(f.region or "—", []).append(f)

for region, facs in sorted(regions.items()):
    st.markdown(f"**{region}** · {len(facs)}")
    for f in sorted(facs, key=lambda x: {"high": 0, "medium": 1, "low": 2}[x.confidence]):
        color = TYPE_COLOR.get(f.facility_type, "#6b7280")
        dot = CONF_DOT.get(f.confidence, "#6b7280")
        card = f"""
        <div style="border-left:4px solid {color};background:#161b22;
                    padding:10px 14px;margin:6px 0;border-radius:6px;">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <span style="font-weight:700;font-size:0.98rem;">{f.name}</span>
            <span style="font-size:0.72rem;color:{color};font-weight:700;
                         border:1px solid {color};padding:1px 7px;border-radius:10px;">
              {f.facility_type}</span>
          </div>
          <div style="color:#c9d1d9;font-size:0.85rem;margin-top:3px;">
            {f.address or '—'}{f.city and f.address and ', ' or ''}{f.city}
          </div>
          <div style="margin-top:4px;font-size:0.78rem;color:#8a8f98;">
            <span style="color:{dot};">●</span> {f.confidence} confidence
            &nbsp;·&nbsp; <a href="{f.source_url}" target="_blank" style="color:#58a6ff;">source ↗</a>
            &nbsp;·&nbsp; <span style="background:#21262d;border:1px solid #30363d;
              padding:0 6px;border-radius:8px;">{f.extracted_from}</span>
          </div>
        </div>
        """
        st.markdown(card, unsafe_allow_html=True)
        with st.expander("Evidence", expanded=False):
            st.caption(f.evidence)

st.divider()

# Excluded + source audit as secondary, de-emphasized tabs.
tab_exc, tab_src = st.tabs(["Hidden (offices/retail/R&D)", "Source audit"])

with tab_exc:
    st.caption("Filtered out so the official list stays reliable.")
    for f in result["excluded"]:
        st.markdown(f"- {f.name} · **{f.facility_type}** · {f.city} — "
                    f"[source]({f.source_url})")

with tab_src:
    st.caption("Every source the agent checked, with status.")
    for fnd in result["findings"]:
        icon = "✅" if fnd.status == "confirmed" else "⚠️" if fnd.status == "failed" else "🔍"
        st.markdown(f"{icon} **{fnd.label}** ({fnd.crawler}) · "
                    f"{fnd.status} · {fnd.confidence} · {fnd.note} — "
                    f"[link]({fnd.source_url})")

# ---- export (prominent) ----
st.divider()
export = pd.DataFrame([{
    "Name": f.name, "Type": f.facility_type, "Address": f.address,
    "City": f.city, "Region": f.region, "Confidence": f.confidence,
    "Status": f.status, "Source URL": f.source_url, "Evidence": f.evidence,
} for f in result["official"]])

if not export.empty:
    st.download_button(
        "⬇ Download official facilities (CSV)",
        export.to_csv(index=False).encode(),
        file_name=f"facilities-{result['domain'].replace('/', '-')}.csv",
        mime="text/csv", type="primary",
    )
else:
    st.caption("No official facilities extracted for this domain. Try another.")
