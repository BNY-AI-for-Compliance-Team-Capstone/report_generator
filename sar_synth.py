import os, json, re, time, random, uuid
from datetime import datetime, timedelta
from dateutil.parser import parse as parse_dt
import google.generativeai as genai

# CONFIG


GEMINI_MODEL_NAME = "gemini-2.5-flash-lite"
MAX_GEMINI_TRIES = 4
MAX_DATASET_TRIES = 3
TX_MIN, TX_MAX = 3, 5
DATE_FMT = "%m/%d/%Y"
YEAR_MIN, YEAR_MAX = 2023, 2025
STRUCTURING_MIN_TOTAL = 5000
CTR_THRESHOLD = 10000

# SIMPLE HELPERS


def rand_uuid():
    return str(uuid.uuid4())


def rand_case_id():
    yr = random.randint(YEAR_MIN, YEAR_MAX)
    seq = random.randint(100000, 999999)
    return f"CASE-{yr}-{seq}"


def rand_subject_id():
    return f"C-{random.randint(10000,99999)}"


def rand_alert_id():
    return f"ALRT-{random.randint(10000,99999)}"


def iso_now():
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def mask_acct():
    return f"XXXXXX{random.randint(1000,9999)}"


def random_date(start_year=YEAR_MIN, end_year=YEAR_MAX):
    start = datetime(start_year, 1, 1)
    end = datetime(end_year, 12, 31)
    d = start + timedelta(days=random.randint(0, (end - start).days))
    return d.strftime(DATE_FMT)


def clamp_year(dstr):
    dt = parse_dt(dstr).date()
    dt = dt.replace(year=min(max(dt.year, YEAR_MIN), YEAR_MAX))
    return dt.strftime(DATE_FMT)


def ensure_date_order(a, b):
    da, db = parse_dt(a).date(), parse_dt(b).date()
    if da > db:
        da, db = db, da
    return da.strftime(DATE_FMT), db.strftime(DATE_FMT)


# -----------------------------
# SCHEMA TO WHITELIST MAPPING
# -----------------------------


def load_schema(path):
    with open(path, "r") as f:
        return json.load(f)


def flatten_allowed(schema):
    """
    Only extract allowed category values for sections 29–38 (dicts)
    and product/instrument lists for sections 39–40.
    Ignore sections 26, 27, 28 because they are NOT categorical lists.
    """
    allowed = {}

    for k, v in schema.get("SuspiciousActivityInformation", {}).items():
        base = re.sub(r"\(.*?\)", "", k).strip()
        prefix = base.split("_")[0]

        # Sections 29–38: dict of categorical values
        if prefix.isdigit() and 29 <= int(prefix) <= 38 and isinstance(v, dict):
            allowed[base] = list(v.values())

        # Sections 39–40: list of allowed values
        elif prefix.isdigit() and int(prefix) in (39, 40) and isinstance(v, list):
            allowed[base] = v

        # skip 26, 27, 28 entirely

    return allowed


def init_gemini():
    genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
    return genai.GenerativeModel(GEMINI_MODEL_NAME)


def gemini_prompt(schema_allowed):
    whitelist = []
    for k, v in schema_allowed.items():
        whitelist.append(f'"{k}": {json.dumps(v)}')
    wl = "{\n  " + ",\n  ".join(whitelist) + "\n}"

    return f"""
You are an AML expert generating ONLY the suspicious activity portion of a SAR.

Python generates case_id, subject, institution, alert, external_signals, and data_quality.
YOU generate ONLY:

1) SuspiciousActivityInformation (fields 26–40)
2) transactions[]  (3–5 realistic transactions)

STRICT RULES:
- Output ONLY valid JSON (no prose).
- Use EXACT keys shown below.
- DO NOT add or remove keys.
- DO NOT hallucinate new sections.
- Use ONLY allowed suspicious labels (whitelist below).
- Dates in MM/DD/YYYY between {YEAR_MIN}-{YEAR_MAX}.
- No real PII — mask all accounts: XXXXXX####
- Transactions must align with suspicious categories.
- Total suspicious amount must match 26_AmountInvolved.

ALLOWED CATEGORY LABELS:
{wl}

TARGET JSON FORMAT:
{{
  "SuspiciousActivityInformation": {{
    "26_AmountInvolved": {{
      "amount_usd": float,
      "no_amount": bool
    }},
    "27_DateOrDateRange": {{
      "from": "MM/DD/YYYY",
      "to": "MM/DD/YYYY"
    }},
    "28_CumulativeAmount": "string or null",
    "29_Structuring": [],
    "30_TerroristFinancing": [],
    "31_Fraud": [],
    "32_Casinos": [],
    "33_MoneyLaundering": [],
    "34_IdentificationDocumentation": [],
    "35_OtherSuspiciousActivities": [],
    "36_Insurance": [],
    "37_SecuritiesFuturesOptions": [],
    "38_MortgageFraud": [],
    "39_ProductTypesInvolved": [],
    "40_InstrumentTypesInvolved": []
  }},
  "transactions": [
    {{
      "tx_id": "UUID",
      "timestamp": "MM/DD/YYYY HH:MM:SS",
      "amount_usd": float,
      "origin_account": "XXXXXX1234",
      "destination_account": "XXXXXX9876",
      "location": "City, ST",
      "product_type": "from 39_ProductTypesInvolved",
      "instrument_type": "from 40_InstrumentTypesInvolved",
      "notes": "short reason"
    }}
  ]
}}

NO EXTRA KEYS ALLOWED.
"""


