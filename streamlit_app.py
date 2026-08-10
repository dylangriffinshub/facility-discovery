"""Facility Discovery — Streamlit UI (agent style).

One input panel: a company domain. Press go, and the agent does the rest:
discovers official sources, extracts facilities from each content type,
classifies, excludes offices/retail/R&D, grades confidence, dedupes, and
presents a source-cited report with CSV export. No per-company setup, no
options to fiddle with.
"""

from __future__ import annotations

import os
import time

import pandas as pd
import streamlit as st

from app.engine import run_discovery
from app.models import EXCLUDED_TYPES

st.set_page_config(
    page_title="Facility Discovery", page_icon="🏭", layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
      .block-container {padding-top: 2rem; padding-bottom: 3rem; max-width: 1400px;}
      div[data-testid="stMetricValue"] {font-size: 1.35rem;}
      .pill {display:inline-block; padding:2px 9px; border-radius:11px;
             font-size:0.72rem; font-weight:600; letter-spacing:.02em;}
      .pill-high {background:#12603a; color:#8ff0bd;}
      .pill-med  {background:#5d4711; color:#ffd88a;}
      .pill-low  {background:#5c1f26; color:#ffb3bd;}
    </style>
    """, unsafe_allow_html=True,
)

st.title("Facility Discovery")
st.caption(
    "One input. Enter a company domain and the agent finds its manufacturing "
    "plants, warehouses, distribution centers, and fulfillment centers from the "
    "company's own web presence, with the source URL and evidence kept for every row."
)

# ---- single input panel ----
domain = st.text_input(
    "Company domain",
    placeholder="acme.com",
    label_visibility="collapsed",
    help="Just the domain. The agent handles the rest.",
)
go = st.button("Discover facilities", type="primary", use_container_width=True)

if go and domain.strip():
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

    bar = st.progress(0.0, text="Agent working…")
    started = time.time()

    def on_progress(done, total, label):
        bar.progress(done / max(total, 1), text=f"Agent: {done}/{total} · {label}")

    with st.spinner("Discovering official sources and extracting facilities…"):
        result = run_discovery(
            domain.strip(), company="", max_sources=12, progress=on_progress,
        )
    bar.empty()

    mode = os.getenv("LLM_PROVIDER", "heuristic")
    st.success(
        f"Done. Scanned {result['sources_scanned']} official sources in "
        f"{result['elapsed']}s, found {result['official_count']} facilities, "
        f"excluded {result['excluded_count']}, using {mode} extraction."
    )
    st.session_state.result = result
elif go and not domain.strip():
    st.error("Enter a company domain to start.")

result = st.session_state.get("result")
if not result:
    st.info("Enter a company domain above and press **Discover facilities**.")
    st.stop()

# ---- top-line metrics ----
st.subheader(f"Facilities · {result['domain']}")
meta = (f"{result['official_count']} official · "
        f"{result['excluded_count']} excluded · "
        f"{result['sources_scanned']} sources scanned · "
        f"{result['sources_failed']} failed · {result['elapsed']}s")
st.caption(meta)

m1, m2, m3, m4 = st.columns(4)
m1.metric("Official facilities", result["official_count"])
m2.metric("Excluded (office/retail/R&D)", result["excluded_count"])
m3.metric("Sources scanned", result["sources_scanned"])
m4.metric("Sources failed", result["sources_failed"])

st.divider()

# ---- results ----
tab_off, tab_exc, tab_src = st.tabs(["Official facilities", "Excluded", "Source audit"])

with tab_off:
    view = result["official"]
    ftype = st.multiselect(
        "Filter by type",
        ["Manufacturing Plant", "Warehouse", "Distribution Center",
         "Fulfillment Center", "Unknown"], default=[],
    )
    if ftype:
        view = [f for f in view if f.facility_type in ftype]
    st.caption(f"Showing {len(view)} of {len(result['official'])} official")
    for f in sorted(view, key=lambda x: {"high": 0, "medium": 1, "low": 2}[x.confidence]):
        head = (f"**{f.name}** · {f.facility_type} · "
                f"{f.city}{', ' + f.region if f.region else ''}")
        with st.expander(head, expanded=False):
            a, b, c = st.columns(3)
            a.markdown(f"**Address:** {f.address or '—'}")
            b.markdown(f"**Confidence:** {f.confidence}")
            c.markdown(
                f"<span class='pill pill-{ 'high' if f.confidence=='high' else 'med' if f.confidence=='medium' else 'low'}'>"
                f"{f.confidence}</span>", unsafe_allow_html=True,
            )
            st.markdown(f"**Source:** [{f.source_url}]({f.source_url})")
            st.caption(f"Evidence: {f.evidence}")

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

# ---- export ----
st.divider()
export = pd.DataFrame([{
    "Name": f.name, "Type": f.facility_type, "Address": f.address,
    "City": f.city, "Region": f.region, "Confidence": f.confidence,
    "Status": f.status, "Source URL": f.source_url, "Evidence": f.evidence,
} for f in result["official"]])

if not export.empty:
    st.download_button(
        "Download official facilities (CSV)",
        export.to_csv(index=False).encode(),
        file_name=f"facilities-{result['domain'].replace('/', '-')}.csv",
        mime="text/csv",
    )
else:
    st.caption("No official facilities extracted. Try a different domain.")
