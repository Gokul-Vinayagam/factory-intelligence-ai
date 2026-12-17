import uuid
from datetime import date

import altair as alt
import pandas as pd
import streamlit as st
from pydantic import ValidationError

from app.client import call
from app.components.importing import import_records
from app.components.presentation import (
    COLUMN_CONFIG,
    evidence_brief,
    navigate,
    record_details,
    safe_csv,
)
from backend.schemas.models import IncidentInput

MACHINES = ["CNC", "Conveyor", "Press", "Compressor"]
SEVERITIES = ["low", "medium", "high", "critical"]
COLORS = ["#087e77", "#487da7", "#8273a5", "#bf7934"]


def frame(limit=1000):
    return pd.DataFrame(call("GET", "/incidents", params={"limit": limit})["incidents"])


def report(machine=None):
    data = call("GET", "/analytics", params={"machine": machine} if machine else {})
    if data["available"]:
        return data
    # Keep the legacy optional adapter's bounded reporting; never label it exact.
    df = frame()
    if not df.empty and machine:
        df = df[df.machine == machine]
    if df.empty:
        return {"count": 0, "count_exact": False}
    df["month"] = pd.to_datetime(df.date).dt.to_period("M").astype(str)
    return {
        "count": len(df),
        "count_exact": False,
        "machine_types": df.machine.nunique(),
        "average_downtime": df.downtime_hours.mean(),
        "high_critical": int(df.severity.isin(["high", "critical"]).sum()),
        "synthetic": int(df.synthetic_data.sum()),
        "cause_count": df.root_cause.nunique(),
        "machines": df.groupby("machine")
        .agg(incidents=("incident_id", "count"), downtime_hours=("downtime_hours", "sum"))
        .reset_index()
        .to_dict("records"),
        "severities": df.groupby("severity")
        .agg(incidents=("incident_id", "count"), downtime_hours=("downtime_hours", "mean"))
        .reset_index()
        .to_dict("records"),
        "trend": df.groupby("month").downtime_hours.sum().reset_index().to_dict("records"),
        "causes": df.groupby("root_cause")
        .agg(incidents=("incident_id", "count"), average_downtime=("downtime_hours", "mean"))
        .reset_index()
        .sort_values(["incidents", "root_cause"], ascending=[False, True])
        .head(20)
        .to_dict("records"),
    }


