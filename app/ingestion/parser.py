"""
Ingestion module for parsing and validating SAR JSON files.
"""
import json
from typing import Dict, List, Tuple, Optional
from datetime import datetime


def parse_sar_json(file_content: str) -> Tuple[Optional[Dict], Optional[str]]:
    """
    Parse and validate uploaded SAR JSON file.
    Handles both single case objects and arrays of cases.
    
    Args:
        file_content: JSON file content as string
        
    Returns:
        Tuple of (parsed_data, error_message)
        If successful: (data_dict, None)
        If failed: (None, error_string)
    """
    try:
        data = json.loads(file_content)
        
        # Handle array of cases - take first case
        if isinstance(data, list):
            if len(data) == 0:
                return None, "JSON array is empty"
            data = data[0]  # Use first case
        
        # Validate basic structure
        if not isinstance(data, dict):
            return None, "JSON must be a dictionary/object or array of objects"
        
        # Check for required top-level fields
        if "SuspiciousActivityInformation" not in data:
            return None, "Missing 'SuspiciousActivityInformation' field"
        
        sai = data.get("SuspiciousActivityInformation", {})
        
        # Validate required fields
        required_fields = [
            "26_AmountInvolved",
            "27_DateOrDateRange",
            "39_ProductTypesInvolved",
            "40_InstrumentTypesInvolved"
        ]
        
        missing_fields = [f for f in required_fields if f not in sai]
        if missing_fields:
            return None, f"Missing required fields: {', '.join(missing_fields)}"
        
        # Validate activities structure
        if "activities" not in data:
            return None, "Missing 'activities' field"
        
        if not isinstance(data["activities"], list) or len(data["activities"]) == 0:
            return None, "Activities must be a non-empty list"
        
        # Validate each activity
        for idx, activity in enumerate(data["activities"]):
            if not isinstance(activity, dict):
                return None, f"Activity {idx} must be a dictionary"
            
            if "categories" not in activity:
                return None, f"Activity {idx} missing 'categories' field"
            
            if "transactions" not in activity:
                return None, f"Activity {idx} missing 'transactions' field"
            
            if not isinstance(activity["transactions"], list) or len(activity["transactions"]) == 0:
                return None, f"Activity {idx} must have at least one transaction"
        
        return data, None
        
    except json.JSONDecodeError as e:
        return None, f"Invalid JSON format: {str(e)}"
    except Exception as e:
        return None, f"Error parsing file: {str(e)}"


def extract_case_info(sar_data: Dict) -> Dict:
    """
    Extract key information from SAR data for narrative generation.
    
    Args:
        sar_data: Parsed SAR JSON data
        
    Returns:
        Dictionary with extracted case information
    """
    sai = sar_data.get("SuspiciousActivityInformation", {})
    
    # Extract amount information
    amount_info = sai.get("26_AmountInvolved", {})
    amount = amount_info.get("amount_usd", 0)
    no_amount = amount_info.get("no_amount", False)
    
    # Extract date range
    date_range = sai.get("27_DateOrDateRange", {})
    date_from = date_range.get("from", "")
    date_to = date_range.get("to", "")
    
    # Extract cumulative amount
    cumulative_amount = sai.get("28_CumulativeAmount", "")
    
    # Extract suspicious activity categories (29-38)
    categories = {}
    for i in range(29, 39):
        category_name = {
            29: "Structuring",
            30: "TerroristFinancing",
            31: "Fraud",
            32: "Casinos",
            33: "MoneyLaundering",
            34: "IdentificationDocumentation",
            35: "OtherSuspiciousActivities",
            36: "Insurance",
            37: "SecuritiesFuturesOptions",
            38: "MortgageFraud"
        }.get(i, "")
        
        if category_name:
            key = f"{i}_{category_name}"
            categories[category_name] = sai.get(key, [])
    
    # Extract product and instrument types
    product_types = sai.get("39_ProductTypesInvolved", [])
    instrument_types = sai.get("40_InstrumentTypesInvolved", [])
    
    # Extract activities
    activities = sar_data.get("activities", [])
    
    return {
        "case_id": sar_data.get("case_id", "unknown"),
        "amount": amount,
        "no_amount": no_amount,
        "date_from": date_from,
        "date_to": date_to,
        "cumulative_amount": cumulative_amount,
        "categories": categories,
        "product_types": product_types,
        "instrument_types": instrument_types,
        "activities": activities,
        "full_data": sar_data
    }

