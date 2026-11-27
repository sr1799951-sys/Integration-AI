"""Focused regression tests for bounded Ghost-Link detection."""

import networkx as nx
import pytest

from ai_engine.detection.ghost_link import detect_common_sinks


def _make_graph():
    graph = nx.MultiDiGraph()

    graph.add_node("COMPLAINT-A", node_type="COMPLAINT")
    graph.add_node("COMPLAINT-B", node_type="COMPLAINT")

    graph.add_node("SOURCE-A", node_type="UPI")
    graph.add_node("SOURCE-B", node_type="UPI")

    graph.add_edge(
        "COMPLAINT-A",
        "SOURCE-A",
        relation="MENTIONS",
    )
    graph.add_edge(
        "COMPLAINT-B",
        "SOURCE-B",
        relation="MENTIONS",
    )

    return graph


def _add_transaction_path(graph, start, intermediates, sink, prefix):
    """Add a transaction path with a controlled number of hops."""

    nodes = [start, *intermediates, sink]

    for index, (source, destination) in enumerate(
        zip(nodes, nodes[1:]),
        start=1,
    ):
        transaction_id = f"{prefix}-TX-{index}"

        graph.add_edge(
            source,
            destination,
            key=transaction_id,
            relation="FORWARDED_TO",
            transaction_id=transaction_id,
            amount=100.0,
            timestamp="2026-11-27T10:00:00",
        )


@pytest.mark.parametrize("hop_count", [1, 2, 3])
def test_common_sink_is_detected_within_hop_limit(hop_count):
    graph = _make_graph()
    common_sink = "BANK_ACCOUNT:COMMON-SINK"

    intermediates_a = [
        f"A-MIDDLE-{index}"
        for index in range(1, hop_count)
    ]
    intermediates_b = [
        f"B-MIDDLE-{index}"
        for index in range(1, hop_count)
    ]

    _add_transaction_path(
        graph,
        "SOURCE-A",
        intermediates_a,
        common_sink,
        "PATH-A",
    )
    _add_transaction_path(
        graph,
        "SOURCE-B",
        intermediates_b,
        common_sink,
        "PATH-B",
    )

    findings = detect_common_sinks(graph, max_hops=3)

    matching = [
        finding
        for finding in findings
        if finding["complaint_ids"]
        == ["COMPLAINT-A", "COMPLAINT-B"]
        and finding["common_sink"] == common_sink
    ]

    assert len(matching) == 1

    finding = matching[0]
    assert finding["signal"] == "COMMON_TRANSACTION_DESTINATION"
    assert finding["max_hops"] == 3

    assert len(
        finding["paths"]["COMPLAINT-A"][0]["transactions"]
    ) == hop_count

    assert len(
        finding["paths"]["COMPLAINT-B"][0]["transactions"]
    ) == hop_count


def test_common_sink_is_not_detected_beyond_hop_limit():
    graph = _make_graph()
    common_sink = "BANK_ACCOUNT:COMMON-SINK"

    _add_transaction_path(
        graph,
        "SOURCE-A",
        ["A-MIDDLE-1", "A-MIDDLE-2", "A-MIDDLE-3"],
        common_sink,
        "PATH-A",
    )
    _add_transaction_path(
        graph,
        "SOURCE-B",
        ["B-MIDDLE-1", "B-MIDDLE-2", "B-MIDDLE-3"],
        common_sink,
        "PATH-B",
    )

    findings = detect_common_sinks(graph, max_hops=3)

    assert not any(
        finding["complaint_ids"]
        == ["COMPLAINT-A", "COMPLAINT-B"]
        and finding["common_sink"] == common_sink
        for finding in findings
    )


def test_different_terminal_destinations_do_not_create_common_sink():
    graph = _make_graph()

    _add_transaction_path(
        graph,
        "SOURCE-A",
        ["A-MIDDLE"],
        "BANK_ACCOUNT:SINK-A",
        "PATH-A",
    )
    _add_transaction_path(
        graph,
        "SOURCE-B",
        ["B-MIDDLE"],
        "BANK_ACCOUNT:SINK-B",
        "PATH-B",
    )

    findings = detect_common_sinks(graph, max_hops=3)

    assert not any(
        finding["complaint_ids"]
        == ["COMPLAINT-A", "COMPLAINT-B"]
        for finding in findings
    )


def test_non_transaction_edges_are_not_followed():
    graph = _make_graph()
    common_sink = "BANK_ACCOUNT:COMMON-SINK"

    graph.add_edge(
        "SOURCE-A",
        common_sink,
        relation="MENTIONS",
    )
    graph.add_edge(
        "SOURCE-B",
        common_sink,
        relation="REFERENCES",
    )

    findings = detect_common_sinks(graph, max_hops=3)

    assert not any(
        finding["complaint_ids"]
        == ["COMPLAINT-A", "COMPLAINT-B"]
        for finding in findings
    )


@pytest.mark.parametrize("max_hops", [0, -1])
def test_invalid_hop_limit_is_rejected(max_hops):
    graph = _make_graph()

    with pytest.raises(ValueError, match="max_hops must be at least 1"):
        detect_common_sinks(graph, max_hops=max_hops)
