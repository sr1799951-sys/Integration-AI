
"""Output contract helpers."""

ENGINE_VERSION = "0.1.0"


def empty_result(
    complaints_analyzed: int,
    transactions_analyzed: int,
) -> dict:
    """Create a standard empty engine response."""

    return {
        "engine_version": ENGINE_VERSION,
        "status": "success",
        "summary": {
            "complaints_analyzed": complaints_analyzed,
            "transactions_analyzed": transactions_analyzed,
            "clusters_found": 0,
            "alerts_generated": 0,
            "provisional_alerts_generated": 0,
            "campaign_candidates_found": 0,
            "campaign_extension_assessments": 0,
            "shared_entities_found": 0,
            "ghost_link_findings": 0,
            "early_warnings_found": 0,
            "graph_nodes": 0,
            "graph_edges": 0,
        },
        "alerts": [],
        "provisional_alerts": [],
        "campaign_extension_assessments": [],
        "diagnostics": [],
    }
