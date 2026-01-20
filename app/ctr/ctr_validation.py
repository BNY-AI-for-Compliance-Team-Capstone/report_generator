from math import ceil
from typing import Dict, Any, Tuple


THRESHOLD = 10000.0


def _safe_amount(value: Any) -> float:
    try:
        if value is None or value == "":
            return 0.0
        return float(value)
    except Exception:
        return 0.0


def validate_ctr(raw_input: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any], bool]:
    """
    Validate CTR business rules and build normalized structure.

    Returns (normalized, validation_report, ok).
    """
    errors = []
    warnings = []

    header = raw_input.get("header", {})
    persons = raw_input.get("persons", []) or []
    part_ii = raw_input.get("part_ii", {})
    part_iii = raw_input.get("part_iii", {})

    # Basic required fields
    if not part_ii.get("business_day_date"):
        errors.append("Business day date is required in Part II.")

    if not part_iii.get("institution_name"):
        errors.append("Financial institution name is required in Part III.")

    if not persons:
        errors.append("At least one person (Part I) is required.")

    # Amounts and aggregation
    cash_in_total = _safe_amount(part_ii.get("cash_in_total"))
    cash_out_total = _safe_amount(part_ii.get("cash_out_total"))

    agg_cash_in = 0.0
    agg_cash_out = 0.0
    for p in persons:
        agg_cash_in += _safe_amount(p.get("cash_in_amount"))
        agg_cash_out += _safe_amount(p.get("cash_out_amount"))

    effective_cash_in = max(cash_in_total, agg_cash_in)
    effective_cash_out = max(cash_out_total, agg_cash_out)

    # Threshold enforcement (no offsetting)
    if effective_cash_in <= THRESHOLD and effective_cash_out <= THRESHOLD:
        errors.append(
            "CTR required only when cash in or cash out exceeds $10,000 in one business day; "
            "neither cash in nor cash out exceeds the threshold."
        )

    # Normalized amounts: round up to whole dollars
    norm_cash_in = ceil(effective_cash_in) if effective_cash_in > 0 else 0
    norm_cash_out = ceil(effective_cash_out) if effective_cash_out > 0 else 0

    normalized = {
        "header": {
            "correct_amend_prior": bool(header.get("correct_amend_prior")),
            "multiple_persons": bool(header.get("multiple_persons")),
            "multiple_transactions": bool(header.get("multiple_transactions")),
        },
        "persons": [],
        "part_ii": {
            "business_day_date": part_ii.get("business_day_date", ""),
            "cash_in_total": norm_cash_in,
            "cash_out_total": norm_cash_out,
            "transaction_types": {
                "deposit": bool(part_ii.get("tx_deposit")),
                "withdrawal": bool(part_ii.get("tx_withdrawal")),
                "exchange": bool(part_ii.get("tx_exchange")),
                "wire": bool(part_ii.get("tx_wire")),
                "monetary_instruments": bool(part_ii.get("tx_monetary_instruments")),
            },
            "foreign_currency_amount": ceil(
                _safe_amount(part_ii.get("foreign_currency_amount"))
            )
            if _safe_amount(part_ii.get("foreign_currency_amount")) > 0
            else 0,
            "foreign_currency_country": part_ii.get("foreign_currency_country", ""),
        },
        "part_iii": {
            "institution_name": part_iii.get("institution_name", ""),
            "branch_address": {
                "street": part_iii.get("branch_address_street", ""),
                "city": part_iii.get("branch_address_city", ""),
                "state": part_iii.get("branch_address_state", ""),
                "zip": part_iii.get("branch_address_zip", ""),
                "country": part_iii.get("branch_address_country", ""),
            },
            "ein": part_iii.get("ein", ""),
            "routing_micr": part_iii.get("routing_micr", ""),
            "regulator_rssd": part_iii.get("regulator_rssd", ""),
            "contact_office_name": part_iii.get("contact_office_name", ""),
            "contact_phone": part_iii.get("contact_phone", ""),
            "approving_official_name": part_iii.get("approving_official_name", ""),
            "approving_official_title": part_iii.get("approving_official_title", ""),
            "filing_date": part_iii.get("filing_date", ""),
            "preparer_name": part_iii.get("preparer_name", ""),
        },
    }

    # Normalize persons
    for p in persons:
        norm_p = {
            "role": p.get("role", "on_own_behalf"),
            "person_type": p.get("person_type", "individual"),
            "name": {
                "last_or_entity": p.get("last_or_entity_name", ""),
                "first": p.get("first_name", ""),
                "middle": p.get("middle_name", ""),
                "dba": p.get("dba_name", ""),
            },
            "identifier": {
                "type": p.get("identifier_type", "ssn"),
                "value": p.get("identifier_value", ""),
            },
            "address": {
                "street": p.get("address_street", ""),
                "city": p.get("address_city", ""),
                "state": p.get("address_state", ""),
                "zip": p.get("address_zip", ""),
                "country": p.get("address_country", ""),
            },
            "date_of_birth": p.get("date_of_birth", ""),
            "occupation_business": p.get("occupation_business", ""),
            "identification_method": p.get("identification_method", ""),
            "is_identification_unknown": bool(p.get("is_identification_unknown")),
            "account_numbers": p.get("account_numbers", []) or [],
            "is_multiple_transactions_for_person": bool(
                p.get("is_multiple_transactions_for_person")
            ),
            "cash_in_amount": ceil(_safe_amount(p.get("cash_in_amount")))
            if _safe_amount(p.get("cash_in_amount")) > 0
            else 0,
            "cash_out_amount": ceil(_safe_amount(p.get("cash_out_amount")))
            if _safe_amount(p.get("cash_out_amount")) > 0
            else 0,
        }
        normalized["persons"].append(norm_p)

    ok = len(errors) == 0
    validation_report = {
        "ok": ok,
        "errors": errors,
        "warnings": warnings,
        "effective_cash_in": effective_cash_in,
        "effective_cash_out": effective_cash_out,
    }
    return normalized, validation_report, ok

