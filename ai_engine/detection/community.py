
"""Weighted community detection over complaint relationships."""

import networkx as nx
from itertools import combinations


ENTITY_WEIGHTS = {
    "UPI": 2.0,
    "PHONE": 1.5,
    "DEVICE": 0.5,
    "BANK_ACCOUNT": 0.0,
}

COMMON_SINK_WEIGHT = 3.0


def _entity_weight(finding: dict) -> float:
    """Get relationship weight using the actual finding schema."""

    entity_type = finding.get("entity_type")

    # Fallback: extract type from canonical entity ID.
    if not entity_type:
        entity_id = finding.get("entity_id", "")
        entity_type = entity_id.split(":", 1)[0]

    return ENTITY_WEIGHTS.get(str(entity_type).upper(), 0.5)


def detect_communities(
    shared_entities: list[dict],
    ghost_link_findings: list[dict],
    min_size: int = 2,
    resolution: float = 1.0,
) -> list[dict]:
    """Group complaints using weighted Louvain community detection."""

    if min_size < 1:
        raise ValueError("min_size must be at least 1")

    if resolution <= 0:
        raise ValueError("resolution must be greater than 0")

    graph = nx.Graph()

    # Connect complaints using meaningful shared identifiers.
    for finding in shared_entities:
        weight = _entity_weight(finding)

        # A mentioned bank account alone is not enough to
        # establish a complaint-network relationship.
        if weight <= 0:
            continue

        complaint_ids = sorted(
            set(finding.get("complaint_ids", []))
        )

        for complaint_id in complaint_ids:
            graph.add_node(complaint_id)

        for first, second in combinations(complaint_ids, 2):
            if graph.has_edge(first, second):
                graph[first][second]["weight"] += weight
            else:
                graph.add_edge(
                    first,
                    second,
                    weight=weight,
                    relationship="SHARED_ENTITY",
                )

    # Transaction paths reaching the same destination are
    # stronger evidence of a possible financial connection.
    for finding in ghost_link_findings:
        complaint_ids = sorted(
            set(finding.get("complaint_ids", []))
        )

        for complaint_id in complaint_ids:
            graph.add_node(complaint_id)

        for first, second in combinations(complaint_ids, 2):
            if graph.has_edge(first, second):
                graph[first][second]["weight"] += (
                    COMMON_SINK_WEIGHT
                )
            else:
                graph.add_edge(
                    first,
                    second,
                    weight=COMMON_SINK_WEIGHT,
                    relationship="COMMON_SINK",
                )

    if graph.number_of_edges() == 0:
        return []

    communities = nx.community.louvain_communities(
        graph,
        weight="weight",
        resolution=resolution,
        seed=42,
    )

    findings = []

    for index, members in enumerate(
        sorted(communities, key=lambda group: min(group)),
        start=1,
    ):
        complaint_ids = sorted(members)

        if len(complaint_ids) < min_size:
            continue

        findings.append({
            "cluster_id": f"KC-{index:04d}",
            "complaint_ids": complaint_ids,
            "complaint_count": len(complaint_ids),
            "algorithm": "LOUVAIN",
            "signal": "CONNECTED_COMPLAINT_COMMUNITY",
            "disclaimer": (
                "Community membership indicates network connectivity, "
                "not proof of fraud or common ownership."
            ),
        })

    return findings
