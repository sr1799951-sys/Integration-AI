"""Initial explainable fan-in / pass-through rule helpers."""

from collections import defaultdict
from datetime import datetime, timedelta
import networkx as nx


def find_fan_in(graph: nx.MultiDiGraph, minimum_sources: int = 3) -> list[dict]:
    sources_by_destination = defaultdict(set)
    for source, destination, data in graph.edges(data=True):
        if data.get("relation") == "FORWARDED_TO":
            sources_by_destination[destination].add(source)

    return [
        {
            "destination": destination,
            "distinct_sources": len(sources),
            "source_ids": sorted(sources),
            "rule": "FAN_IN",
        }
        for destination, sources in sources_by_destination.items()
        if len(sources) >= minimum_sources
    ]


def find_fast_pass_through(graph: nx.MultiDiGraph,
                           window_hours: int = 24) -> list[dict]:
    """Flag intermediate endpoints with incoming and outgoing transfers close in time."""
    incoming = defaultdict(list)
    outgoing = defaultdict(list)
    for source, destination, data in graph.edges(data=True):
        if data.get("relation") != "FORWARDED_TO":
            continue
        try:
            timestamp = datetime.fromisoformat(data["timestamp"])
        except (KeyError, TypeError, ValueError):
            continue
        item = {"timestamp": timestamp, "amount": float(data.get("amount", 0))}
        outgoing[source].append(item)
        incoming[destination].append(item)

    findings = []
    window = timedelta(hours=window_hours)
    for endpoint in set(incoming) & set(outgoing):
        for received in incoming[endpoint]:
            for sent in outgoing[endpoint]:
                gap = sent["timestamp"] - received["timestamp"]
                if timedelta(0) <= gap <= window:
                    findings.append({
                        "endpoint": endpoint,
                        "hours_between": round(gap.total_seconds() / 3600, 2),
                        "incoming_amount": received["amount"],
                        "outgoing_amount": sent["amount"],
                        "rule": "FAST_PASS_THROUGH",
                    })
    return findings
