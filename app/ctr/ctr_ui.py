import io
import json
import zipfile
from typing import List

import streamlit as st

from app.ctr.ctr_models import CTRPerson, CTRDraft
from app.ctr.ctr_storage import (
    get_current_draft,
    set_current_draft,
    validate_current_draft,
    get_last_validation,
    file_current_report,
    load_filed_reports,
    start_amendment_from,
)


def _ensure_person_count(draft: CTRDraft, count: int) -> CTRDraft:
    persons: List[CTRPerson] = list(draft.persons)
    if count < 1:
        count = 1
    if len(persons) < count:
        for _ in range(count - len(persons)):
            persons.append(CTRPerson())
    elif len(persons) > count:
        persons = persons[:count]
    draft.persons = persons
    return draft


def render_ctr_new_filing_page() -> None:
    st.title("CTR – New Filing")
    draft = get_current_draft()

    # Header section
    st.subheader("Header")
    col1, col2, col3 = st.columns(3)
    with col1:
        draft.header.correct_amend_prior = st.checkbox(
            "Correct / Amend prior report",
            value=draft.header.correct_amend_prior or draft.is_amendment,
        )
    with col2:
        draft.header.multiple_persons = st.checkbox(
            "Multiple persons", value=draft.header.multiple_persons
        )
    with col3:
        draft.header.multiple_transactions = st.checkbox(
            "Multiple transactions", value=draft.header.multiple_transactions
        )

    # Part I – Persons involved
    st.subheader("Part I — Person(s) Involved")
    person_count = st.number_input(
        "Number of persons", min_value=1, max_value=10, value=len(draft.persons)
    )
    draft = _ensure_person_count(draft, int(person_count))

    role_options = {
        "Person conducting transaction on own behalf": "on_own_behalf",
        "Person conducting transaction for another": "conducting_for_another",
        "Person on whose behalf transaction was conducted": "on_whose_behalf",
    }
    person_type_options = {"Individual": "individual", "Entity": "entity"}

    for idx, person in enumerate(draft.persons):
        st.markdown(f"**Person {idx + 1}**")
        with st.expander(f"Person {idx + 1} details", expanded=True):
            col_role, col_type = st.columns(2)
            with col_role:
                role_label = {
                    v: k for k, v in role_options.items()
                }.get(person.role, "Person conducting transaction on own behalf")
                role_choice = st.selectbox(
                    "Role",
                    list(role_options.keys()),
                    index=list(role_options.keys()).index(role_label),
                    key=f"ctr_role_{idx}",
                )
                person.role = role_options[role_choice]
            with col_type:
                type_label = {
                    v: k for k, v in person_type_options.items()
                }.get(person.person_type, "Individual")
                type_choice = st.selectbox(
                    "Person type",
                    list(person_type_options.keys()),
                    index=list(person_type_options.keys()).index(type_label),
                    key=f"ctr_type_{idx}",
                )
                person.person_type = person_type_options[type_choice]

            col_name1, col_name2, col_name3 = st.columns(3)
            with col_name1:
                person.last_or_entity_name = st.text_input(
                    "Last / Entity name",
                    value=person.last_or_entity_name,
                    key=f"ctr_last_{idx}",
                )
            with col_name2:
                person.first_name = st.text_input(
                    "First name", value=person.first_name, key=f"ctr_first_{idx}"
                )
            with col_name3:
                person.middle_name = st.text_input(
                    "Middle name", value=person.middle_name, key=f"ctr_middle_{idx}"
                )

            person.dba_name = st.text_input(
                "DBA (optional)", value=person.dba_name, key=f"ctr_dba_{idx}"
            )

            col_id1, col_id2 = st.columns(2)
            with col_id1:
                id_type = st.selectbox(
                    "Identifier type",
                    ["SSN", "EIN", "Unknown"],
                    index={"ssn": 0, "ein": 1, "unknown": 2}.get(
                        person.identifier_type, 2
                    ),
                    key=f"ctr_id_type_{idx}",
                )
                person.identifier_type = {
                    "SSN": "ssn",
                    "EIN": "ein",
                    "Unknown": "unknown",
                }[id_type]
            with col_id2:
                person.identifier_value = st.text_input(
                    "Identifier value",
                    value=person.identifier_value,
                    key=f"ctr_id_val_{idx}",
                )

            st.markdown("**Address**")
            col_a1, col_a2 = st.columns(2)
            with col_a1:
                person.address_street = st.text_input(
                    "Street",
                    value=person.address_street,
                    key=f"ctr_addr_street_{idx}",
                )
                person.address_city = st.text_input(
                    "City", value=person.address_city, key=f"ctr_addr_city_{idx}"
                )
                person.address_state = st.text_input(
                    "State", value=person.address_state, key=f"ctr_addr_state_{idx}"
                )
            with col_a2:
                person.address_zip = st.text_input(
                    "ZIP", value=person.address_zip, key=f"ctr_addr_zip_{idx}"
                )
                person.address_country = st.text_input(
                    "Country",
                    value=person.address_country,
                    key=f"ctr_addr_country_{idx}",
                )

            if person.person_type == "individual":
                col_dob, col_occ = st.columns(2)
                with col_dob:
                    person.date_of_birth = st.text_input(
                        "Date of birth (YYYY-MM-DD)",
                        value=person.date_of_birth,
                        key=f"ctr_dob_{idx}",
                    )
                with col_occ:
                    person.occupation_business = st.text_input(
                        "Occupation / business type",
                        value=person.occupation_business,
                        key=f"ctr_occ_{idx}",
                    )
            else:
                person.occupation_business = st.text_input(
                    "Business type",
                    value=person.occupation_business,
                    key=f"ctr_occ_ent_{idx}",
                )

            col_idm, col_idunk = st.columns(2)
            with col_idm:
                person.identification_method = st.text_input(
                    "Form of identification",
                    value=person.identification_method,
                    key=f"ctr_id_method_{idx}",
                )
            with col_idunk:
                person.is_identification_unknown = st.checkbox(
                    "Identification unknown",
                    value=person.is_identification_unknown,
                    key=f"ctr_id_unknown_{idx}",
                )

            person.account_numbers = [
                x.strip()
                for x in st.text_area(
                    "Account number(s) affected (one per line)",
                    value="\n".join(person.account_numbers),
                    key=f"ctr_accounts_{idx}",
                ).splitlines()
                if x.strip()
            ]

            col_amt1, col_amt2, col_mt = st.columns(3)
            with col_amt1:
                person.cash_in_amount = st.number_input(
                    "Cash in amount (optional)",
                    value=person.cash_in_amount or 0.0,
                    min_value=0.0,
                    step=100.0,
                    key=f"ctr_cash_in_person_{idx}",
                )
            with col_amt2:
                person.cash_out_amount = st.number_input(
                    "Cash out amount (optional)",
                    value=person.cash_out_amount or 0.0,
                    min_value=0.0,
                    step=100.0,
                    key=f"ctr_cash_out_person_{idx}",
                )
            with col_mt:
                person.is_multiple_transactions_for_person = st.checkbox(
                    "Multiple transactions for this person",
                    value=person.is_multiple_transactions_for_person,
                    key=f"ctr_multi_person_{idx}",
                )

    # Part II – Transactions
    st.subheader("Part II — Amount and Type of Transaction(s)")
    col_dt, col_in, col_out = st.columns(3)
    with col_dt:
        draft.part_ii.business_day_date = st.text_input(
            "Business day date (YYYY-MM-DD)",
            value=draft.part_ii.business_day_date,
        )
    with col_in:
        draft.part_ii.cash_in_total = st.number_input(
            "Total cash in",
            value=draft.part_ii.cash_in_total or 0.0,
            min_value=0.0,
            step=100.0,
        )
    with col_out:
        draft.part_ii.cash_out_total = st.number_input(
            "Total cash out",
            value=draft.part_ii.cash_out_total or 0.0,
            min_value=0.0,
            step=100.0,
        )

    st.markdown("**Transaction types**")
    col_t1, col_t2, col_t3, col_t4, col_t5 = st.columns(5)
    with col_t1:
        draft.part_ii.tx_deposit = st.checkbox(
            "Deposit", value=draft.part_ii.tx_deposit
        )
    with col_t2:
        draft.part_ii.tx_withdrawal = st.checkbox(
            "Withdrawal", value=draft.part_ii.tx_withdrawal
        )
    with col_t3:
        draft.part_ii.tx_exchange = st.checkbox(
            "Currency exchange", value=draft.part_ii.tx_exchange
        )
    with col_t4:
        draft.part_ii.tx_wire = st.checkbox(
            "Wire transfer", value=draft.part_ii.tx_wire
        )
    with col_t5:
        draft.part_ii.tx_monetary_instruments = st.checkbox(
            "Monetary instruments", value=draft.part_ii.tx_monetary_instruments
        )

    st.markdown("**Foreign currency (optional)**")
    col_fc1, col_fc2 = st.columns(2)
    with col_fc1:
        draft.part_ii.foreign_currency_amount = st.number_input(
            "Foreign currency amount",
            value=draft.part_ii.foreign_currency_amount or 0.0,
            min_value=0.0,
            step=100.0,
        )
    with col_fc2:
        draft.part_ii.foreign_currency_country = st.text_input(
            "Country of foreign currency",
            value=draft.part_ii.foreign_currency_country,
        )

    # Part III – Financial institution
    st.subheader("Part III — Financial Institution Where Transaction Occurred")
    draft.part_iii.institution_name = st.text_input(
        "Institution name", value=draft.part_iii.institution_name
    )

    st.markdown("**Branch / location address**")
    col_b1, col_b2 = st.columns(2)
    with col_b1:
        draft.part_iii.branch_address_street = st.text_input(
            "Street",
            value=draft.part_iii.branch_address_street,
        )
        draft.part_iii.branch_address_city = st.text_input(
            "City",
            value=draft.part_iii.branch_address_city,
        )
        draft.part_iii.branch_address_state = st.text_input(
            "State",
            value=draft.part_iii.branch_address_state,
        )
    with col_b2:
        draft.part_iii.branch_address_zip = st.text_input(
            "ZIP", value=draft.part_iii.branch_address_zip
        )
        draft.part_iii.branch_address_country = st.text_input(
            "Country",
            value=draft.part_iii.branch_address_country,
        )

    col_ein, col_routing, col_reg = st.columns(3)
    with col_ein:
        draft.part_iii.ein = st.text_input("EIN (optional)", value=draft.part_iii.ein)
    with col_routing:
        draft.part_iii.routing_micr = st.text_input(
            "Routing / MICR (optional)", value=draft.part_iii.routing_micr
        )
    with col_reg:
        draft.part_iii.regulator_rssd = st.text_input(
            "Regulator / RSSD (optional)", value=draft.part_iii.regulator_rssd
        )

    col_contact, col_phone = st.columns(2)
    with col_contact:
        draft.part_iii.contact_office_name = st.text_input(
            "Contact office name", value=draft.part_iii.contact_office_name
        )
    with col_phone:
        draft.part_iii.contact_phone = st.text_input(
            "Contact phone number", value=draft.part_iii.contact_phone
        )

    col_app_name, col_app_title = st.columns(2)
    with col_app_name:
        draft.part_iii.approving_official_name = st.text_input(
            "Approving official name",
            value=draft.part_iii.approving_official_name,
        )
    with col_app_title:
        draft.part_iii.approving_official_title = st.text_input(
            "Approving official title",
            value=draft.part_iii.approving_official_title,
        )

    col_file_date, col_prep = st.columns(2)
    with col_file_date:
        draft.part_iii.filing_date = st.text_input(
            "Filing date (YYYY-MM-DD)", value=draft.part_iii.filing_date
        )
    with col_prep:
        draft.part_iii.preparer_name = st.text_input(
            "Preparer name", value=draft.part_iii.preparer_name
        )

    # Amendment metadata
    if draft.is_amendment:
        st.subheader("Amendment")
        draft.amendment_reason = st.text_area(
            "Amendment reason (required)",
            value=draft.amendment_reason,
        )

    # Persist updated draft
    set_current_draft(draft)

    st.markdown("---")
    col_validate, col_submit = st.columns([1, 1])
    with col_validate:
        if st.button("Validate CTR", type="primary", use_container_width=True):
            validate_current_draft()
    with col_submit:
        last_validation = get_last_validation()
        submit_disabled = not last_validation.get("ok", False)
        st.button(
            "Submit / Mark as Filed",
            type="secondary",
            use_container_width=True,
            disabled=submit_disabled,
            on_click=_on_submit_click,
        )
        if submit_disabled:
            st.caption(
                "Submit is enabled only after successful validation with no errors."
            )

    # Show validation results
    last_validation = get_last_validation()
    report = last_validation.get("validation_report")
    if report:
        st.markdown("---")
        st.subheader("Validation Results")
        if report.get("ok"):
            st.success("CTR validation passed.")
        else:
            st.error("CTR validation failed.")
        if report.get("errors"):
            st.markdown("**Errors**")
            for err in report["errors"]:
                st.write(f"- {err}")
        if report.get("warnings"):
            st.markdown("**Warnings**")
            for w in report["warnings"]:
                st.write(f"- {w}")
        st.markdown(
            f"- Effective cash in: ${report.get('effective_cash_in', 0):,.2f}\n"
            f"- Effective cash out: ${report.get('effective_cash_out', 0):,.2f}"
        )

    # If just filed, show confirmation
    filed_report = st.session_state.get("ctr_last_filed_report")
    if filed_report:
        st.markdown("---")
        st.subheader("Filed CTR")
        st.success(
            f"CTR filed with ID {filed_report.filed_report_id} on "
            f"{filed_report.filed_at.isoformat()}."
        )
        combined = filed_report.combined_json()

        json_bytes = json.dumps(combined, indent=2).encode("utf-8")
        st.download_button(
            "Download Filed Package (JSON)",
            data=json_bytes,
            file_name=f"ctr_filed_{filed_report.filed_report_id}.json",
            mime="application/json",
        )

        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(
                "raw_input.json",
                json.dumps(filed_report.raw_input, indent=2),
            )
            zf.writestr(
                "normalized.json",
                json.dumps(filed_report.normalized, indent=2),
            )
            zf.writestr(
                "validation_report.json",
                json.dumps(filed_report.validation_report, indent=2),
            )
            receipt = {
                "status_timeline": filed_report.status_timeline,
                "metadata": filed_report.metadata,
            }
            zf.writestr("receipt.json", json.dumps(receipt, indent=2))
        zip_buffer.seek(0)
        st.download_button(
            "Download Filed Package (ZIP)",
            data=zip_buffer,
            file_name=f"ctr_filed_{filed_report.filed_report_id}.zip",
            mime="application/zip",
        )


