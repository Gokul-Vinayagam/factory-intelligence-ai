import uuid
from datetime import date

import altair as alt
import pandas as pd
import streamlit as st
from pydantic import ValidationError

from app.client import call
from backend.schemas.models import IncidentInput

MACHINES = ["CNC", "Conveyor", "Press", "Compressor"]
SEVERITIES = ["low", "medium", "high", "critical"]
COLORS = ["#34d3bd", "#69a7ff", "#a69cff", "#f5b969"]


def frame():
    return pd.DataFrame(call("GET", "/incidents", params={"limit": 1000})["incidents"])


def bar(data, x, y, color=None):
    chart = (
        alt.Chart(data)
        .mark_bar(color=COLORS[0], cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
        .encode(x=alt.X(x, title=None), y=alt.Y(y, title=None), tooltip=list(data.columns))
    )
    if color:
        chart = chart.encode(color=alt.Color(color, scale=alt.Scale(range=COLORS), legend=None))
    st.altair_chart(chart.properties(height=260), use_container_width=True)


def metrics(df):
    values = [
        ("INCIDENTS IN VIEW", len(df)),
        ("MACHINE CATEGORIES", df.machine.nunique()),
        ("AVG. HISTORICAL DOWNTIME", f"{df.downtime_hours.mean():.1f} h"),
        ("HIGH + CRITICAL", int(df.severity.isin(["high", "critical"]).sum())),
    ]
    for col, (label, value) in zip(st.columns(4), values, strict=True):
        col.metric(label, value)


def overview():
    st.title("Every breakdown has a history.")
    st.write(
        "Explore maintenance patterns. Find supporting evidence. Make better-informed decisions."
    )
    df = frame()
    if df.empty:
        st.info("No incidents. Run python -m scripts.seed or log a new incident.")
        return
    metrics(df)
    a, b = st.columns([1.4, 1])
    with a:
        st.subheader("Machine breakdown distribution")
        bar(
            df.groupby("machine").size().reset_index(name="incidents"),
            "machine:N",
            "incidents:Q",
            "machine:N",
        )
    with b:
        st.subheader("Severity profile")
        counts = (
            df.groupby("severity")
            .size()
            .reindex(SEVERITIES, fill_value=0)
            .reset_index(name="incidents")
        )
        st.altair_chart(
            alt.Chart(counts)
            .mark_arc(innerRadius=70)
            .encode(
                theta="incidents:Q",
                color=alt.Color("severity:N", scale=alt.Scale(domain=SEVERITIES, range=COLORS)),
                tooltip=["severity", "incidents"],
            )
            .properties(height=260),
            use_container_width=True,
        )
    st.subheader("Latest incident records")
    st.dataframe(
        df.sort_values("date", ascending=False)[
            [
                "incident_id",
                "machine",
                "symptom",
                "severity",
                "downtime_hours",
                "date",
                "synthetic_data",
            ]
        ].head(8),
        hide_index=True,
        use_container_width=True,
    )
    st.caption("Bounded snapshot of up to 1,000 records. All supplied records are synthetic.")


def filters(prefix):
    result = {}
    a, b = st.columns(2)
    machine = a.selectbox("Machine type", ["All machines", *MACHINES], key=prefix + "machine")
    severity = b.selectbox("Severity", ["All severities", *SEVERITIES], key=prefix + "severity")
    if machine != "All machines":
        result["machine"] = machine
    if severity != "All severities":
        result["severity"] = severity
    with st.expander("Advanced filters"):
        a, b = st.columns(2)
        result["min_downtime"] = a.number_input(
            "Minimum downtime (hours)", 0.0, 8760.0, 0.0, key=prefix + "min"
        )
        result["max_downtime"] = b.number_input(
            "Maximum downtime (hours)", 0.0, 8760.0, 8760.0, key=prefix + "max"
        )
        if st.checkbox("Limit incident dates", key=prefix + "dates"):
            result["date_from"] = st.date_input(
                "From", date(2024, 1, 1), key=prefix + "start"
            ).isoformat()
            result["date_to"] = st.date_input("To", date.today(), key=prefix + "end").isoformat()
    return result


def copilot():
    st.title("AI Breakdown Copilot")
    st.write("Describe the symptom. Inspect the evidence before deciding what to investigate.")
    query = st.text_area(
        "What is happening?",
        "CNC spindle vibrates at high speed and the bearing is noisy",
        max_chars=1000,
    )
    assistance = st.checkbox(
        "Assist with common wording and abbreviations",
        value=True,
        help="Local, explicit substitutions such as ATC → tool changer. No model downloads.",
    )
    selected = filters("copilot")
    if st.button("Find supporting evidence", type="primary", use_container_width=True):
        with st.spinner("Retrieving and validating evidence…"):
            st.session_state.answer = call(
                "POST",
                "/ask",
                json={
                    "query": query,
                    "filters": selected,
                    "top_k": 5,
                    "query_assistance": assistance,
                },
            )
            st.session_state.answer_query = query
    if "answer" not in st.session_state:
        return
    answer = st.session_state.answer
    st.caption("Results for: " + st.session_state.answer_query)
    st.subheader("Evidence brief")
    if answer.get("query_adjustments"):
        st.caption("Additional wording searched: " + "; ".join(answer["query_adjustments"]))
    if not answer["matched"]:
        st.warning(answer["interpretation"])
        st.caption(answer["safety_warning"])
        return
    a, b, c = st.columns(3)
    a.metric("EVIDENCE CONFIDENCE", answer["confidence"].title())
    b.metric("CITED INCIDENTS", len(answer["citations"]))
    estimate = answer["estimated_downtime_range"]
    c.metric(
        "OBSERVED RANGE",
        f"{estimate[0]:g}–{estimate[1]:g} h" if estimate else "Insufficient evidence",
    )
    st.write(answer["interpretation"])
    st.caption(answer["uncertainty"])
    st.subheader("Possible documented causes")
    if answer.get("evidence_status") == "mixed":
        st.warning(
            "Mixed evidence: the retrieved records describe different causes. Review each group separately."
        )
    for group in answer.get("evidence_groups", []):
        st.write(f"**{group['machine']} · {group['root_cause']}**")
        st.caption(f"{group['record_count']} retrieved records · " + ", ".join(group["citations"]))
        observed = group["observed_downtime_range"]
        if observed:
            st.caption(
                f"This group's observed downtime: {observed[0]:g}–{observed[1]:g} hours (not a prediction)"
            )
    st.subheader("Source records & historical actions")
    for hit in answer["historical_incidents"]:
        r = hit["incident"]
        with st.expander(
            f"{r['incident_id']} · {r['machine']} · {r['root_cause']} · cosine {hit['similarity']:.2f}"
        ):
            st.caption(
                f"{'SYNTHETIC' if r['synthetic_data'] else 'USER-SUPPLIED / UNVERIFIED'} | {r['date']} | {r['severity']} | {r['downtime_hours']} hours"
            )
            if hit.get("match_method") == "incident_id":
                st.caption("Matched by exact incident ID; cosine is not the lookup score.")
            else:
                st.caption("Matching terms: " + ", ".join(hit.get("matched_terms", [])))
                if hit.get("match_method") == "assisted_query":
                    st.caption("Matched using additional wording: " + hit["retrieval_query"])
            st.write(r["symptom"])
            for step in r["fix_steps"]:
                st.write("• " + step)
    st.warning(answer["safety_warning"])
    st.caption(f"Provider: {answer['answer_provider']} · {answer['latency_ms']:.0f} ms")


def explorer():
    st.title("Incident Explorer")
    rows = call("GET", "/incidents", params={**filters("explorer"), "limit": 1000})["incidents"]
    df = pd.DataFrame(rows)
    text = st.text_input("Search symptoms, causes, components or incident IDs")
    if df.empty:
        st.info("No matching records.")
        return
    if text:
        df = df[
            df[["incident_id", "symptom", "root_cause", "components"]]
            .astype(str)
            .apply(lambda c: c.str.contains(text, case=False, regex=False))
            .any(axis=1)
        ]
    sort = st.selectbox("Sort by", ["date", "downtime_hours", "machine", "incident_id"])
    df = df.sort_values(sort, ascending=sort in ["machine", "incident_id"])
    st.caption(f"{len(df)} shown · bounded at 1,000 records")
    st.dataframe(
        df.drop(columns=["fix_steps", "keywords", "components", "embedding_model", "created_at"]),
        hide_index=True,
        use_container_width=True,
    )
    st.download_button(
        "Download current view as CSV", df.to_csv(index=False), "incident-view.csv", "text/csv"
    )
    if not df.empty:
        selected = st.selectbox("Inspect a source record", df.incident_id.tolist())
        st.json(next(r for r in rows if r["incident_id"] == selected))


def log_incident():
    st.title("Log New Incident")
    st.write("Record a completed maintenance observation. Saving also generates its embedding.")
    with st.form("incident"):
        a, b = st.columns(2)
        machine = a.selectbox("Machine", MACHINES)
        model = b.text_input("Machine model", max_chars=120)
        symptom = st.text_area("Observed symptom", max_chars=2000)
        cause = st.text_input("Documented root cause", max_chars=2000)
        steps = st.text_area("Historical actions (one per line)")
        a, b, c = st.columns(3)
        downtime = a.number_input("Downtime (hours)", 0.0, 8760.0, 1.0)
        severity = b.selectbox("Severity", SEVERITIES)
        observed = c.date_input("Incident date", max_value=date.today())
        components = st.text_input("Components (comma separated)")
        keywords = st.text_input("Keywords (comma separated)")
        synthetic = st.checkbox("This is a SYNTHETIC demonstration record", value=True)
        submitted = st.form_submit_button("Save incident", type="primary")
    if submitted:
        row = {
            "incident_id": "USR-" + uuid.uuid4().hex[:12],
            "machine": machine,
            "machine_model": model,
            "symptom": symptom,
            "root_cause": cause,
            "fix_steps": [s.strip() for s in steps.splitlines() if s.strip()],
            "downtime_hours": downtime,
            "severity": severity,
            "date": observed.isoformat(),
            "components": [s.strip() for s in components.split(",") if s.strip()],
            "keywords": [s.strip() for s in keywords.split(",") if s.strip()],
            "synthetic_data": synthetic,
        }
        try:
            IncidentInput.model_validate(row)
        except ValidationError as exc:
            for error in exc.errors():
                st.error(f"{'.'.join(map(str, error['loc']))}: {error['msg']}")
            return
        with st.spinner("Embedding and saving…"):
            saved = call("POST", "/incidents", json=row)
        st.success(f"Saved {saved['incident_id']}. This record is now searchable.")


def analytics():
    st.title("Maintenance Analytics")
    st.write(
        "Descriptive historical statistics; these charts do not predict future equipment failure."
    )
    df = frame()
    machine = st.selectbox("Machine segment", ["All machines", *MACHINES])
    if not df.empty and machine != "All machines":
        df = df[df.machine == machine]
    if df.empty:
        st.info("No incidents for this segment.")
        return
    metrics(df)
    a, b = st.columns(2)
    with a:
        st.subheader("Downtime by machine")
        bar(
            df.groupby("machine").downtime_hours.sum().reset_index(),
            "machine:N",
            "downtime_hours:Q",
            "machine:N",
        )
    with b:
        st.subheader("Downtime by severity")
        bar(
            df.groupby("severity").downtime_hours.mean().reset_index(),
            "severity:N",
            "downtime_hours:Q",
            "severity:N",
        )
    st.subheader("Historical downtime trend")
    df = df.copy()
    df["month"] = pd.to_datetime(df.date).dt.to_period("M").astype(str)
    trend = df.groupby("month").downtime_hours.sum().reset_index()
    st.altair_chart(
        alt.Chart(trend)
        .mark_area(color=COLORS[0], opacity=0.3, line=True)
        .encode(x="month:N", y="downtime_hours:Q", tooltip=["month", "downtime_hours"])
        .properties(height=240),
        use_container_width=True,
    )
    st.subheader("Documented root causes")
    st.dataframe(
        df.groupby("root_cause")
        .agg(incidents=("incident_id", "count"), average_downtime=("downtime_hours", "mean"))
        .round(2),
        use_container_width=True,
    )
    st.caption("Up to 1,000 records. Template frequency is not real-world prevalence.")


def health():
    st.title("System Health")
    if st.button("Refresh health", type="primary"):
        st.rerun()
    data = call("GET", "/health")
    a, b, c = st.columns(3)
    a.metric("DATABASE", data["database"]["provider"].upper())
    b.metric("CONNECTION", "Connected" if data["database"]["connected"] else "Unavailable")
    c.metric(
        "RECORDS" if data["database"]["count_exact"] else "RECORDS (AT LEAST)",
        data["database"]["count"],
    )
    st.json(data)
    if data["database"]["provider"] == "sqlite":
        st.info("Offline SQLite mode. This check does not verify a live Astra connection.")
    if data["embedding_provider"] == "hash":
        st.warning(
            "Hash embeddings are a lexical demo baseline. Select sentence-transformers and reingest into a new store for semantic search."
        )
