"""
Evaluation metrics for SAR narratives.
Implements multiple scoring criteria as specified in requirements.
"""

import re
from typing import Dict, List, Tuple
from datetime import datetime


def check_5ws_how(narrative: str) -> Dict[str, bool]:
    """
    Check if narrative includes 5 Ws + How.

    Returns:
        Dictionary with boolean flags for each element
    """
    narrative_lower = narrative.lower()

    # Who - look for subject references
    who_indicators = [
        r"\bsubject\b",
        r"\bcustomer\b",
        r"\baccount holder\b",
        r"\bindividual\b",
        r"\bentity\b",
        r"\bparty\b",
    ]
    has_who = any(re.search(ind, narrative_lower) for ind in who_indicators)

    # What - look for activity descriptions
    what_indicators = [
        r"\btransaction\b",
        r"\bactivity\b",
        r"\btransfer\b",
        r"\bwire\b",
        r"\bdeposit\b",
        r"\bwithdrawal\b",
    ]
    has_what = any(re.search(ind, narrative_lower) for ind in what_indicators)

    # When - look for dates
    date_patterns = [
        r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b",  # MM/DD/YYYY
        r"\b(january|february|march|april|may|june|july|august|september|october|november|december)\s+\d{1,2},?\s+\d{4}\b",
        r"\b\d{4}\b",  # Year
    ]
    has_when = any(re.search(pattern, narrative_lower) for pattern in date_patterns)

    # Where - look for location references (optional, may not always be present)
    where_indicators = [
        r"\baccount\b",
        r"\bbank\b",
        r"\bfinancial institution\b",
        r"\blocation\b",
        r"\baddress\b",
    ]
    has_where = any(re.search(ind, narrative_lower) for ind in where_indicators)

    # Why - look for suspicious/reason indicators
    why_indicators = [
        r"\bsuspicious\b",
        r"\bunusual\b",
        r"\bpattern\b",
        r"\breason\b",
        r"\bwarrants\b",
        r"\bindicator\b",
        r"\bconsistent with\b",
        r"\bsuggests\b",
    ]
    has_why = any(re.search(ind, narrative_lower) for ind in why_indicators)

    # How - look for method/process descriptions
    how_indicators = [
        r"\bvia\b",
        r"\bthrough\b",
        r"\busing\b",
        r"\bmethod\b",
        r"\bprocess\b",
        r"\bconducted\b",
        r"\binitiated\b",
        r"\bprocessed\b",
    ]
    has_how = any(re.search(ind, narrative_lower) for ind in how_indicators)

    return {
        "who": has_who,
        "what": has_what,
        "when": has_when,
        "where": has_where,
        "why": has_why,
        "how": has_how,
    }


def calculate_completeness_score(ws_check: Dict[str, bool]) -> float:
    """Calculate completeness score based on 5 Ws + How."""
    total = len(ws_check)
    present = sum(1 for v in ws_check.values() if v)
    return present / total if total > 0 else 0.0


def check_fincen_structure(narrative: str) -> Dict[str, bool]:
    """
    Check if narrative follows FinCEN structure (Introduction, Body, Conclusion).

    Returns:
        Dictionary with structure flags
    """
    narrative_upper = narrative.upper()

    has_intro = "INTRODUCTION" in narrative_upper or "INTRO" in narrative_upper
    has_body = "BODY" in narrative_upper
    has_conclusion = "CONCLUSION" in narrative_upper or "CONCLUS" in narrative_upper

    return {
        "has_introduction": has_intro,
        "has_body": has_body,
        "has_conclusion": has_conclusion,
    }


def calculate_structure_score(structure_check: Dict[str, bool]) -> float:
    """Calculate regulatory alignment score."""
    total = len(structure_check)
    present = sum(1 for v in structure_check.values() if v)
    return present / total if total > 0 else 0.0


def check_json_fidelity(narrative: str, case_info: Dict) -> float:
    """
    Check accuracy and fidelity to JSON fields.

    Returns:
        Score between 0 and 1
    """
    narrative_lower = narrative.lower()
    score = 0.0
    total_checks = 0

    # Check for amount mention
    amount = case_info.get("amount", 0)
    if amount > 0:
        total_checks += 1
        # Look for amount references
        amount_str = f"${amount:,.0f}".lower().replace(",", "")
        if amount_str in narrative_lower or str(int(amount)) in narrative_lower:
            score += 1.0

    # Check for date range mention
    date_from = case_info.get("date_from", "")
    date_to = case_info.get("date_to", "")
    if date_from and date_to:
        total_checks += 1
        # Check if dates appear in narrative
        date_from_clean = date_from.replace("/", " ").lower()
        date_to_clean = date_to.replace("/", " ").lower()
        if date_from_clean in narrative_lower or date_to_clean in narrative_lower:
            score += 1.0

    # Check for category mentions
    categories = case_info.get("categories", {})
    active_categories = [k for k, v in categories.items() if v]
    if active_categories:
        total_checks += 1
        category_mentions = sum(
            1 for cat in active_categories if cat.lower() in narrative_lower
        )
        score += category_mentions / len(active_categories) if active_categories else 0

    # Check for product/instrument types
    product_types = case_info.get("product_types", [])
    instrument_types = case_info.get("instrument_types", [])

    if product_types:
        total_checks += 1
        product_mentions = sum(
            1 for pt in product_types if pt.lower() in narrative_lower
        )
        score += product_mentions / len(product_types) if product_types else 0

    if instrument_types:
        total_checks += 1
        instrument_mentions = sum(
            1 for it in instrument_types if it.lower() in narrative_lower
        )
        score += instrument_mentions / len(instrument_types) if instrument_types else 0

    return score / total_checks if total_checks > 0 else 0.0