def bar(data, x, y, color=None):
    chart = (
        alt.Chart(data)
        .mark_bar(color=COLORS[0], cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
        .encode(x=alt.X(x, title=None), y=alt.Y(y, title=None), tooltip=list(data.columns))
    )
    if color:
        chart = chart.encode(color=alt.Color(color, scale=alt.Scale(range=COLORS), legend=None))
    st.altair_chart(chart.properties(height=260), use_container_width=True)


def metrics(data):
    values = [
        ("Recorded incidents", data["count"]),
        ("Machine types", data["machine_types"]),
        ("Average recorded downtime", f"{data['average_downtime']:.1f} h"),
        ("High or critical severity", data["high_critical"]),
    ]
    for col, (label, value) in zip(st.columns(4), values, strict=True):
        col.metric(label, value)
    st.caption(
        f"{data['synthetic']} synthetic · {data['count'] - data['synthetic']} user-supplied / unverified. "
        + (
            "Totals cover all matching local records."
            if data["count_exact"]
            else "Legacy adapter snapshot: up to 1,000 records; totals may be incomplete."
        )
    )


def overview():
    st.title("Every breakdown has a history.")
    st.write(
        "Start with what happened before. Find a relevant record, review the evidence, or capture a new observation."
    )
    a, b, c = st.columns(3)
    a.button(
        "Investigate a fault",
        on_click=navigate,
        args=("AI Breakdown Copilot",),
        type="primary",
        use_container_width=True,
    )
    b.button(
        "Browse incident records",
        on_click=navigate,
        args=("Incident Explorer",),
        use_container_width=True,
    )
    c.button(
        "Log an observation",
        on_click=navigate,
        args=("Log New Incident",),
        use_container_width=True,
    )
    data = report()
    if not data["count"]:
        st.info(
            "No incidents yet. Choose Log an observation to start building your maintenance history."
        )
        return
    metrics(data)
    df = frame(8)
    a, b = st.columns([1.4, 1])
    with a:
        st.subheader("Machine breakdown distribution")
        bar(
            pd.DataFrame(data["machines"]),
            "machine:N",
            "incidents:Q",
            "machine:N",
        )
    with b:
        st.subheader("Severity profile")
        counts = (
            pd.DataFrame(data["severities"])
            .set_index("severity")
            .reindex(SEVERITIES, fill_value=0)
            .reset_index()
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
        column_config=COLUMN_CONFIG,
        hide_index=True,
        use_container_width=True,
    )
    st.caption("Latest eight records shown. Charts summarize the record scope stated above.")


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
    st.write(
        "Tell us what you observed. We’ll look for similar records and show the evidence behind each result."
    )
    query = st.text_area(
        "What is happening?",
        "CNC spindle vibrates at high speed and the bearing is noisy",
        max_chars=1000,
        help="Include the machine, exact alarm or symptom, and when it occurs. You can also enter a record ID.",
    )
    assistance = st.checkbox(
        "Assist with common wording and abbreviations",
        value=True,
        help="Local, explicit substitutions such as ATC → tool changer. No model downloads.",
    )
    selected = filters("copilot")
    request = {"query": query, "filters": selected, "top_k": 5, "query_assistance": assistance}
    if st.button("Find supporting evidence", type="primary", use_container_width=True):
        with st.spinner("Retrieving and validating evidence…"):
            st.session_state.answer = call(
                "POST",
                "/ask",
                json=request,
            )
            st.session_state.answer_query = query
            st.session_state.answer_request = request
    if "answer" not in st.session_state:
        return
    answer = st.session_state.answer
    if st.session_state.get("answer_request") != request:
        st.info("You changed the question or filters. Search again to update the results below.")
    st.text("Results for: " + st.session_state.answer_query)
    st.subheader("Evidence brief")
    st.download_button(
        "Save evidence brief",
        evidence_brief(st.session_state.answer_query, answer),
        "maintenance-evidence.txt",
        "text/plain",
    )
    if answer.get("query_adjustments"):
        st.caption("Additional wording searched: " + "; ".join(answer["query_adjustments"]))
    if not answer["matched"]:
        st.warning(answer["interpretation"])
        st.info(
            "Try the exact alarm, component name and operating condition. Check whether the machine and date filters are too narrow. If there is no relevant history, record the investigation after it is completed."
        )
        st.caption(answer["safety_warning"])
        return
    a, b, c = st.columns(3)
    a.metric("Evidence strength", answer["confidence"].title())
    b.metric("Supporting records", len(answer["citations"]))
    estimate = answer["estimated_downtime_range"]
    c.metric(
        "Recorded downtime range",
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
        st.text(f"{group['machine']} · {group['root_cause']}")
        st.caption(f"{group['record_count']} retrieved records · " + ", ".join(group["citations"]))
        observed = group["observed_downtime_range"]
        if observed:
            st.caption(
                f"This group's observed downtime: {observed[0]:g}–{observed[1]:g} hours (not a prediction)"
            )
    st.subheader("Source records & historical actions")
    for hit in answer["historical_incidents"]:
        r = hit["incident"]
        with st.expander(f"{r['incident_id']} · {r['machine']} · {r['date']}"):
            st.caption(
                f"{'SYNTHETIC' if r['synthetic_data'] else 'USER-SUPPLIED / UNVERIFIED'} | {r['date']} | {r['severity']} | {r['downtime_hours']} hours"
            )
            if hit.get("match_method") == "incident_id":
                st.caption("Matched by exact incident ID; cosine is not the lookup score.")
            else:
                st.caption("Matching terms: " + ", ".join(hit.get("matched_terms", [])))
                st.caption(
                    f"Search similarity: {hit['similarity']:.2f} · not a diagnosis probability"
                )
                if hit.get("match_method") == "assisted_query":
                    st.text("Matched using additional wording: " + hit["retrieval_query"])
            st.text("Documented cause: " + r["root_cause"])
            st.text(r["symptom"])
            for step in r["fix_steps"]:
                st.text("• " + step)
    st.warning(answer["safety_warning"])
    st.caption(f"Provider: {answer['answer_provider']} · {answer['latency_ms']:.0f} ms")


def explorer():
    st.title("Incident Explorer")
    st.write("Find a record, read what happened, and review the actions that were documented.")
    selected_filters = filters("explorer")
    text = st.text_input("Search symptoms, causes, components or incident IDs", max_chars=200)
    sort = st.selectbox("Sort by", ["date", "downtime_hours", "machine", "incident_id"])
    selection = (selected_filters, text, sort)
    if st.session_state.get("explorer_selection") != selection:
        st.session_state.explorer_page = 1
        st.session_state.explorer_selection = selection
    page = st.session_state.explorer_page
    result = call(
        "GET",
        "/incidents",
        params={
            **selected_filters,
            "q": text,
            "sort": sort,
            "limit": 100,
            "offset": (page - 1) * 100,
        },
    )
    rows = result["incidents"]
    df = pd.DataFrame(rows)
    if result.get("total_exact"):
        total = result["total"]
        st.caption(
            f"{len(df)} shown · {total} matching records · Page {page} of {max(1, (total + 99) // 100)}"
        )

        def move_page(delta):
            st.session_state.explorer_page += delta

        previous, following = st.columns(2)
        previous.button("Previous page", disabled=page == 1, on_click=move_page, args=(-1,))
        following.button("Next page", disabled=page * 100 >= total, on_click=move_page, args=(1,))
    else:
        rows = call("GET", "/incidents", params={**selected_filters, "limit": 1000})["incidents"]
        df = pd.DataFrame(rows)
        if not df.empty:
            if text:
                df = df[
                    df[["incident_id", "symptom", "root_cause", "components"]]
                    .astype(str)
                    .apply(lambda c: c.str.contains(text, case=False, regex=False))
                    .any(axis=1)
                ]
            df = df.sort_values(sort, ascending=sort in ["machine", "incident_id"])
        st.caption(f"{len(df)} shown · legacy adapter bounded at 1,000 records")
    if df.empty:
        st.info("No matching records. Try fewer filters or a different search term.")
        return
    st.dataframe(
        df.drop(columns=["fix_steps", "keywords", "components", "embedding_model", "created_at"]),
        hide_index=True,
        column_config=COLUMN_CONFIG,
        use_container_width=True,
    )
    st.download_button(
        "Download current view as CSV", safe_csv(df), "incident-view.csv", "text/csv"
    )
    if not df.empty:
        selected = st.selectbox("Inspect a source record", df.incident_id.tolist())
        record_details(next(r for r in rows if r["incident_id"] == selected))


def log_incident():
    st.title("Log New Incident")
    st.write(
        "Capture what happened and what was done, so the next person has a useful starting point."
    )
    st.caption(
        "For completed observations. Record documented findings; leave diagnosis to qualified personnel."
    )
    import_records()
    with st.form("incident"):
        a, b = st.columns(2)
        machine = a.selectbox("Machine", MACHINES)
        model = b.text_input("Machine model", max_chars=120, placeholder="e.g. CNC-200 / Line 2")
        symptom = st.text_area(
            "Observed symptom",
            max_chars=2000,
            placeholder="What did you see or hear? Include any alarm and operating condition.",
        )
        cause = st.text_input("Documented root cause", max_chars=2000)
        steps = st.text_area(
            "Historical actions (one per line)",
            help="Record actions actually taken, in order. Do not add unverified repair instructions.",
        )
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
                labels = {
                    "machine_model": "Machine model",
                    "symptom": "Observed symptom",
                    "root_cause": "Documented root cause",
                    "fix_steps": "Historical actions",
                    "components": "Components",
                    "keywords": "Keywords",
                }
                field = labels.get(
                    str(error["loc"][0]), str(error["loc"][0]).replace("_", " ").title()
                )
                st.error(f"{field}: {error['msg']}")
            return
        with st.spinner("Saving your record…"):
            saved = call("POST", "/incidents", json=row)
        st.success(f"Saved {saved['incident_id']}. This record is now searchable.")


def analytics():
    st.title("Maintenance Analytics")
    st.write(
        "Descriptive historical statistics; these charts do not predict future equipment failure."
    )
    machine = st.selectbox("Machine segment", ["All machines", *MACHINES])
    data = report(None if machine == "All machines" else machine)
    if not data["count"]:
        st.info("No incidents for this segment.")
        return
    metrics(data)
    a, b = st.columns(2)
    with a:
        st.subheader("Downtime by machine")
        bar(pd.DataFrame(data["machines"]), "machine:N", "downtime_hours:Q", "machine:N")
    with b:
        st.subheader("Average downtime by severity")
        bar(pd.DataFrame(data["severities"]), "severity:N", "downtime_hours:Q", "severity:N")
    st.subheader("Historical downtime trend")
    st.altair_chart(
        alt.Chart(pd.DataFrame(data["trend"]))
        .mark_area(color=COLORS[0], opacity=0.3, line=True)
        .encode(x="month:N", y="downtime_hours:Q", tooltip=["month", "downtime_hours"])
        .properties(height=240),
        use_container_width=True,
    )
    st.subheader("Documented root causes")
    st.dataframe(pd.DataFrame(data["causes"]).round(2), hide_index=True, use_container_width=True)
    st.caption(
        f"Top {len(data['causes'])} of {data['cause_count']} documented causes by record count. Template frequency is not real-world prevalence."
    )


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
    st.caption("Check local services and find data recovery instructions.")
    with st.expander("Technical details"):
        st.json(data)
    if data["database"]["provider"] == "sqlite":
        st.info("Offline SQLite mode. Incident records are stored in the local database.")
        with st.expander("Back up and recover your records"):
            st.write(
                "Create a verified local snapshot before an upgrade. Restore into a new file so the current database remains intact."
            )
            st.code(
                "python -m scripts.backup create --output backups/maintenance.db\npython -m scripts.backup verify backups/maintenance.db\npython -m scripts.backup restore backups/maintenance.db --output runtime/recovered.db",
                language="bash",
            )
            st.caption(
                "Stop the app before switching SQLITE_PATH to the recovered file. Protect backups as carefully as the original records. See docs/DEPLOYMENT.md for Docker and recovery steps."
            )
    if data["embedding_provider"] == "hash":
        st.caption(
            "Search uses local word similarity and explicit wording assistance. No model download is needed. Semantic search requires separately prepared local MiniLM weights."
        )
