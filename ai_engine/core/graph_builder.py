
"""Build a validated typed complaint/entity/transaction graph."""

import networkx as nx

from ai_engine.schemas.input_schema import validate_records


IDENTIFIER_TYPES = {
    "phone_numbers": "PHONE",
    "upi_ids": "UPI",
    "bank_accounts": "BANK_ACCOUNT",
    "device_ids": "DEVICE",
}

SUPPORTED_ENDPOINT_TYPES = {
    "UPI",
    "BANK_ACCOUNT",
    "PHONE",
    "DEVICE",
}


def canonical_entity_id(entity_type: str, identifier: str) -> str:
    """Return a consistent ID for a typed entity."""

    if not isinstance(entity_type, str):
        raise ValueError("Entity type must be a string")

    if not isinstance(identifier, str):
        raise ValueError("Entity identifier must be a string")

    entity_type = entity_type.strip().upper()
    identifier = identifier.strip().casefold()

    if entity_type not in SUPPORTED_ENDPOINT_TYPES:
        raise ValueError(
            f"Unsupported entity type: {entity_type}"
        )

    if not identifier:
        raise ValueError("Entity identifier cannot be empty")

    return f"{entity_type}:{identifier}"


def _collect_entity_ids(
    complaints: list[dict],
    transactions: list[dict],
) -> set[str]:
    """Collect every canonical entity ID before graph construction."""

    entity_ids = set()

    for complaint in complaints:
        for field, entity_type in IDENTIFIER_TYPES.items():
            for identifier in complaint.get(field, []) or []:
                entity_ids.add(
                    canonical_entity_id(entity_type, identifier)
                )

    for transaction in transactions:
        for endpoint_name in ("source", "destination"):
            endpoint = transaction[endpoint_name]

            entity_ids.add(
                canonical_entity_id(
                    endpoint["type"],
                    endpoint["id"],
                )
            )

    return entity_ids


def _validate_node_id_separation(
    complaints: list[dict],
    entity_ids: set[str],
) -> None:
    """Prevent complaint and entity nodes from sharing an ID."""

    complaint_ids = {
        complaint["complaint_id"]
        for complaint in complaints
    }

    collisions = complaint_ids.intersection(entity_ids)

    if collisions:
        raise ValueError(
            "Complaint IDs collide with entity IDs: "
            f"{sorted(collisions)}"
        )


def build_graph(
    complaints: list[dict],
    transactions: list[dict],
) -> nx.MultiDiGraph:
    """Build a validated directed multigraph.

    Complaint nodes connect to typed entity nodes through MENTIONS
    edges. Transaction records connect entity nodes through
    FORWARDED_TO edges.

    Multiple distinct transactions between the same entities
    are preserved as separate edges.
    """

    validate_records(complaints, transactions)

    entity_ids = _collect_entity_ids(
        complaints,
        transactions,
    )

    _validate_node_id_separation(
        complaints,
        entity_ids,
    )

    graph = nx.MultiDiGraph()

    # --------------------------------------------------------
    # Add complaint nodes and identifier relationships.
    # --------------------------------------------------------

    for complaint in complaints:
        complaint_id = complaint["complaint_id"]

        graph.add_node(
            complaint_id,
            node_type="COMPLAINT",
            date=complaint.get("date"),
            scam_type=complaint.get("scam_type"),
            amount=complaint.get("amount"),
            message=complaint.get("message", ""),
        )

        for field, entity_type in IDENTIFIER_TYPES.items():
            identifiers_seen = set()

            for identifier in complaint.get(field, []) or []:
                entity_id = canonical_entity_id(
                    entity_type,
                    identifier,
                )

                # Repeated mentions do not create duplicate edges.
                if entity_id in identifiers_seen:
                    continue

                identifiers_seen.add(entity_id)

                normalized_identifier = entity_id.split(":", 1)[1]

                graph.add_node(
                    entity_id,
                    node_type=entity_type,
                    identifier=normalized_identifier,
                )

                graph.add_edge(
                    complaint_id,
                    entity_id,
                    key=f"MENTIONS:{field}:{entity_id}",
                    relation="MENTIONS",
                    source_field=field,
                )

    # --------------------------------------------------------
    # Add transaction relationships.
    # --------------------------------------------------------

    for transaction in transactions:
        source_data = transaction["source"]
        destination_data = transaction["destination"]

        source_id = canonical_entity_id(
            source_data["type"],
            source_data["id"],
        )

        destination_id = canonical_entity_id(
            destination_data["type"],
            destination_data["id"],
        )

        source_type = source_data["type"].strip().upper()
        destination_type = destination_data["type"].strip().upper()

        graph.add_node(
            source_id,
            node_type=source_type,
            identifier=source_id.split(":", 1)[1],
        )

        graph.add_node(
            destination_id,
            node_type=destination_type,
            identifier=destination_id.split(":", 1)[1],
        )

        graph.add_edge(
            source_id,
            destination_id,
            key=transaction["transaction_id"],
            relation="FORWARDED_TO",
            transaction_id=transaction["transaction_id"],
            amount=float(transaction["amount"]),
            timestamp=transaction["timestamp"],
        )

    return graph
