"""
Template-Based Natural Language Generation (NLG) approach for SAR narratives.
Uses predefined templates based on suspicious activity categories.
"""
from typing import Dict, List
from datetime import datetime


def format_amount(amount: float) -> str:
    """Format amount as currency string."""
    if amount >= 1000000:
        return f"${amount/1000000:.2f} million"
    elif amount >= 1000:
        return f"${amount/1000:.1f} thousand"
    else:
        return f"${amount:,.2f}"


def format_date(date_str: str) -> str:
    """Format date string for narrative."""
    try:
        dt = datetime.strptime(date_str, "%m/%d/%Y")
        return dt.strftime("%B %d, %Y")
    except:
        return date_str


def get_category_description(category_name: str, values: List[str]) -> str:
    """Get description for a suspicious activity category."""
    if not values:
        return ""
    
    descriptions = {
        "Structuring": f"The activity involved structuring, specifically: {', '.join(values)}.",
        "Fraud": f"Fraud indicators were present, including: {', '.join(values)}.",
        "MoneyLaundering": f"Money laundering patterns were observed: {', '.join(values)}.",
        "TerroristFinancing": f"Potential terrorist financing indicators: {', '.join(values)}.",
        "Casinos": f"Casino-related suspicious activity: {', '.join(values)}.",
        "IdentificationDocumentation": f"Identification/documentation issues: {', '.join(values)}.",
        "OtherSuspiciousActivities": f"Other suspicious activities: {', '.join(values)}.",
        "Insurance": f"Insurance-related suspicious activity: {', '.join(values)}.",
        "SecuritiesFuturesOptions": f"Securities/futures/options suspicious activity: {', '.join(values)}.",
        "MortgageFraud": f"Mortgage fraud indicators: {', '.join(values)}."
    }
    
    return descriptions.get(category_name, f"{category_name}: {', '.join(values)}.")


def generate_introduction(case_info: Dict) -> str:
    """Generate introduction section."""
    categories = case_info.get("categories", {})
    active_categories = [k for k, v in categories.items() if v]
    
    if not active_categories:
        activity_type = "suspicious financial activity"
    elif len(active_categories) == 1:
        activity_type = active_categories[0].lower()
    else:
        activity_type = " and ".join(active_categories[:-1]) + f" and {active_categories[-1]}".lower()
    
    amount = case_info.get("amount", 0)
    date_from = format_date(case_info.get("date_from", ""))
    date_to = format_date(case_info.get("date_to", ""))
    
    intro = f"This Suspicious Activity Report (SAR) is filed to report suspected {activity_type} "
    
    if amount > 0:
        intro += f"involving approximately {format_amount(amount)} "
    
    intro += f"between {date_from} and {date_to}."
    
    return intro


def generate_body(case_info: Dict) -> str:
    """Generate body section with detailed transaction information."""
    body_parts = []
    
    # Date range and total amount
    date_from = format_date(case_info.get("date_from", ""))
    date_to = format_date(case_info.get("date_to", ""))
    amount = case_info.get("amount", 0)
    
    body_parts.append(f"Between {date_from} and {date_to}, the subject engaged in a pattern of suspicious transactions.")
    
    if amount > 0:
        body_parts.append(f"The total amount involved is approximately {format_amount(amount)}.")
    
    # Categories description
    categories = case_info.get("categories", {})
    for cat_name, values in categories.items():
        if values:
            body_parts.append(get_category_description(cat_name, values))
    
    # Product and instrument types
    product_types = case_info.get("product_types", [])
    instrument_types = case_info.get("instrument_types", [])
    
    if product_types:
        body_parts.append(f"The transactions involved the following product types: {', '.join(product_types)}.")
    
    if instrument_types:
        body_parts.append(f"The following instrument types were used: {', '.join(instrument_types)}.")
    
    # Detailed transactions
    activities = case_info.get("activities", [])
    body_parts.append("\nDetailed Transaction Information:")
    
    for act_idx, activity in enumerate(activities, 1):
        transactions = activity.get("transactions", [])
        
        if transactions:
            body_parts.append(f"\nActivity {act_idx}:")
            
            for tx_idx, tx in enumerate(transactions, 1):
                timestamp = tx.get("timestamp", "")
                amount = tx.get("amount_usd", 0)
                product = tx.get("product_type", "")
                instrument = tx.get("instrument_type", "")
                notes = tx.get("notes", "")
                
                # Parse timestamp
                try:
                    dt = datetime.strptime(timestamp, "%m/%d/%Y %H:%M:%S")
                    time_str = dt.strftime("%B %d, %Y at %I:%M %p")
                except:
                    time_str = timestamp
                
                tx_desc = f"  Transaction {tx_idx}: On {time_str}, a {instrument.lower()} "
                tx_desc += f"of {format_amount(amount)} was processed"
                
                if product:
                    tx_desc += f" involving {product.lower()}"
                
                if notes:
                    tx_desc += f". Note: {notes}"
                else:
                    tx_desc += "."
                
                body_parts.append(tx_desc)
    
    return "\n".join(body_parts)


def generate_conclusion(case_info: Dict) -> str:
    """Generate conclusion section."""
    categories = case_info.get("categories", {})
    active_categories = [k for k, v in categories.items() if v]
    
    conclusion = "Based on the pattern of transactions observed, this activity warrants filing a SAR. "
    
    if "Structuring" in active_categories:
        conclusion += "The transactions demonstrate structuring behavior designed to avoid Currency Transaction Report (CTR) reporting requirements. "
    
    if "MoneyLaundering" in active_categories:
        conclusion += "The activity exhibits characteristics consistent with money laundering. "
    
    if "Fraud" in active_categories:
        conclusion += "Fraud indicators are present in the transaction patterns. "
    
    conclusion += "The suspicious nature of these transactions and their potential connection to illicit financial activity require regulatory reporting."
    
    return conclusion


def generate_narrative_nlg(case_info: Dict) -> str:
    """
    Generate SAR narrative using Template-Based NLG approach.
    
    Args:
        case_info: Extracted case information from ingestion
        
    Returns:
        Generated narrative string
    """
    introduction = generate_introduction(case_info)
    body = generate_body(case_info)
    conclusion = generate_conclusion(case_info)
    
    narrative = f"""INTRODUCTION:
{introduction}

BODY:
{body}

CONCLUSION:
{conclusion}"""
    
    return narrative

