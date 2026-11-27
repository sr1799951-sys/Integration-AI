
"""Ghost-Link detection using cached, bounded transaction-path analysis."""

from collections import deque
from itertools import combinations

import networkx as nx


def _transaction_edges(graph, node):
    """Return outgoing money-transfer edges only."""

    edges = []

    for _, neighbour, key, data in graph.out_edges(
        node, keys=True, data=True
    ):
        if data.get("relation") == "FORWARDED_TO":
            edges.append((neighbour, key, data))

    return edges


def _build_transaction_index(graph):
    """Build a reusable adjacency index of transaction edges."""

    adjacency = {}

    for source, destination, key, data in graph.edges(
        keys=True, data=True
    ):
        if data.get("relation") != "FORWARDED_TO":
            continue

        adjacency.setdefault(source, []).append(
            (destination, key, data)
        )

    return adjacency


def find_transaction_paths(
    graph: nx.MultiDiGraph,
    start: str,
    target: str,
    max_hops: int = 3,
) -> list[list[str]]:
    """Find bounded paths containing only transaction edges."""

    if max_hops < 1:
        raise ValueError("max_hops must be at least 1")

    if start not in graph or target not in graph:
        return []

    queue = deque([(start, [start], 0)])
    found = []

    while queue:
        current, path, hops = queue.popleft()

        if hops >= max_hops:
            continue

        for neighbour, _, _ in _transaction_edges(graph, current):
            if neighbour in path:
                continue

            next_path = path + [neighbour]

            if neighbour == target:
                found.append(next_path)
            else:
                queue.append((neighbour, next_path, hops + 1))

    return found


def _complaint_entities(graph, complaint_id):
    """Get typed entities directly mentioned by a complaint."""

    entities = []

    for _, entity_id, data in graph.out_edges(
        complaint_id, data=True
    ):
        if data.get("relation") == "MENTIONS":
            entities.append(entity_id)

    return entities


def _trace_from_entity(
    graph,
    start,
    max_hops,
    adjacency=None,
):
    """Trace bounded transaction paths and retain terminal destinations."""

    if adjacency is None:
        adjacency = _build_transaction_index(graph)

    queue = deque([(start, [start], [])])
    terminal_paths = {}

    while queue:
        current, node_path, transaction_path = queue.popleft()
        hops = len(transaction_path)

        outgoing = adjacency.get(current, [])

        if not outgoing:
            if transaction_path:
                terminal_paths.setdefault(current, []).append({
                    "nodes": node_path,
                    "transactions": transaction_path,
                })
            continue

        if hops >= max_hops:
            continue

        for neighbour, edge_key, edge_data in outgoing:
            if neighbour in node_path:
                continue

            evidence = {
                "transaction_id": edge_data.get(
                    "transaction_id", str(edge_key)
                ),
                "amount": edge_data.get("amount"),
                "timestamp": edge_data.get("timestamp"),
                "source": current,
                "destination": neighbour,
            }

            queue.append((
                neighbour,
                node_path + [neighbour],
                transaction_path + [evidence],
            ))

    return terminal_paths


def detect_common_sinks(
    graph: nx.MultiDiGraph,
    max_hops: int = 3,
) -> list[dict]:
    """
    Find complaints reaching the same terminal transaction destination.

    Uses cached entity traces and an inverted sink index.
    A common destination is an investigative lead, not proof of wrongdoing.
    """

    if max_hops < 1:
        raise ValueError("max_hops must be at least 1")

    adjacency = _build_transaction_index(graph)

    # Cache transaction traces for each unique mentioned entity.
    entity_trace_cache = {}

    # complaint_id -> terminal sink -> transaction paths
    complaint_paths = {}

    for node, data in graph.nodes(data=True):
        if data.get("node_type") != "COMPLAINT":
            continue

        paths_by_sink = {}

        for entity_id in _complaint_entities(graph, node):
            if entity_id not in entity_trace_cache:
                entity_trace_cache[entity_id] = _trace_from_entity(
                    graph,
                    entity_id,
                    max_hops,
                    adjacency,
                )

            traces = entity_trace_cache[entity_id]

            for sink, paths in traces.items():
                paths_by_sink.setdefault(sink, []).extend(paths)

        complaint_paths[node] = paths_by_sink

    # Build an inverted index: sink -> complaints reaching that sink.
    sink_complaints = {}

    for complaint_id, paths_by_sink in complaint_paths.items():
        for sink in paths_by_sink:
            sink_complaints.setdefault(sink, []).append(complaint_id)

    # Generate only complaint pairs that share at least one sink.
    complaint_order = {
        complaint_id: index
        for index, complaint_id in enumerate(complaint_paths)
    }

    candidate_pairs = set()

    for complaint_ids in sink_complaints.values():
        for first_id, second_id in combinations(complaint_ids, 2):
            candidate_pairs.add((first_id, second_id))

    ordered_pairs = sorted(
        candidate_pairs,
        key=lambda pair: (
            complaint_order[pair[0]],
            complaint_order[pair[1]],
        ),
    )

    findings = []

    for first_id, second_id in ordered_pairs:
        first_sinks = complaint_paths[first_id]
        second_sinks = complaint_paths[second_id]

        common_sinks = sorted(
            set(first_sinks) & set(second_sinks)
        )

        for sink in common_sinks:
            findings.append({
                "complaint_ids": [first_id, second_id],
                "common_sink": sink,
                "paths": {
                    first_id: first_sinks[sink],
                    second_id: second_sinks[sink],
                },
                "max_hops": max_hops,
                "signal": "COMMON_TRANSACTION_DESTINATION",
                "disclaimer": (
                    "A common destination is an investigative lead, "
                    "not proof of wrongdoing."
                ),
            })

    return findings
