"""Streamlit dashboard: eligibility triage buckets, filters, export."""

from __future__ import annotations

import os
import tempfile
from datetime import date
from io import BytesIO
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from eligibility_triage.paths import DEFAULT_DATA_DIR
from eligibility_triage.pipeline import run_pipeline
from eligibility_triage.rules import STATUS_OK, STATUS_RECHECK, STATUS_UNKNOWN

load_dotenv()

st.set_page_config(page_title="Eligibility triage", layout="wide")
st.title("Insurance eligibility triage")

DISPLAY_COLS = [
    "appointment_datetime",
    "patient_name",
    "patient_id",
    "provider_name",
    "insurance_on_file",
    "normalized_payer_name",
    "normalized_payer_code",
    "normalization_confidence",
    "triage_status",
    "triage_reason",
]

with st.sidebar:
    st.header("Settings")
    api_key = os.environ.get("OPENAI_API_KEY", "")
    if not api_key or api_key.startswith("sk-placeholder"):
        st.warning(
            "OPENAI_API_KEY is missing or still a placeholder. "
            "Deterministic + fuzzy normalization runs; LLM fallback is skipped for hard strings."
        )
    else:
        st.success("OpenAI API key loaded from environment.")

    st.checkbox("Use uploaded CSVs (advanced)", key="use_upload_csvs", value=False)
    if st.session_state.get("use_upload_csvs"):
        st.file_uploader("appointments.csv", type=["csv"], key="fu_appts")
        st.file_uploader("payer_master.csv", type=["csv"], key="fu_master")
        st.file_uploader("last_check_history.csv", type=["csv"], key="fu_hist")
        fa = st.session_state.get("fu_appts")
        fm = st.session_state.get("fu_master")
        fh = st.session_state.get("fu_hist")
        if not (fa and fm and fh):
            st.info("Upload all three CSV files, then click Run triage.")

    st.caption(f"Default data dir: `{DEFAULT_DATA_DIR}`")

    anchor_in = st.date_input("Anchor date (for 30/14-day rules)", value=date(2026, 5, 12))
    conf = st.slider("Confidence threshold (rule 5)", min_value=0.60, max_value=0.99, value=0.85, step=0.01)
    use_llm = st.checkbox("Use LLM for hard insurance strings", value=True)
    run = st.button("Run triage", type="primary")

if run:
    data_dir: Path | None = None
    if st.session_state.get("use_upload_csvs"):
        fa = st.session_state.get("fu_appts")
        fm = st.session_state.get("fu_master")
        fh = st.session_state.get("fu_hist")
        if not (fa and fm and fh):
            st.error("Upload all three CSV files when using custom uploads.")
        else:
            tmp = Path(tempfile.mkdtemp(prefix="triage_upload_"))
            tmp.joinpath("appointments.csv").write_bytes(fa.getvalue())
            tmp.joinpath("payer_master.csv").write_bytes(fm.getvalue())
            tmp.joinpath("last_check_history.csv").write_bytes(fh.getvalue())
            data_dir = tmp
    else:
        data_dir = DEFAULT_DATA_DIR

    if data_dir is not None:
        with st.spinner("Running pipeline…"):
            df, usage, anchor_used = run_pipeline(
                data_dir=data_dir,
                anchor_date=anchor_in,
                confidence_threshold=conf,
                use_llm=use_llm,
                load_env=False,
            )
        st.session_state["triage_result"] = df
        st.session_state["token_usage"] = usage
        st.session_state["anchor_used"] = anchor_used
        st.success(
            f"Done. Anchor: **{anchor_used}**. "
            f"Tokens — prompt: {usage.prompt_tokens}, completion: {usage.completion_tokens}, "
            f"total: {usage.total_tokens}"
        )

if "triage_result" in st.session_state:
    df: pd.DataFrame = st.session_state["triage_result"]
    if "token_usage" in st.session_state:
        u = st.session_state["token_usage"]
        st.caption(
            f"Last run — prompt: {u.prompt_tokens}, completion: {u.completion_tokens}, total: {u.total_tokens}"
        )

    providers = sorted(df["provider_name"].dropna().unique().tolist())
    sel_prov = st.multiselect("Filter providers", options=providers, default=providers)
    statuses = [STATUS_RECHECK, STATUS_OK, STATUS_UNKNOWN]
    sel_stat = st.multiselect("Filter triage status", options=statuses, default=statuses)

    view = df[df["provider_name"].isin(sel_prov) & df["triage_status"].isin(sel_stat)].copy()
    view = view.sort_values("appointment_datetime")

    cols = [c for c in DISPLAY_COLS if c in view.columns]

    for status, title in [
        (STATUS_RECHECK, "Re-check needed"),
        (STATUS_OK, "OK"),
        (STATUS_UNKNOWN, "Unknown"),
    ]:
        sub = view[view["triage_status"] == status]
        st.subheader(f"{title} ({len(sub)})")
        if len(sub) == 0:
            st.caption("No rows.")
        else:
            st.dataframe(sub[cols], use_container_width=True, hide_index=True)

    buf = BytesIO()
    buf.write(df.to_csv(index=False).encode("utf-8"))
    st.download_button(
        label="Download full triage CSV (UTF-8)",
        data=buf.getvalue(),
        file_name="triage_export.csv",
        mime="text/csv",
    )
else:
    st.info("Use the sidebar and click **Run triage** to load data and compute buckets.")
