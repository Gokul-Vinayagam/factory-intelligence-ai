"""Local presentation helpers; incident content is rendered as plain text."""

import streamlit as st

COLUMN_CONFIG = {
    "incident_id": "Record ID",
    "machine": "Machine",
    "machine_model": "Model",
    "symptom": "Observed symptom",
    "root_cause": "Documented cause",
    "severity": "Severity",
    "downtime_hours": st.column_config.NumberColumn("Downtime (hours)", format="%.1f"),
    "date": "Incident date",
    "synthetic_data": st.column_config.CheckboxColumn("Demo record"),
}


def navigate(page):
    st.session_state.workspace = page


def source_caption(df):
    demo = int(df.synthetic_data.sum())
    st.caption(
        f"{len(df):,} records in view · {demo:,} demonstration · {len(df) - demo:,} user-supplied (unverified)"
    )


def safe_csv(df):
    # Spreadsheet programs may execute formulas in imported, user-controlled text.
    return df.map(
        lambda v: (
            "'" + v if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@")) else v
        )
    ).to_csv(index=False)


def evidence_brief(query, answer):
    lines = [
        "FACTORY INTELLIGENCE AI — EVIDENCE BRIEF",
        "",
        "Question: " + query,
        "",
        answer["interpretation"],
        "Provider: " + answer["answer_provider"],
        "Confidence: " + answer["confidence"],
        "",
        answer["uncertainty"],
    ]
    for hit in answer["historical_incidents"]:
        record = hit["incident"]
        lines += [
            "",
            f"[{record['incident_id']}] {record['machine']} · {record['date']}",
            "Source: "
            + (
                "SYNTHETIC demonstration"
                if record["synthetic_data"]
                else "User-supplied / unverified"
            ),
            "Symptom: " + record["symptom"],
            "Documented cause: " + record["root_cause"],
            f"Observed downtime: {record['downtime_hours']:g} hours",
            "Historical actions:",
        ]
        lines += [f"{n}. {step}" for n, step in enumerate(record["fix_steps"], 1)]
    lines += ["", answer["safety_warning"]]
    return "\n".join(lines) + "\n"


def record_details(record):
    st.subheader("Record " + record["incident_id"])
    st.caption(
        f"{record['machine']} · {record['date']} · {record['severity'].title()} severity · {record['downtime_hours']:g} hours downtime"
    )
    st.caption(
        "Demonstration record"
        if record["synthetic_data"]
        else "User-supplied record · not independently verified"
    )
    st.markdown("**Machine model**")
    st.text(record["machine_model"])
    st.markdown("**What happened**")
    st.text(record["symptom"])
    st.markdown("**Documented cause**")
    st.text(record["root_cause"])
    st.markdown("**Historical actions**")
    for n, step in enumerate(record["fix_steps"], 1):
        st.text(f"{n}. {step}")
    st.markdown("**Components**")
    st.text(", ".join(record["components"]))
    with st.expander("Record data for export or troubleshooting"):
        st.json(record)
