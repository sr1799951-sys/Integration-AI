
"""Stable public entry point for the Kavach-Net AI package."""

from ai_engine.preprocessing.cleaning import normalise_complaints
from ai_engine.schemas.input_schema import validate_records
from ai_engine.schemas.output_schema import empty_result
from ai_engine.core.graph_builder import build_graph
from ai_engine.core.graph_integrity import (
    audit_graph,
    GraphIntegrityError,
)
from ai_engine.detection.shared_entity import find_shared_entities
from ai_engine.detection.ghost_link import detect_common_sinks
from ai_engine.intelligence.alert_generator import (
    generate_alerts,
    generate_provisional_alerts,
)
from ai_engine.integration.adapter import to_json_compatible
from ai_engine.intelligence.fraud_dna import detect_fraud_dna
from ai_engine.intelligence.early_warning import detect_daily_surge
from ai_engine.detection.community import detect_communities
from ai_engine.detection.campaign_correlation import (
    detect_campaign_correlations,
)
from ai_engine.intelligence.campaign_extension import (
    evaluate_campaign_extension,
)


class KavachEngine:
    """Main public interface for the Kavach-Net detection engine."""

    def analyze(
        self,
        complaints: list[dict],
        transactions: list[dict],
        campaign_evidence_by_candidate: dict | None = None,
    ) -> dict:
        """Analyse complaint and transaction records."""

        if campaign_evidence_by_candidate is None:
            campaign_evidence_by_candidate = {}

        if not isinstance(campaign_evidence_by_candidate, dict):
            raise ValueError(
                "campaign_evidence_by_candidate must be a dictionary"
            )

        # 1. Validate input records.
        validate_records(complaints, transactions)

        # 2. Normalize complaint identifiers.
        cleaned_complaints = normalise_complaints(complaints)

        # 3. Build the graph.
        graph = build_graph(cleaned_complaints, transactions)

        # 4. Audit graph integrity before detection.
        integrity_report = audit_graph(graph)

        if not integrity_report["is_valid"]:
            raise GraphIntegrityError(
                "Graph integrity audit failed: "
                + "; ".join(integrity_report["errors"])
            )

        # 5. Initialize output.
        result = empty_result(
            len(cleaned_complaints),
            len(transactions),
        )

        # 6. Run detection modules.
        shared = find_shared_entities(graph)

        ghost_links = detect_common_sinks(
            graph,
            max_hops=3,
        )

        fraud_dna = detect_fraud_dna(
            cleaned_complaints,
            threshold=0.25,
        )

        communities = detect_communities(
            shared_entities=shared,
            ghost_link_findings=ghost_links,
            min_size=2,
        )

        # 7. Identify provisional campaign candidates.
        campaign_candidates = detect_campaign_correlations(
            complaints=cleaned_complaints,
            ghost_link_findings=ghost_links,
            fraud_dna_findings=fraud_dna,
            max_days=3,
            min_similarity=0.50,
            min_anchor_matches=2,
        )

        # 8. Generate explainable alerts.
        alerts = generate_alerts(
            ghost_link_findings=ghost_links,
            shared_entities=shared,
            fraud_dna_findings=fraud_dna,
            communities=communities,
        )

        provisional_alerts = generate_provisional_alerts(
            campaign_candidates
        )

        # 9. Evaluate campaign extension evidence.
        campaign_extension_assessments = []

        for candidate in campaign_candidates:
            candidate_id = candidate["candidate_complaint_id"]

            evidence = campaign_evidence_by_candidate.get(
                candidate_id,
                [],
            )

            campaign_extension_assessments.append(
                evaluate_campaign_extension(
                    candidate=candidate,
                    corroborating_evidence=evidence,
                    complaints=cleaned_complaints,
                    transactions=transactions,
                )
            )

        # 10. Run early-warning detection.
        early_warnings = detect_daily_surge(
            cleaned_complaints,
            window_days=7,
            surge_multiplier=2.0,
            min_daily_complaints=3,
        )

        # 11. Update summary.
        summary = result["summary"]

        summary["graph_nodes"] = graph.number_of_nodes()
        summary["graph_edges"] = graph.number_of_edges()
        summary["clusters_found"] = len(communities)
        summary["shared_entities_found"] = len(shared)
        summary["ghost_link_findings"] = len(ghost_links)
        summary["alerts_generated"] = len(alerts)
        summary["provisional_alerts_generated"] = len(
            provisional_alerts
        )
        summary["early_warnings_found"] = len(early_warnings)
        summary["campaign_candidates_found"] = len(
            campaign_candidates
        )
        summary["campaign_extension_assessments"] = len(
            campaign_extension_assessments
        )

        # 12. Attach detection results.
        result["alerts"] = alerts
        result["provisional_alerts"] = provisional_alerts

        result["campaign_extension_assessments"] = (
            campaign_extension_assessments
        )

        # 13. Attach diagnostics.
        result["diagnostics"].append({
            "module": "graph_integrity",
            "report": integrity_report,
        })

        result["diagnostics"].append({
            "module": "shared_entity",
            "shared_entities": shared,
        })

        result["diagnostics"].append({
            "module": "ghost_link",
            "common_sink_findings": ghost_links,
        })

        result["diagnostics"].append({
            "module": "fraud_dna",
            "similar_message_findings": fraud_dna,
        })

        result["diagnostics"].append({
            "module": "early_warning",
            "daily_surge_findings": early_warnings,
        })

        result["diagnostics"].append({
            "module": "community_detection",
            "communities": communities,
        })

        result["diagnostics"].append({
            "module": "campaign_correlation",
            "candidates": campaign_candidates,
        })

        result["diagnostics"].append({
            "module": "campaign_extension",
            "assessments": campaign_extension_assessments,
        })

        return to_json_compatible(result)
