import os, json, re, time, random, uuid
from datetime import datetime, timedelta
from dateutil.parser import parse as parse_dt
import google.generativeai as genai


GEMINI_MODEL_NAME = "gemini-2.0-flash-lite"
MAX_GEMINI_TRIES = 4
MAX_DATASET_TRIES = 3
DATE_FMT = "%m/%d/%Y"

YEAR_MIN, YEAR_MAX = 2023, 2025
CTR_THRESHOLD = 10000
STRUCTURING_MIN_TOTAL = 5000  # heuristic floor when structuring is present
TX_MIN = 1  # min tx per activity
TX_MAX = 12  # max tx per activity
MAX_ACTIVITIES = 3


def load_schema(schema_path):
    with open(schema_path, "r") as f:
        return json.load(f)


def flatten_allowed(schema):
    """
    Build lookups of allowed category values per section (29..38) and lists for 39..40.
    Maps both the 'label' keys like '31_Fraud(Type)' -> internal name '31_Fraud'
    """
    allowed = {}
    for k, v in schema.get("SuspiciousActivityInformation", {}).items():
        # Normalize label
        base = re.sub(r"\(.*?\)", "", k).strip()
        if isinstance(v, dict):

            if base[:2].isdigit() and int(base[:2]) in range(26, 39):
                allowed[base] = list(v.values())
        elif isinstance(v, list):
            if base[:2].isdigit() and int(base[:2]) in (39, 40):
                allowed[base] = v
        else:
            pass
    return allowed


def rand_uuid():
    return str(uuid.uuid4())


def clamp_year(dstr):
    """Ensure date string is within YEAR_MIN..YEAR_MAX by clipping if needed."""
    dt = parse_dt(dstr).date()
    dt = dt.replace(year=min(max(dt.year, YEAR_MIN), YEAR_MAX))
    return dt.strftime(DATE_FMT)


def ensure_date_order(d_from, d_to):
    a = parse_dt(d_from).date()
    b = parse_dt(d_to).date()
    if a > b:
        a, b = b, a
    return a.strftime(DATE_FMT), b.strftime(DATE_FMT)


def init_gemini():
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("Set GEMINI_API_KEY environment variable.")
    genai.configure(api_key=key)
    return genai.GenerativeModel(GEMINI_MODEL_NAME)