def calculate_readability_score(narrative: str) -> float:
    """
    Calculate readability/linguistic quality score.
    Simple heuristic based on sentence structure and length.

    Returns:
        Score between 0 and 1
    """
    sentences = re.split(r"[.!?]+", narrative)
    sentences = [s.strip() for s in sentences if s.strip()]

    if not sentences:
        return 0.0

    # Check average sentence length (good: 15-25 words)
    word_counts = [len(s.split()) for s in sentences]
    avg_length = sum(word_counts) / len(word_counts) if word_counts else 0

    # Score based on optimal range
    if 15 <= avg_length <= 25:
        length_score = 1.0
    elif 10 <= avg_length < 15 or 25 < avg_length <= 30:
        length_score = 0.7
    elif 5 <= avg_length < 10 or 30 < avg_length <= 40:
        length_score = 0.5
    else:
        length_score = 0.3

    # Check for variety in sentence structure
    variety_score = (
        min(len(set(word_counts)) / len(word_counts), 1.0) if word_counts else 0.5
    )

    # Check for professional language (no excessive exclamation, proper capitalization)
    professional_score = 1.0
    if narrative.count("!") > len(sentences) * 0.1:  # Too many exclamations
        professional_score -= 0.2
    if narrative.count("???") > 0:  # Unprofessional
        professional_score -= 0.3

    return length_score * 0.4 + variety_score * 0.3 + professional_score * 0.3


def calculate_clarity_coherence(narrative: str) -> float:
    """
    Calculate clarity and coherence score.

    Returns:
        Score between 0 and 1
    """
    # Check for logical flow indicators
    transition_words = [
        "first",
        "second",
        "third",
        "then",
        "next",
        "finally",
        "furthermore",
        "additionally",
        "moreover",
        "however",
        "therefore",
        "consequently",
        "based on",
        "as a result",
    ]

    narrative_lower = narrative.lower()
    transitions_found = sum(1 for word in transition_words if word in narrative_lower)
    transition_score = min(
        transitions_found / 3.0, 1.0
    )  # At least 3 transitions is good

    # Check for repetition (bad for coherence)
    words = narrative_lower.split()
    if len(words) > 0:
        unique_ratio = len(set(words)) / len(words)
        repetition_score = min(unique_ratio * 1.2, 1.0)  # Prefer more unique words
    else:
        repetition_score = 0.5

    # Check for paragraph structure
    paragraphs = narrative.split("\n\n")
    paragraph_score = 1.0 if len(paragraphs) >= 3 else len(paragraphs) / 3.0

    return transition_score * 0.4 + repetition_score * 0.3 + paragraph_score * 0.3


def evaluate_narrative(narrative: str, case_info: Dict) -> Dict[str, float]:
    """
    Comprehensive narrative evaluation.

    Args:
        narrative: Generated narrative text
        case_info: Original case information for fidelity checking

    Returns:
        Dictionary with all metric scores
    """
    # 5 Ws + How completeness
    ws_check = check_5ws_how(narrative)
    completeness = calculate_completeness_score(ws_check)

    # FinCEN structure alignment
    structure_check = check_fincen_structure(narrative)
    structure_score = calculate_structure_score(structure_check)

    # JSON fidelity
    fidelity = check_json_fidelity(narrative, case_info)

    # Readability
    readability = calculate_readability_score(narrative)

    # Clarity and coherence
    clarity = calculate_clarity_coherence(narrative)

    # Overall score (weighted average)
    overall = (
        completeness * 0.25
        + structure_score * 0.20
        + fidelity * 0.25
        + readability * 0.15
        + clarity * 0.15
    )

    return {
        "completeness": round(completeness, 3),
        "regulatory_alignment": round(structure_score, 3),
        "accuracy_fidelity": round(fidelity, 3),
        "readability": round(readability, 3),
        "clarity_coherence": round(clarity, 3),
        "overall_score": round(overall, 3),
        "ws_details": ws_check,
        "structure_details": structure_check,
    }
