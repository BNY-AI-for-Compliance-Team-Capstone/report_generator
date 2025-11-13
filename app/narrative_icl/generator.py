"""
Few-Shot In-Context Learning (ICL) approach for SAR narrative generation.
Uses FinCEN-style examples in few-shot prompting.
"""
import os
import json
from typing import Dict, List
import google.generativeai as genai


def init_gemini_model():
    """Initialize Gemini model for narrative generation."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY environment variable not set")
    genai.configure(api_key=api_key)
    return genai.GenerativeModel("gemini-2.0-flash-lite")


def get_few_shot_examples() -> List[Dict]:
    """
    Get few-shot examples for ICL prompting.
    These would ideally come from parsed FinCEN narrative examples.
    For now, we provide structured examples.
    """
    return [
        {
            "json": {
                "amount": 95000,
                "date_from": "01/15/2024",
                "date_to": "02/29/2024",
                "categories": {
                    "Structuring": ["Multiple transactions below CTR threshold"],
                    "Fraud": ["Wire"],
                    "MoneyLaundering": ["Suspicious EFT/wire transfers"]
                },
                "activities": [{
                    "transactions": [
                        {"timestamp": "01/20/2024 10:15:00", "amount_usd": 9500.0, 
                         "product_type": "Residential mortgage", "instrument_type": "Funds transfer"},
                        {"timestamp": "01/22/2024 14:30:00", "amount_usd": 8750.0,
                         "product_type": "Home equity loan", "instrument_type": "Funds transfer"}
                    ]
                }]
            },
            "narrative": """INTRODUCTION:
This Suspicious Activity Report (SAR) is filed to report suspected structuring and money laundering activities involving multiple wire transfers below the Currency Transaction Report (CTR) threshold.

BODY:
Between January 15, 2024, and February 29, 2024, the subject engaged in a pattern of suspicious transactions totaling approximately $95,000. The activity involved multiple wire transfers, each below the $10,000 CTR reporting threshold, suggesting an attempt to avoid regulatory reporting requirements.

On January 20, 2024, at 10:15 AM, a wire transfer of $9,500 was initiated involving a residential mortgage product via funds transfer. This was followed by another wire transfer on January 22, 2024, at 2:30 PM, in the amount of $8,750 involving a home equity loan product via funds transfer.

The pattern of transactions below the reporting threshold, combined with the use of wire transfers and multiple product types, is consistent with structuring behavior designed to evade Bank Secrecy Act reporting requirements. The transactions also exhibit characteristics of money laundering, specifically suspicious EFT/wire transfers.

CONCLUSION:
Based on the pattern of structured transactions below the CTR threshold and the suspicious nature of the wire transfers, this activity warrants filing a SAR. The transactions suggest an attempt to avoid regulatory reporting and may be indicative of money laundering or other illicit financial activity."""
        }
    ]


def format_json_for_prompt(case_info: Dict) -> str:
    """Format case information as JSON string for prompt."""
    return json.dumps({
        "amount": case_info.get("amount", 0),
        "date_from": case_info.get("date_from", ""),
        "date_to": case_info.get("date_to", ""),
        "cumulative_amount": case_info.get("cumulative_amount", ""),
        "categories": case_info.get("categories", {}),
        "product_types": case_info.get("product_types", []),
        "instrument_types": case_info.get("instrument_types", []),
        "activities": [
            {
                "activity_id": act.get("activity_id", ""),
                "categories": act.get("categories", {}),
                "transactions": [
                    {
                        "timestamp": tx.get("timestamp", ""),
                        "amount_usd": tx.get("amount_usd", 0),
                        "product_type": tx.get("product_type", ""),
                        "instrument_type": tx.get("instrument_type", ""),
                        "notes": tx.get("notes", "")
                    }
                    for tx in act.get("transactions", [])
                ]
            }
            for act in case_info.get("activities", [])
        ]
    }, indent=2)


def generate_narrative_icl(case_info: Dict, model=None) -> str:
    """
    Generate SAR narrative using Few-Shot In-Context Learning.
    
    Args:
        case_info: Extracted case information from ingestion
        model: Optional pre-initialized Gemini model
        
    Returns:
        Generated narrative string
    """
    if model is None:
        model = init_gemini_model()
    
    examples = get_few_shot_examples()
    case_json = format_json_for_prompt(case_info)
    
    # Build few-shot prompt
    examples_text = ""
    for i, example in enumerate(examples, 1):
        examples_text += f"\n--- Example {i} ---\n"
        examples_text += f"Input JSON:\n{json.dumps(example['json'], indent=2)}\n\n"
        examples_text += f"Output Narrative:\n{example['narrative']}\n\n"
    
    prompt = f"""You are an AML (Anti-Money Laundering) compliance analyst writing a Suspicious Activity Report (SAR) narrative. Your task is to convert structured SAR data into a clear, comprehensive narrative following FinCEN guidelines.

SAR narratives must include:
- WHO: Subject(s) involved
- WHAT: Type of suspicious activity
- WHEN: Date range and specific transaction dates
- WHERE: Location/context of transactions
- WHY: Why the activity is suspicious
- HOW: How the activity was conducted

Structure your narrative as:
1. INTRODUCTION: Brief overview of the suspicious activity
2. BODY: Detailed chronological account with specific transactions
3. CONCLUSION: Summary and rationale for filing the SAR

Guidelines:
- Use professional, factual language
- Include specific dates, amounts, and transaction details
- Explain the suspicious pattern clearly
- Align with FinCEN SAR Narrative Guidance
- Be concise but comprehensive

{examples_text}

--- Current Case ---
Input JSON:
{case_json}

Output Narrative:"""
    
    try:
        response = model.generate_content(prompt)
        narrative = response.text.strip()
        
        # Ensure proper structure
        if "INTRODUCTION:" not in narrative.upper() and "INTRODUCTION" not in narrative.upper():
            narrative = "INTRODUCTION:\n" + narrative
        
        return narrative
    except Exception as e:
        return f"Error generating narrative: {str(e)}"