def gemini_prompt(schema_allowed):
    """
    Ask Gemini to produce a nested JSON with:
      - case_id
      - SuspiciousActivityInformation (26..40 minimal)
      - activities[] where each activity has categories{} (multi-section/multi-label) and transactions[]
    """
    # Give Gemini explicit, whitelisted options to reduce drift.
    options = []
    for sec, vals in schema_allowed.items():
        if sec in ("39_ProductTypesInvolved", "40_InstrumentTypesInvolved"):
            options.append(f'"{sec}": {json.dumps(vals)}')
        else:
            options.append(f'"{sec}": {json.dumps(vals)}')

    whitelist_block = "{\n  " + ",\n  ".join(options) + "\n}"

    return f"""
You are an AML expert acting as a *data synthesizer*. Generate a plausible Suspicious Activity Report (SAR) Part II JSON with nested activities.

STRICT REQUIREMENTS:
- Output *only* valid JSON (no markdown, no commentary).
- Keys and structure *exactly* as specified below.
- Dates must be in MM/DD/YYYY and between {YEAR_MIN}-{YEAR_MAX}. Ensure "from" ≤ "to".
- Transactions must be realistic; amounts ≥ 0, timestamps in the activity date window.
- Activities may belong to multiple suspicious categories (e.g., structuring + fraud).
- Use only the allowed category labels provided (do not invent new labels or misspell).
- Include 1–{MAX_ACTIVITIES} activities; each with {TX_MIN}–{TX_MAX} transactions.

ALLOWED CATEGORY LABELS BY SECTION:
{whitelist_block}

TARGET JSON SHAPE:
{{
  "case_id": "UUID",
  "SuspiciousActivityInformation": {{
    "26_AmountInvolved": {{ "amount_usd": float, "no_amount": bool }},
    "27_DateOrDateRange": {{ "from": "MM/DD/YYYY", "to": "MM/DD/YYYY" }},
    "28_CumulativeAmount": "string or null",
    "29_Structuring": ["..zero-or-more allowed labels.."],
    "30_TerroristFinancing": [".."],
    "31_Fraud": [".."],
    "32_Casinos": [".."],
    "33_MoneyLaundering": [".."],
    "34_IdentificationDocumentation": [".."],
    "35_OtherSuspiciousActivities": [".."],
    "36_Insurance": [".."],
    "37_SecuritiesFuturesOptions": [".."],
    "38_MortgageFraud": [".."],
    "39_ProductTypesInvolved": ["..one-or-more of allowed product types.."],
    "40_InstrumentTypesInvolved": ["..one-or-more of allowed instruments.."]
  }},
  "activities": [
    {{
      "activity_id": "UUID",
      "categories": {{
        "29_Structuring": ["..subset of allowed labels.."],
        "31_Fraud": [".."],
        "33_MoneyLaundering": [".."],
        "... any from 29..38 can appear, zero-or-more keys ..."
      }},
      "transactions": [
        {{
          "tx_id": "UUID",
          "timestamp": "MM/DD/YYYY HH:MM:SS",
          "amount_usd": float,
          "product_type": "..from 39_ProductTypesInvolved..",
          "instrument_type": "..from 40_InstrumentTypesInvolved..",
          "notes": "short reason for inclusion"
        }}
      ]
    }}
  ]
}}

REALISM HINTS:
- If "29_Structuring" used, total amount often near but below/around ${CTR_THRESHOLD} per movement; multiple sub-10k cash or wires within days.
- If "38_MortgageFraud", include a mortgage product and larger total amounts (e.g., 100k+).
- If casinos categories appear, include gaming instruments somewhere.
- Multiple categories can co-occur (e.g., 31_Fraud: "Wire" + 33_MoneyLaundering: "Suspicious EFT/wire transfers").
"""


# ----------------------------
# VALIDATION


