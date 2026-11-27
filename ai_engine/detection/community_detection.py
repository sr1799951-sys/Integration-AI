"""Louvain community detection on an undirected projection."""

import networkx as nx


def detect_communities(graph: nx.MultiDiGraph, seed: int = 42) -> list[list[str]]:
    projected = nx.Graph()
    projected.add_nodes_from(graph.nodes(data=True))
    for source, target, data in graph.edges(data=True):
        if source == target:
            continue
        weight = 1.0 if data.get("relation") == "MENTIONS" else float(data.get("amount", 1.0))
        if projected.has_edge(source, target):
            projected[source][target]["weight"] += weight
        else:
            projected.add_edge(source, target, weight=weight)

    if projected.number_of_nodes() == 0:
        return []
    communities = nx.community.louvain_communities(projected, weight="weight", seed=seed)
    return [sorted(map(str, group)) for group in communities]