# VALIDATION Layer
def validate_and_repair(data, schema_allowed):
    errs = []

    sai = data.get("SuspiciousActivityInformation")
    if not sai:
        return False, ["Missing SuspiciousActivityInformation"]

    # ---- Repair missing lists (29–40)
    for sec in schema_allowed:
        if sec not in sai or sai[sec] is None:
            sai[sec] = []

    # ---- Validate date range
    try:
        df = sai["27_DateOrDateRange"]["from"]
        dt = sai["27_DateOrDateRange"]["to"]
        d1, d2 = parse_dt(df), parse_dt(dt)
        if d1 > d2:
            errs.append("Invalid date range (from > to)")
    except:
        errs.append("Invalid date format")

    # ---- Validate amount
    try:
        amt = sai["26_AmountInvolved"]["amount_usd"]
        no_amt = sai["26_AmountInvolved"]["no_amount"]
        if no_amt and amt not in (None, 0):
            errs.append("no_amount=True but amount non-zero")
    except:
        errs.append("Invalid 26_AmountInvolved")

    # ---- Validate category values
    for sec, allowed_vals in schema_allowed.items():
        for v in sai.get(sec, []):
            if v not in allowed_vals:
                errs.append(f"{sec}: invalid value {v}")

    # ---- Validate transactions
    txs = data.get("transactions", [])
    if not (TX_MIN <= len(txs) <= TX_MAX):
        errs.append(f"transactions count must be {TX_MIN}–{TX_MAX}")

    for tx in txs:
        # Auto-repair
        tx.setdefault("tx_id", rand_uuid())
        tx.setdefault("origin_account", mask_acct())
        tx.setdefault("destination_account", mask_acct())
        tx.setdefault(
            "location", random.choice(["New York, NY", "Miami, FL", "Dallas, TX"])
        )
        tx.setdefault("notes", "Flagged by AML rules")

        # Validation
        if not tx["origin_account"].startswith("XXXXXX"):
            errs.append("origin_account not masked")
        if not tx["destination_account"].startswith("XXXXXX"):
            errs.append("destination_account not masked")
        if tx["product_type"] not in schema_allowed["39_ProductTypesInvolved"]:
            errs.append("invalid product_type")
        if tx["instrument_type"] not in schema_allowed["40_InstrumentTypesInvolved"]:
            errs.append("invalid instrument_type")

    return len(errs) == 0, errs


# ============================
# GEMINI GENERATION LOOP
# ============================


def generate_suspicious_section(model, schema_allowed):
    prompt = gemini_prompt(schema_allowed)

    for attempt in range(MAX_GEMINI_TRIES):
        resp = model.generate_content(prompt)
        raw = (resp.text or "").strip()

        try:
            start, end = raw.find("{"), raw.rfind("}")
            data = json.loads(raw[start : end + 1])
        except:
            prompt += "\nYour output was invalid JSON. Output JSON only."
            continue

        ok, errs = validate_and_repair(data, schema_allowed)
        if ok:
            return data

        prompt += (
            f"\nValidation failed:\n{json.dumps(errs, indent=2)}\nFix ONLY the errors."
        )

    raise RuntimeError("Gemini failed to generate a valid suspicious activity section.")


# ============================
# PYTHON-GENERATED METADATA
# ============================


