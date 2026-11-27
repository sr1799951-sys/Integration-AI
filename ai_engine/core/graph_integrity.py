
"""Graph integrity auditing for the Kavach-Net AI engine."""

from datetime import datetime
from math import isfinite

import networkx as nx


ENTITY_TYPES = {
    "PHONE",
    "UPI",
    "BANK_ACCOUNT",
    "DEVICE",
}

MENTION_FIELDS = {
    "PHONE": "phone_numbers",
    "UPI": "upi_ids",
    "BANK_ACCOUNT": "bank_accounts",
    "DEVICE": "device_ids",
}


class GraphIntegrityError(ValueError):
    """Raised when a graph fails structural integrity checks."""

    def __init__(self, report):
        self.report = report
        super().__init__(
            "Graph integrity audit failed: "
            + "; ".join(report.get("errors", []))
        )


def _valid_timestamp(value):
    if not isinstance(value, str) or not value.strip():
        return False

    try:
        datetime.fromisoformat(value)
    except ValueError:
        return False

    return "T" in value or " " in value


def audit_graph(graph):
    """Audit a graph without modifying it."""

    errors = []
    warnings = []

    if not isinstance(graph, nx.MultiDiGraph):
        return {
            "status": "ERROR",
            "is_valid": False,
            "node_count": 0,
            "edge_count": 0,
            "errors": [
                "Graph must be a NetworkX MultiDiGraph"
            ],
            "warnings": [],
            "observations": {
                "unlinked_complaint_ids": [],
                "isolated_entity_ids": [],
                "transaction_only_entity_ids": [],
            },
        }

    node_count = graph.number_of_nodes()
    edge_count = graph.number_of_edges()

    complaint_ids = set()
    entity_ids = set()
    incident_nodes = set()
    mentioned_entities = set()
    transaction_entities = set()
    transaction_ids = set()

    # Validate nodes.
    for node_id, attributes in graph.nodes(data=True):
        node_type = attributes.get("node_type")

        if node_type == "COMPLAINT":
            if not isinstance(node_id, str) or not node_id.strip():
                errors.append(
                    f"Invalid complaint node ID: {node_id!r}"
                )
            else:
                complaint_ids.add(node_id)

        elif node_type in ENTITY_TYPES:
            entity_ids.add(node_id)

            identifier = attributes.get("identifier")

            if not isinstance(identifier, str) or not identifier.strip():
                errors.append(
                    f"Entity node {node_id!r} has an invalid identifier"
                )
                continue

            expected_id = (
                f"{node_type}:{identifier.strip().casefold()}"
            )

            if node_id != expected_id:
                errors.append(
                    f"Entity node ID does not match its type and "
                    f"identifier: {node_id!r}"
                )

        else:
            errors.append(
                f"Node {node_id!r} has unsupported node_type: "
                f"{node_type!r}"
            )

    # Validate relationships.
    for source, destination, key, attributes in graph.edges(
        keys=True,
        data=True,
    ):
        relation = attributes.get("relation")

        incident_nodes.add(source)
        incident_nodes.add(destination)

        source_type = graph.nodes[source].get("node_type")
        destination_type = graph.nodes[destination].get("node_type")

        if relation == "MENTIONS":
            if source_type != "COMPLAINT":
                errors.append(
                    f"MENTIONS edge {key!r} must start at a complaint"
                )
                continue

            if destination_type not in ENTITY_TYPES:
                errors.append(
                    f"MENTIONS edge {key!r} must end at an entity"
                )
                continue

            expected_field = MENTION_FIELDS[destination_type]

            if attributes.get("source_field") != expected_field:
                errors.append(
                    f"MENTIONS edge {key!r} has an invalid source_field"
                )

            mentioned_entities.add(destination)

        elif relation == "FORWARDED_TO":
            if source_type not in ENTITY_TYPES:
                errors.append(
                    f"FORWARDED_TO edge {key!r} has an invalid source"
                )

            if destination_type not in ENTITY_TYPES:
                errors.append(
                    f"FORWARDED_TO edge {key!r} has an invalid destination"
                )

            transaction_id = attributes.get("transaction_id")

            if (
                not isinstance(transaction_id, str)
                or not transaction_id.strip()
            ):
                errors.append(
                    f"FORWARDED_TO edge {key!r} has no valid transaction_id"
                )
            elif transaction_id in transaction_ids:
                errors.append(
                    f"Duplicate transaction_id in graph: {transaction_id}"
                )
            else:
                transaction_ids.add(transaction_id)

            amount = attributes.get("amount")

            if (
                isinstance(amount, bool)
                or not isinstance(amount, (int, float))
                or not isfinite(amount)
                or amount < 0
            ):
                errors.append(
                    f"FORWARDED_TO edge {key!r} has an invalid amount"
                )

            if not _valid_timestamp(attributes.get("timestamp")):
                errors.append(
                    f"FORWARDED_TO edge {key!r} has an invalid timestamp"
                )

            if source_type in ENTITY_TYPES:
                transaction_entities.add(source)

            if destination_type in ENTITY_TYPES:
                transaction_entities.add(destination)

        else:
            errors.append(
                f"Edge {source!r} -> {destination!r} "
                f"has unsupported relation: {relation!r}"
            )

    # Disconnected nodes are observations, not automatic errors.
    unlinked_complaints = sorted(
        item for item in complaint_ids
        if item not in incident_nodes
    )

    isolated_entities = sorted(
        item for item in entity_ids
        if item not in incident_nodes
    )

    transaction_only_entities = sorted(
        item for item in transaction_entities
        if item not in mentioned_entities
    )

    if unlinked_complaints:
        warnings.append(
            "Some complaint nodes have no graph relationships"
        )

    if isolated_entities:
        warnings.append(
            "Some entity nodes are disconnected from all edges"
        )

    if errors:
        status = "ERROR"
    elif warnings:
        status = "WARNING"
    else:
        status = "SUCCESS"

    return {
        "status": status,
        "is_valid": not errors,
        "node_count": node_count,
        "edge_count": edge_count,
        "errors": errors,
        "warnings": warnings,
        "observations": {
            "unlinked_complaint_ids": unlinked_complaints,
            "isolated_entity_ids": isolated_entities,
            "transaction_only_entity_ids": transaction_only_entities,
        },
    }
