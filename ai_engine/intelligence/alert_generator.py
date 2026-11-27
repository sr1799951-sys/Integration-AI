
"""Generate explainable confirmed and provisional investigation alerts."""

from itertools import combinations

from ai_engine.intelligence.risk_scoring import calculate_risk


def _collect_transaction_evidence(ghost_link_findings: list[dict]) -> list[dict]:
    """Extract unique transaction records from Ghost-Link path evidence."""

    transactions_by_id = {}

    for finding in ghost_link_findings:
        paths = finding.get("paths", {})

        for path_records in paths.values():
            for path_record in path_records:
                for transaction in path_record.get("transactions", []):
                    transaction_id = transaction.get("transaction_id")

                    if transaction_id is None:
                        continue

                    transactions_by_id[transaction_id] = transaction

    return [
        transactions_by_id[key]
        for key in sorted(transactions_by_id)
    ]


def generate_alerts(
    ghost_link_findings: list[dict],
    shared_entities: list[dict],
    fraud_dna_findings: list[dict] | None = None,
    communities: list[dict] | None = None,
) -> list[dict]:
    """Generate alerts from detected complaint relationships."""

    fraud_dna_findings = fraud_dna_findings or []

    if communities is None:
        return _generate_pairwise_alerts(
            ghost_link_findings,
            shared_entities,
            fraud_dna_findings,
        )

    alerts = []

    for index, community in enumerate(communities, start=1):
        complaint_ids = sorted(set(community.get("complaint_ids", [])))

        if len(complaint_ids) < 2:
            continue

        complaint_set = set(complaint_ids)

        matching_ghost_links = [
            finding
            for finding in ghost_link_findings
            if complaint_set.issuperset(finding.get("complaint_ids", []))
            and len(finding.get("complaint_ids", [])) >= 2
        ]

        matching_entities = [
            finding
            for finding in shared_entities
            if complaint_set.issuperset(finding.get("complaint_ids", []))
            and len(finding.get("complaint_ids", [])) >= 2
        ]

        matching_fraud_dna = [
            finding
            for finding in fraud_dna_findings
            if len(finding.get("complaint_ids", [])) == 2
            and complaint_set.issuperset(finding.get("complaint_ids", []))
        ]

        max_similarity = max(
            (
                float(item.get("similarity_score", 0.0))
                for item in matching_fraud_dna
            ),
            default=0.0,
        )

        risk_signals = {
            "shared_entity": 1.0 if matching_entities else 0.0,
            "common_sink": 1.0 if matching_ghost_links else 0.0,
            "time_burst": 0.0,
            "message_similarity": max_similarity,
            "growth": 0.0,
        }

        risk = calculate_risk(risk_signals)

        shared_entity_ids = sorted({
            finding.get("entity_id")
            for finding in matching_entities
            if finding.get("entity_id")
        })

        common_sinks = sorted({
            finding.get("common_sink") or finding.get("sink")
            for finding in matching_ghost_links
            if finding.get("common_sink") or finding.get("sink")
        })

        transaction_evidence = _collect_transaction_evidence(
            matching_ghost_links
        )

        alerts.append({
            "alert_id": f"KA-{index:04d}",
            "alert_type": "POSSIBLE_SHARED_FINANCIAL_DESTINATION",
            "status": "CONFIRMED_NETWORK_PATTERN",
            "cluster_id": community.get("cluster_id"),
            "complaint_ids": complaint_ids,
            "complaint_count": len(complaint_ids),
            "risk_score": risk["risk_score"],
            "risk_level": risk["risk_level"],
            "risk_signals": risk_signals,
            "evidence": {
                "common_sink": (
                    common_sinks[0] if common_sinks else None
                ),
                "common_sinks": common_sinks,
                "shared_entities": shared_entity_ids,
                "shared_entity_ids": shared_entity_ids,
                "transactions": transaction_evidence,
                "ghost_link_findings": matching_ghost_links,
                "fraud_dna_findings": matching_fraud_dna,
                "signal_status": {
                    "shared_entity": (
                        "EVALUATED" if matching_entities else "NOT_DETECTED"
                    ),
                    "common_sink": (
                        "EVALUATED" if matching_ghost_links else "NOT_DETECTED"
                    ),
                    "time_burst": "NOT_EVALUATED",
                    "message_similarity": (
                        "EVALUATED" if matching_fraud_dna else "NOT_DETECTED"
                    ),
                    "growth": "NOT_EVALUATED",
                },
            },
            "explanation": (
                f"This group contains {len(complaint_ids)} complaints "
                "connected through shared entities or transaction "
                "destinations. The evidence supports further investigation."
            ),
            "requires_human_review": True,
            "disclaimer": (
                "Network connectivity is an investigative signal, not "
                "proof of fraud, common ownership, or common authorship. "
                "Risk scores are heuristic prioritisation scores, not "
                "probabilities of guilt."
            ),
        })

    return alerts