def validate_against_schema(case, schema_allowed):
    """
    Structural + semantic validation:
      - Dates format and range, from<=to
      - Amounts non-negative; structuring heuristics; mortgage includes mortgage product; casinos include gaming
      - Category values within allowed sets
      - Nested activities exist, categories limited to 29..38 keys, each value in allowed set
      - Transactions within date window; product/instrument in allowed lists; multi-category allowed
    Returns (True, []) or (False, [reasons..])
    """
    errs = []
    try:
        sai = case["SuspiciousActivityInformation"]
    except Exception:
        return False, ["Missing SuspiciousActivityInformation"]

    # 26 amount block
    amt_info = sai.get("26_AmountInvolved", {})
    amt = amt_info.get("amount_usd", None)
    no_amt = amt_info.get("no_amount", False)
    if no_amt and amt not in (None, 0):
        errs.append("26: no_amount=True but amount_usd present and non-zero.")
    if (not no_amt) and (amt is None or amt < 0):
        errs.append("26: amount_usd missing or negative.")

    # 27 date range
    dr = sai.get("27_DateOrDateRange", {})
    df, dt_ = dr.get("from"), dr.get("to")
    try:
        d_from = datetime.strptime(df, DATE_FMT)
        d_to = datetime.strptime(dt_, DATE_FMT)
        if d_from > d_to:
            errs.append("27: from > to")
        if not (
            YEAR_MIN <= d_from.year <= YEAR_MAX and YEAR_MIN <= d_to.year <= YEAR_MAX
        ):
            errs.append("27: dates out of allowed year range")
    except Exception:
        errs.append("27: invalid date format")

    # category values whitelist check (29..38)
    for sec in [
        f"{i}_{name}"
        for i, name in (
            (29, "Structuring"),
            (30, "TerroristFinancing"),
            (31, "Fraud"),
            (32, "Casinos"),
            (33, "MoneyLaundering"),
            (34, "IdentificationDocumentation"),
            (35, "OtherSuspiciousActivities"),
            (36, "Insurance"),
            (37, "SecuritiesFuturesOptions"),
            (38, "MortgageFraud"),
        )
    ]:
        vals = sai.get(sec, [])
        if vals is None:
            vals = []
        allowed_vals = set(schema_allowed.get(sec, []))
        for v in vals:
            if v not in allowed_vals:
                errs.append(f"{sec}: value not allowed -> {v}")

    # 39, 40 lists
    for sec in ("39_ProductTypesInvolved", "40_InstrumentTypesInvolved"):
        vals = sai.get(sec, [])
        if not isinstance(vals, list) or len(vals) == 0:
            errs.append(f"{sec}: must be a non-empty list")
        else:
            for v in vals:
                if v not in schema_allowed.get(sec, []):
                    errs.append(f"{sec}: value not allowed -> {v}")

    # Heuristics linking categories and products/instruments
    prods = set(sai.get("39_ProductTypesInvolved", []))
    instr = set(sai.get("40_InstrumentTypesInvolved", []))

    # If mortgage fraud present, must include mortgage product
    if len(sai.get("38_MortgageFraud", [])) > 0:
        if "Residential mortgage" not in prods and "Commercial mortgage" not in prods:
            errs.append("38: mortgage fraud flagged but no mortgage product in 39.")

    # If casinos used, include gaming instruments
    if len(sai.get("32_Casinos", [])) > 0:
        if "Gaming instruments" not in instr:
            errs.append("32: casino category but no 'Gaming instruments' in 40.")

    # If money laundering used, usually wires/funds transfer appear
    if len(sai.get("33_MoneyLaundering", [])) > 0:
        if ("Funds transfer" not in instr) and ("Wire" not in sai.get("31_Fraud", [])):
            errs.append(
                "33: laundering without funds transfer/wire is uncommon (add one)."
            )

    # If structuring used and amount is tiny, flag
    if len(sai.get("29_Structuring", [])) > 0 and not no_amt:
        if amt is not None and amt < STRUCTURING_MIN_TOTAL:
            errs.append("29: structuring flagged but total amount implausibly small.")

    # Nested activities validation
    acts = case.get("activities", [])
    if not isinstance(acts, list) or len(acts) == 0:
        errs.append("activities: must include at least one activity")

    for aidx, act in enumerate(acts, 1):
        # activity categories can include multiple (29..38) keys
        cats = act.get("categories", {})
        for cat_key, cat_vals in cats.items():
            if cat_key not in schema_allowed:
                errs.append(f"activity[{aidx}]: invalid category key {cat_key}")
                continue
            for v in cat_vals:
                if v not in schema_allowed[cat_key]:
                    errs.append(f"activity[{aidx}] {cat_key}: invalid value {v}")

        # transactions
        txs = act.get("transactions", [])
        if not isinstance(txs, list) or not (TX_MIN <= len(txs) <= TX_MAX):
            errs.append(
                f"activity[{aidx}]: transactions count must be {TX_MIN}..{TX_MAX}"
            )

        # each tx timestamp within overall SAR date range
        for tidx, tx in enumerate(txs, 1):
            try:
                tstamp = parse_dt(tx["timestamp"])
            except Exception:
                errs.append(f"activity[{aidx}].tx[{tidx}]: invalid timestamp")
                continue
            if not (d_from <= tstamp <= d_to + timedelta(days=1)):
                errs.append(
                    f"activity[{aidx}].tx[{tidx}]: timestamp outside date range"
                )
            val = tx.get("amount_usd", -1)
            if not isinstance(val, (int, float)) or val < 0:
                errs.append(f"activity[{aidx}].tx[{tidx}]: invalid amount")
            if tx.get("product_type") not in schema_allowed["39_ProductTypesInvolved"]:
                errs.append(f"activity[{aidx}].tx[{tidx}]: invalid product_type")
            if (
                tx.get("instrument_type")
                not in schema_allowed["40_InstrumentTypesInvolved"]
            ):
                errs.append(f"activity[{aidx}].tx[{tidx}]: invalid instrument_type")

    return (len(errs) == 0), errs


