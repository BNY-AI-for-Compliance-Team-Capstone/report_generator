from datetime import datetime
from typing import List, Dict, Any

import streamlit as st

from app.ctr.ctr_models import CTRDraft, CTRFiledReport, new_filed_report_id
from app.ctr.ctr_validation import validate_ctr


SESSION_KEY_DRAFT = "ctr_current_draft"
SESSION_KEY_FILED = "ctr_filed_reports"
SESSION_KEY_LAST_VALIDATION = "ctr_last_validation"


def get_current_draft() -> CTRDraft:
    draft_dict = st.session_state.get(SESSION_KEY_DRAFT)
    if isinstance(draft_dict, CTRDraft):
        return draft_dict
    if isinstance(draft_dict, dict):
        # Basic reconstruction; used mainly when cloning from raw_input
        return CTRDraft(**draft_dict)
    draft = CTRDraft()
    st.session_state[SESSION_KEY_DRAFT] = draft
    return draft


def set_current_draft(draft: CTRDraft) -> None:
    st.session_state[SESSION_KEY_DRAFT] = draft


def load_filed_reports() -> List[CTRFiledReport]:
    items = st.session_state.get(SESSION_KEY_FILED, [])
    result: List[CTRFiledReport] = []
    for item in items:
        if isinstance(item, CTRFiledReport):
            result.append(item)
        elif isinstance(item, dict):
            try:
                filed_at = datetime.fromisoformat(item["filed_at"])
            except Exception:
                filed_at = datetime.utcnow()
            result.append(
                CTRFiledReport(
                    filed_report_id=item["filed_report_id"],
                    filed_at=filed_at,
                    filing_name=item.get("filing_name", ""),
                    transaction_date=item.get("transaction_date", ""),
                    cash_in_total=item.get("cash_in_total", 0.0),
                    cash_out_total=item.get("cash_out_total", 0.0),
                    is_amendment=item.get("is_amendment", False),
                    amends_report_id=item.get("amends_report_id"),
                    status_timeline=item.get("status_timeline", []),
                    raw_input=item.get("raw_input", {}),
                    normalized=item.get("normalized", {}),
                    validation_report=item.get("validation_report", {}),
                )
            )
    st.session_state[SESSION_KEY_FILED] = result
    return result


def save_filed_reports(reports: List[CTRFiledReport]) -> None:
    st.session_state[SESSION_KEY_FILED] = reports


def validate_current_draft() -> None:
    draft = get_current_draft()
    raw_input = draft.to_raw_dict()
    normalized, validation_report, ok = validate_ctr(raw_input)
    st.session_state[SESSION_KEY_LAST_VALIDATION] = {
        "raw_input": raw_input,
        "normalized": normalized,
        "validation_report": validation_report,
        "ok": ok,
    }


def get_last_validation() -> Dict[str, Any]:
    return st.session_state.get(
        SESSION_KEY_LAST_VALIDATION,
        {"raw_input": None, "normalized": None, "validation_report": None, "ok": False},
    )


def file_current_report() -> CTRFiledReport:
    last = get_last_validation()
    if not last.get("ok"):
        raise ValueError("Cannot file CTR: last validation did not pass.")

    raw_input = last["raw_input"] or {}
    normalized = last["normalized"] or {}
    validation_report = last["validation_report"] or {}

    filed_id = new_filed_report_id()
    filed_at = datetime.utcnow()
    part_ii = normalized.get("part_ii", {})
    filing_name = f"CTR {part_ii.get('business_day_date', '')} ({filed_id[:8]})"

    status_timeline = [
        {"status": "draft", "timestamp": filed_at.isoformat()},
        {"status": "validated", "timestamp": filed_at.isoformat()},
        {"status": "filed", "timestamp": filed_at.isoformat()},
    ]

    is_amendment = bool(raw_input.get("is_amendment"))
    amends_report_id = raw_input.get("amends_report_id")

    report = CTRFiledReport(
        filed_report_id=filed_id,
        filed_at=filed_at,
        filing_name=filing_name,
        transaction_date=part_ii.get("business_day_date", ""),
        cash_in_total=float(part_ii.get("cash_in_total", 0) or 0),
        cash_out_total=float(part_ii.get("cash_out_total", 0) or 0),
        is_amendment=is_amendment,
        amends_report_id=amends_report_id,
        status_timeline=status_timeline,
        raw_input=raw_input,
        normalized=normalized,
        validation_report=validation_report,
    )

    reports = load_filed_reports()
    reports.append(report)
    save_filed_reports(reports)
    return report


def start_amendment_from(report_id: str, amendment_reason: str) -> None:
    reports = load_filed_reports()
    target = next((r for r in reports if r.filed_report_id == report_id), None)
    if not target:
        return

    raw = target.raw_input.copy()
    raw["is_amendment"] = True
    raw["amends_report_id"] = report_id
    raw["amendment_reason"] = amendment_reason
    draft = CTRDraft(**raw)
    set_current_draft(draft)

