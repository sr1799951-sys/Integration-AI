"""Find identifiers mentioned by more than one complaint."""

from collections import defaultdict
import networkx as nx


def find_shared_entities(graph: nx.MultiDiGraph) -> list[dict]:
    entity_to_complaints = defaultdict(set)

    for complaint, entity, edge_data in graph.edges(data=True):
        if edge_data.get("relation") != "MENTIONS":
            continue
        if graph.nodes[complaint].get("node_type") != "COMPLAINT":
            continue
        entity_to_complaints[entity].add(complaint)

    results = []
    for entity, complaint_ids in entity_to_complaints.items():
        if len(complaint_ids) > 1:
            results.append({
                "entity_id": entity,
                "entity_type": graph.nodes[entity].get("node_type"),
                "complaint_ids": sorted(complaint_ids),
                "complaint_count": len(complaint_ids),
            })
    return sorted(results, key=lambda item: (-item["complaint_count"], item["entity_id"]))