def _generate_pairwise_alerts(
    ghost_link_findings: list[dict],
    shared_entities: list[dict],
    fraud_dna_findings: list[dict],
) -> list[dict]:
    """Generate alerts for connected complaint pairs."""

    pair_evidence = {}

    for finding in ghost_link_findings:
        complaint_ids = sorted(set(finding.get("complaint_ids", [])))

        for first, second in combinations(complaint_ids, 2):
            key = (first, second)

            pair_evidence.setdefault(key, {
                "ghost_links": [],
                "shared_entities": [],
                "fraud_dna": [],
            })

            pair_evidence[key]["ghost_links"].append(finding)

    for finding in shared_entities:
        complaint_ids = sorted(set(finding.get("complaint_ids", [])))

        for first, second in combinations(complaint_ids, 2):
            key = (first, second)

            pair_evidence.setdefault(key, {
                "ghost_links": [],
                "shared_entities": [],
                "fraud_dna": [],
            })

            pair_evidence[key]["shared_entities"].append(finding)

    for finding in fraud_dna_findings:
        complaint_ids = sorted(set(finding.get("complaint_ids", [])))

        if len(complaint_ids) != 2:
            continue

        key = tuple(complaint_ids)

        pair_evidence.setdefault(key, {
            "ghost_links": [],
            "shared_entities": [],
            "fraud_dna": [],
        })

        pair_evidence[key]["fraud_dna"].append(finding)

    alerts = []

    for index, (pair, evidence) in enumerate(
        sorted(pair_evidence.items()),
        start=1,
    ):
        ghost_links = evidence["ghost_links"]
        entities = evidence["shared_entities"]
        fraud_dna = evidence["fraud_dna"]

        if not ghost_links and not entities:
            continue

        max_similarity = max(
            (
                float(item.get("similarity_score", 0.0))
                for item in fraud_dna
            ),
            default=0.0,
        )

        risk_signals = {
            "shared_entity": 1.0 if entities else 0.0,
            "common_sink": 1.0 if ghost_links else 0.0,
            "time_burst": 0.0,
            "message_similarity": max_similarity,
            "growth": 0.0,
        }

        risk = calculate_risk(risk_signals)

        pair_shared_entities = sorted({
            item.get("entity_id")
            for item in entities
            if item.get("entity_id")
        })

        pair_common_sinks = sorted({
            finding.get("common_sink") or finding.get("sink")
            for finding in ghost_links
            if finding.get("common_sink") or finding.get("sink")
        })

        transaction_evidence = _collect_transaction_evidence(
            ghost_links
        )

        alerts.append({
            "alert_id": f"KA-{index:04d}",
            "alert_type": "POSSIBLE_SHARED_FINANCIAL_DESTINATION",
            "status": "CONFIRMED_NETWORK_PATTERN",
            "complaint_ids": list(pair),
            "complaint_count": 2,
            "risk_score": risk["risk_score"],
            "risk_level": risk["risk_level"],
            "risk_signals": risk_signals,
            "evidence": {
                "common_sink": (
                    pair_common_sinks[0] if pair_common_sinks else None
                ),
                "common_sinks": pair_common_sinks,
                "shared_entities": pair_shared_entities,
                "shared_entity_ids": pair_shared_entities,
                "transactions": transaction_evidence,
                "ghost_link_findings": ghost_links,
                "fraud_dna_findings": fraud_dna,
            },
            "explanation": (
                f"Complaints {pair[0]} and {pair[1]} share "
                "network evidence that warrants investigation."
            ),
            "requires_human_review": True,
            "disclaimer": (
                "This is an investigative lead, not proof of fraud "
                "or common ownership."
            ),
        })

    return alerts


def generate_provisional_alerts(
    campaign_candidates: list[dict],
) -> list[dict]:
    """Generate review-only alerts for possible campaign extensions."""

    alerts = []

    for candidate in campaign_candidates:
        candidate_id = candidate.get("candidate_complaint_id")

        anchor_ids = sorted(set(
            candidate.get("anchor_complaint_ids", [])
        ))

        matching_anchor_ids = sorted(set(
            candidate.get("matching_anchor_ids", [])
        ))

        if not candidate_id or candidate_id in anchor_ids:
            continue

        similarity = float(
            candidate.get("message_similarity", 0.0)
        )

        alert_number = len(alerts) + 1

        alerts.append({
            "provisional_alert_id": f"KPC-{alert_number:04d}",
            "alert_type": "POSSIBLE_CAMPAIGN_EXTENSION",
            "status": "PROVISIONAL",
            "candidate_complaint_id": candidate_id,
            "anchor_complaint_ids": anchor_ids,
            "matching_anchor_ids": matching_anchor_ids,
            "matching_anchor_count": len(matching_anchor_ids),
            "message_similarity": round(similarity, 4),
            "max_days": candidate.get("max_days"),
            "evidence": {
                "signal": candidate.get("signal"),
                "message_similarity": round(similarity, 4),
                "matching_anchor_ids": matching_anchor_ids,
                "transaction_link_to_anchor_group_established": False,
                "missing_evidence": [
                    (
                        "A shared transaction destination connecting "
                        "the candidate to the anchor group has not "
                        "been established."
                    )
                ],
            },
            "explanation": (
                f"Complaint {candidate_id} has a similar message "
                f"to {len(matching_anchor_ids)} complaints in an "
                "existing transaction-connected group. "
                "Further investigation is required."
            ),
            "requires_human_review": True,
            "disclaimer": (
                "This is a provisional investigative lead, not a "
                "confirmed network membership or proof of fraud, "
                "common ownership, or common authorship. "
                "Message similarity alone is insufficient to "
                "establish a connection."
            ),
        })

    return alerts