def _on_submit_click() -> None:
    try:
        report = file_current_report()
        st.session_state["ctr_last_filed_report"] = report
    except Exception as exc:  # pragma: no cover - defensive
        st.error(f"Unable to file CTR: {exc}")


def render_ctr_filed_reports_page() -> None:
    st.title("CTR – Filed Reports")
    reports = load_filed_reports()

    if not reports:
        st.info("No CTR filings in this session yet.")
        return

    data = []
    for r in reports:
        data.append(
            {
                "Filing name": r.filing_name,
                "Transaction date": r.transaction_date,
                "Total cash in": r.cash_in_total,
                "Total cash out": r.cash_out_total,
                "Submitted at": r.filed_at.isoformat(),
                "Status": "Filed (Amendment)"
                if r.is_amendment
                else "Filed",
                "Report ID": r.filed_report_id,
                "Amends": r.amends_report_id or "",
            }
        )

    st.dataframe(data, use_container_width=True, hide_index=True)

    st.markdown("---")
    st.subheader("Report Actions")
    report_ids = [r.filed_report_id for r in reports]
    id_to_report = {r.filed_report_id: r for r in reports}

    selected_id = st.selectbox(
        "Select a filed CTR", options=report_ids, format_func=lambda x: x
    )
    if not selected_id:
        return

    selected_report = id_to_report[selected_id]
    st.markdown(
        f"**Filing name:** {selected_report.filing_name}  \n"
        f"**Transaction date:** {selected_report.transaction_date}  \n"
        f"**Total cash in:** ${selected_report.cash_in_total:,.2f}  \n"
        f"**Total cash out:** ${selected_report.cash_out_total:,.2f}  \n"
        f"**Submitted at:** {selected_report.filed_at.isoformat()}  \n"
        f"**Status:** {'Filed (Amendment)' if selected_report.is_amendment else 'Filed'}"
    )
    if selected_report.is_amendment and selected_report.amends_report_id:
        st.markdown(f"**Amends report ID:** {selected_report.amends_report_id}")

    col_view, col_json, col_zip, col_amend = st.columns(4)
    with col_view:
        if st.button("View", key="ctr_view"):
            st.json(selected_report.combined_json())
    with col_json:
        combined = selected_report.combined_json()
        json_bytes = json.dumps(combined, indent=2).encode("utf-8")
        st.download_button(
            "Download JSON",
            data=json_bytes,
            file_name=f"ctr_filed_{selected_report.filed_report_id}.json",
            mime="application/json",
            key="ctr_download_json",
        )
    with col_zip:
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(
                "raw_input.json",
                json.dumps(selected_report.raw_input, indent=2),
            )
            zf.writestr(
                "normalized.json",
                json.dumps(selected_report.normalized, indent=2),
            )
            zf.writestr(
                "validation_report.json",
                json.dumps(selected_report.validation_report, indent=2),
            )
            receipt = {
                "status_timeline": selected_report.status_timeline,
                "metadata": selected_report.metadata,
            }
            zf.writestr("receipt.json", json.dumps(receipt, indent=2))
        zip_buffer.seek(0)
        st.download_button(
            "Download ZIP",
            data=zip_buffer,
            file_name=f"ctr_filed_{selected_report.filed_report_id}.zip",
            mime="application/zip",
            key="ctr_download_zip",
        )
    with col_amend:
        amendment_reason = st.text_input(
            "Amendment reason", key="ctr_amend_reason"
        )
        if st.button("Amend", key="ctr_amend_button"):
            if not amendment_reason.strip():
                st.error("Amendment reason is required.")
            else:
                start_amendment_from(selected_report.filed_report_id, amendment_reason)
                st.session_state["nav_page"] = "CTR – New Filing"
                st.experimental_rerun()

