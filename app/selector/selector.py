"""
Narrative selector module.
Selects the best narrative based on evaluation scores.
"""
from typing import Dict, Tuple


def select_best_narrative(
    narrative_icl: str,
    narrative_nlg: str,
    metrics_icl: Dict[str, float],
    metrics_nlg: Dict[str, float]
) -> Tuple[str, str, Dict[str, float]]:
    """
    Select the best narrative based on evaluation metrics.
    
    Args:
        narrative_icl: ICL-generated narrative
        narrative_nlg: NLG-generated narrative
        metrics_icl: Evaluation metrics for ICL narrative
        metrics_nlg: Evaluation metrics for NLG narrative
        
    Returns:
        Tuple of (best_narrative, approach_name, best_metrics)
    """
    score_icl = metrics_icl.get("overall_score", 0.0)
    score_nlg = metrics_nlg.get("overall_score", 0.0)
    
    if score_icl >= score_nlg:
        return narrative_icl, "Few-Shot ICL", metrics_icl
    else:
        return narrative_nlg, "Template-Based NLG", metrics_nlg