def python_metadata():
    return {
        "case_id": rand_case_id(),
        "report_type": "Initial",
        "generated_at": iso_now(),
        "subject": {
            "subject_id": rand_subject_id(),
            "name": random.choice(
                ["John Doe", "Jane Smith", "Acme LLC", "Global Trade Corp"]
            ),
            "type": random.choice(["Individual", "Business"]),
            "risk_rating": random.choice(["Low", "Medium", "High"]),
            "country": "US",
            "onboarding_date": f"{random.randint(2016,2023)}-{random.randint(1,12):02d}-{random.randint(1,28):02d}",
            "industry_or_occupation": random.choice(
                ["Retail", "Import/Export", "Consultant", "Tech services"]
            ),
            "beneficial_owners": ["Owner A (60%)", "Owner B (40%)"],
            "prior_sars": [
                f"{random.randint(2020,2024)}-{random.randint(100000,999999)}"
            ],
        },
        "institution": {
            "name": "Example Community Bank",
            "branch_city": random.choice(["New York", "Charlotte", "Miami", "Dallas"]),
            "branch_state": random.choice(["NY", "NC", "FL", "TX"]),
            "contact_officer": random.choice(["Alice Johnson", "Brian Lee"]),
            "contact_phone": "+1-800-XXX-XXXX",
            "primary_federal_regulator": random.choice(["OCC", "FDIC", "FRB", "NCUA"]),
        },
        "alert": {
            "alert_id": rand_alert_id(),
            "alert_date": f"{random.randint(2023,2025)}-{random.randint(1,12):02d}-{random.randint(1,28):02d}",
            "model_name": random.choice(["Rule 230-Structuring", "ML Risk Model v2"]),
            "trigger_reasons": ["Unusual cash pattern", "Multiple day deposits"],
            "risk_score": round(random.uniform(0.3, 0.9), 2),
            "red_flags": ["Structuring"],
        },
        "external_signals": {
            "adverse_media": ["News report: subject under investigation"],
            "law_enforcement_contacted": {
                "contacted": False,
                "agency": None,
                "contact_name": None,
                "date": None,
            },
        },
        "data_quality": {
            "missing_subject_tin": False,
            "missing_counterparty": False,
            "notes": "Subject declined to explain large cash deposits.",
        },
    }


# ============================
# FILE NAMING WITH METADATA
# ============================


def build_filename(sar):
    sai = sar["SuspiciousActivityInformation"]

    sections = []
    for sec in [
        "29_Structuring",
        "30_TerroristFinancing",
        "31_Fraud",
        "32_Casinos",
        "33_MoneyLaundering",
        "34_IdentificationDocumentation",
        "35_OtherSuspiciousActivities",
        "36_Insurance",
        "37_SecuritiesFuturesOptions",
        "38_MortgageFraud",
    ]:
        if sai.get(sec):
            if len(sai[sec]) > 0:
                sections.append(sec.split("_")[0])

    tag = "-".join(sections) if sections else "NONE"
    return f"{sar['case_id']}__CAT-{tag}.json"


# ============================
# MAIN CASE + DATASET GENERATION
# ============================


def generate_case(model, schema_allowed):
    meta = python_metadata()
    susp = generate_suspicious_section(model, schema_allowed)

    meta["SuspiciousActivityInformation"] = susp["SuspiciousActivityInformation"]
    meta["transactions"] = susp["transactions"]

    return meta


def generate_dataset(schema_path, n=5, out_dir="data", seed=None):
    if seed:
        random.seed(seed)

    schema = load_schema(schema_path)
    schema_allowed = flatten_allowed(schema)
    model = init_gemini()

    if not os.path.exists(out_dir):
        os.makedirs(out_dir)

    all_cases = []
    tries = 0

    while len(all_cases) < n and tries < n * MAX_DATASET_TRIES:
        tries += 1
        try:
            sar = generate_case(model, schema_allowed)
            all_cases.append(sar)

            fn = build_filename(sar)
            file_path = os.path.join(out_dir, fn)

            with open(file_path, "w") as f:
                json.dump(sar, f, indent=2)

            print(f"✓ Saved {file_path}")

        except Exception as e:
            print("Retry:", e)
            time.sleep(0.5)

    # also save combined file
    combined_path = os.path.join(out_dir, "combined_sars.json")
    with open(combined_path, "w") as f:
        json.dump(all_cases, f, indent=2)

    print(f"\nAll cases saved in {out_dir}")
    print(f"Combined file saved as {combined_path}")

    return out_dir


# ============================
# CLI
# ============================

if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--schema", required=True)
    ap.add_argument("--n", type=int, default=5)
    ap.add_argument("--out_dir", default="data")
    ap.add_argument("--seed", type=int, default=None)
    args = ap.parse_args()

    generate_dataset(
        schema_path=args.schema, n=args.n, out_dir=args.out_dir, seed=args.seed
    )
