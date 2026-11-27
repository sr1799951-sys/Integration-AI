
"""Identify possible campaign-related complaints using corroborated evidence."""

from datetime import date
from itertools import combinations

import networkx as nx


DISCLAIMER = (
    "This complaint resembles multiple complaints in a "
    "transaction-connected group. It is an investigative "
    "candidate, not proof of shared ownership, common "
    "authorship, or fraud."
)


def detect_campaign_correlations(
    complaints: list[dict],
    ghost_link_findings: list[dict],
    fraud_dna_findings: list[dict],
    max_days: int = 3,
    min_similarity: float = 0.25,
    min_anchor_matches: int = 2,
) -> list[dict]:

    if max_days < 0:
        raise ValueError("max_days cannot be negative")

    if not 0.0 <= min_similarity <= 1.0:
        raise ValueError("min_similarity must be between 0 and 1")

    if min_anchor_matches < 1:
        raise ValueError("min_anchor_matches must be at least 1")

    complaint_map = {
        item["complaint_id"]: item
        for item in complaints
        if item.get("complaint_id") and item.get("date")
    }

    # Build message similarity lookup.
    similarities = {}

    for finding in fraud_dna_findings:
        ids = finding.get("complaint_ids", [])

        if len(ids) != 2:
            continue

        score = float(finding.get("similarity_score", 0.0))

        if not 0.0 <= score <= 1.0:
            continue

        if score < min_similarity:
            continue

        key = frozenset(ids)

        similarities[key] = max(
            similarities.get(key, 0.0),
            score,
        )

    # Build transaction-connected anchor groups.
    anchor_graph = nx.Graph()

    for finding in ghost_link_findings:
        ids = {
            item
            for item in finding.get("complaint_ids", [])
            if item in complaint_map
        }

        if len(ids) < 2:
            continue

        anchor_graph.add_edges_from(combinations(sorted(ids), 2))

    anchor_groups = [
        sorted(group)
        for group in nx.connected_components(anchor_graph)
        if len(group) >= 2
    ]

    results = []

    for anchor_ids in sorted(anchor_groups):

        anchor_dates = {
            item: date.fromisoformat(complaint_map[item]["date"])
            for item in anchor_ids
        }

        for candidate_id, candidate in complaint_map.items():

            if candidate_id in anchor_ids:
                continue

            candidate_date = date.fromisoformat(candidate["date"])

            matching_anchors = []
            matching_scores = []
            date_gaps = {}

            for anchor_id in anchor_ids:

                similarity = similarities.get(
                    frozenset((candidate_id, anchor_id))
                )

                if similarity is None:
                    continue

                day_gap = abs(
                    (candidate_date - anchor_dates[anchor_id]).days
                )

                if day_gap > max_days:
                    continue

                matching_anchors.append(anchor_id)
                matching_scores.append(similarity)
                date_gaps[anchor_id] = day_gap

            if len(matching_anchors) < min_anchor_matches:
                continue

            results.append({
                "signal": "CORROBORATED_CAMPAIGN_CANDIDATE",
                "status": "PROVISIONAL",
                "candidate_complaint_id": candidate_id,
                "anchor_complaint_ids": anchor_ids,
                "matching_anchor_ids": sorted(matching_anchors),
                "matching_anchor_count": len(matching_anchors),

                "message_similarity": round(
                    max(matching_scores), 4
                ),

                "evidence": {
                    "message_similarity": round(
                        max(matching_scores), 4
                    ),
                    "matching_anchor_count": len(matching_anchors),
                    "date_gap_by_anchor": date_gaps,
                    "shared_identifiers": [],
                    "transaction_link": False,
                },

                "requires_human_review": True,
                "max_days": max_days,
                "disclaimer": DISCLAIMER,
            })

    return sorted(
        results,
        key=lambda item: (
            item["anchor_complaint_ids"],
            item["candidate_complaint_id"],
        ),
    )
