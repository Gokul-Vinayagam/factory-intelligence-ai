"""Preview-first local import workflow."""

import hashlib
from pathlib import Path

import pandas as pd
import streamlit as st
from pydantic import ValidationError

from app.client import call
from app.components.presentation import COLUMN_CONFIG
from ingestion.files import csv_template, parse_import


def import_records():
    with st.expander("Import existing records"):
        st.write(
            "Bring in a small batch of your maintenance history. Preview first; nothing is saved until you confirm."
        )
        st.caption(
            "Up to 250 records / 2 MiB. Use only records you are authorized to store. Back up your database before a large import."
        )
        st.download_button(
            "Download CSV template", csv_template(), "incident-import-template.csv", "text/csv"
        )
        upload = st.file_uploader(
            "Choose a CSV or JSON file", type=["csv", "json"], key="incident_import"
        )
        if upload is None:
            return
        content = upload.getvalue()
        digest = hashlib.sha256(content).hexdigest()
        try:
            request = parse_import(content, Path(upload.name).suffix)
        except ValidationError as exc:
            st.error("Some records need attention. Nothing has been saved.")
            for error in exc.errors(include_input=False, include_context=False, include_url=False)[
                :5
            ]:
                st.text(f"{' / '.join(map(str, error['loc']))}: {error['msg']}")
            return
        except ValueError:
            st.error(
                "Could not read this file. Use the CSV template or a UTF-8 JSON array, include every required field, and stay within 250 records / 2 MiB."
            )
            return
        if st.button("Preview import", key="preview_import"):
            result = call("POST", "/incidents/import", json=request.model_dump(mode="json"))
            st.session_state.import_preview = {"digest": digest, "result": result}
        preview = st.session_state.get("import_preview")
        if not preview or preview["digest"] != digest:
            st.info("Preview this file to check for conflicts before importing.")
            return
        result = preview["result"]
        if not result["ready"]:
            st.error(
                "Duplicate IDs or incident content found. No records were added. Resolve these conflicts and preview again."
            )
            st.text(", ".join(result["conflicting_ids"]))
            return
        st.success(f"Ready to import {len(request.incidents)} record(s).")
        rows = [i.model_dump(mode="json") for i in request.incidents]
        st.dataframe(
            pd.DataFrame(rows)[["incident_id", "machine", "symptom", "date", "synthetic_data"]],
            column_config=COLUMN_CONFIG,
            hide_index=True,
            use_container_width=True,
        )
        demo = sum(i.synthetic_data for i in request.incidents)
        st.caption(
            f"{demo} demonstration records · {len(rows) - demo} user-supplied, unverified records"
        )
        confirmed = st.checkbox(
            "I reviewed the records and their source labels", key="confirm_import_" + digest
        )
        if st.button("Import reviewed records", disabled=not confirmed, type="primary"):
            result = call(
                "POST",
                "/incidents/import",
                json=request.model_copy(update={"dry_run": False}).model_dump(mode="json"),
            )
            st.session_state.pop("import_preview", None)
            st.success(f"Imported {result['inserted']} record(s). They are now searchable.")