# ----------------------------
# GENERATION PIPELINE


def generate_case_with_gemini(model, schema_allowed, temperature=0.6):
    prompt = gemini_prompt(schema_allowed)
    for attempt in range(1, MAX_GEMINI_TRIES + 1):
        resp = model.generate_content(
            prompt, generation_config={"temperature": temperature}
        )
        txt = (resp.text or "").strip()

        start, end = txt.find("{"), txt.rfind("}")
        if start == -1 or end == -1:
            # ask again with a stronger reminder
            prompt += "\nREMINDER: Output must be valid JSON only. No prose."
            continue

        try:
            data = json.loads(txt[start : end + 1])
        except Exception:
            # ask to correct format
            prompt += "\nYour last output was not valid JSON. Correct it."
            continue

        # Fill missing case_id, activity/tx ids if missing
        data.setdefault("case_id", rand_uuid())
        for act in data.get("activities", []):
            act.setdefault("activity_id", rand_uuid())
            for tx in act.get("transactions", []):
                tx.setdefault("tx_id", rand_uuid())

        # Clip/normalize dates if needed
        try:
            df = data["SuspiciousActivityInformation"]["27_DateOrDateRange"]["from"]
            dt_ = data["SuspiciousActivityInformation"]["27_DateOrDateRange"]["to"]
            df, dt_ = ensure_date_order(clamp_year(df), clamp_year(dt_))
            data["SuspiciousActivityInformation"]["27_DateOrDateRange"]["from"] = df
            data["SuspiciousActivityInformation"]["27_DateOrDateRange"]["to"] = dt_
        except Exception:
            pass

        # Validate
        ok, errs = validate_against_schema(data, schema_allowed)
        if ok:
            return data
        else:
            # feed errors back to Gemini to self-correct
            prompt += f"""

The previous JSON failed validation for these reasons:
{json.dumps(errs, indent=2)}

Please re-generate a corrected JSON that fixes these issues and still follows all rules.
Remember: output ONLY valid JSON.
"""
    raise RuntimeError("Gemini could not produce a valid case after retries.")


def generate_dataset(schema_path, n=10, out_path="sar_gemini_valid.json", seed=None):
    if seed is not None:
        random.seed(seed)

    schema = load_schema(schema_path)
    schema_allowed = flatten_allowed(schema)

    model = init_gemini()
    dataset = []
    tries = 0
    while len(dataset) < n and tries < n * MAX_DATASET_TRIES:
        tries += 1
        try:
            case = generate_case_with_gemini(model, schema_allowed)
            dataset.append(case)
            print(f"✓ {len(dataset)}/{n} cases")
        except Exception as e:
            print(f"Retry: {e}")
            time.sleep(0.5)
            continue

    if len(dataset) < n:
        raise RuntimeError(
            f"Only generated {len(dataset)} valid cases after {tries} attempts."
        )

    with open(out_path, "w") as f:
        json.dump(dataset, f, indent=2)
    return out_path


# ----------------------------
# CLI

if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(
        description="Gemini-driven SAR Part II generator with validation and nested activities."
    )
    ap.add_argument("--schema", required=True, help="Path to fincen_sar_fields.json")
    ap.add_argument("--n", type=int, default=5, help="Number of cases")
    ap.add_argument("--out", default="sar_gemini_valid.json", help="Output JSON path")
    ap.add_argument("--seed", type=int, default=None, help="Random seed")
    args = ap.parse_args()

    path = generate_dataset(args.schema, n=args.n, out_path=args.out, seed=args.seed)
    print(f"\nSaved → {path}")
