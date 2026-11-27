
"""Evidence-gated review of provisional campaign candidates."""

from ai_engine.core.graph_builder import canonical_entity_id


IDENTIFIER_FIELDS = {
    "PHONE": "phone_numbers",
    "UPI": "upi_ids",
    "BANK_ACCOUNT": "bank_accounts",
    "DEVICE": "device_ids",
}

ALLOWED_EVIDENCE_TYPES = {
    "SHARED_IDENTIFIER",
    "TRANSACTION_LINK",
    "DEVICE_LINK",
}


def _complaint_entities(complaint):
    """Return canonical entity IDs mentioned by a complaint."""
    entities = set()

    for entity_type, field in IDENTIFIER_FIELDS.items():
        for identifier in complaint.get(field, []) or []:
            entities.add(
                canonical_entity_id(entity_type, identifier)
            )

    return entities


def _verified_shared_identifier(
    evidence,
    candidate_entities,
    anchor_entities,
    evidence_type,
):
    """Check whether candidate and anchor actually share an identifier."""
    entity_type = evidence.get("entity_type")

    if entity_type not in IDENTIFIER_FIELDS:
        return None

    if evidence_type == "DEVICE_LINK" and entity_type != "DEVICE":
        return None

    if evidence_type == "SHARED_IDENTIFIER" and entity_type == "DEVICE":
        return None

    identifier = evidence.get("identifier")

    if not isinstance(identifier, str) or not identifier.strip():
        return None

    entity_id = canonical_entity_id(entity_type, identifier)

    if entity_id not in candidate_entities:
        return None

    if entity_id not in anchor_entities:
        return None

    return entity_id


def _verified_transaction_link(
    evidence,
    candidate_entities,
    anchor_entities,
    transaction_map,
):
    """Check whether a real transaction directly connects the two groups."""
    transaction_id = evidence.get("transaction_id")

    if not isinstance(transaction_id, str) or not transaction_id.strip():
        return None

    transaction = transaction_map.get(transaction_id.strip())

    if transaction is None:
        return None

    source = transaction["source"]
    destination = transaction["destination"]

    source_id = canonical_entity_id(
        source["type"],
        source["id"],
    )
    destination_id = canonical_entity_id(
        destination["type"],
        destination["id"],
    )

    connects_groups = (
        source_id in candidate_entities
        and destination_id in anchor_entities
    ) or (
        destination_id in candidate_entities
        and source_id in anchor_entities
    )

    if not connects_groups:
        return None

    return transaction_id.strip()


def evaluate_campaign_extension(
    candidate: dict,
    corroborating_evidence: list[dict],
    complaints: list[dict],
    transactions: list[dict],
) -> dict:
    """Assess provisional candidates using actual input records.

    Evidence is accepted only when it can be independently matched
    against the supplied complaint or transaction records.

    This function never confirms fraud or automatically merges networks.
    """

    if not isinstance(candidate, dict):
        raise ValueError("candidate must be a dictionary")

    if candidate.get("status") != "PROVISIONAL":
        raise ValueError("candidate must have PROVISIONAL status")

    if not isinstance(corroborating_evidence, list):
        raise ValueError("corroborating_evidence must be a list")

    if not isinstance(complaints, list):
        raise ValueError("complaints must be a list")

    if not isinstance(transactions, list):
        raise ValueError("transactions must be a list")

    candidate_id = candidate.get("candidate_complaint_id")
    anchor_ids = candidate.get("anchor_complaint_ids", [])

    if not isinstance(candidate_id, str) or not candidate_id.strip():
        raise ValueError("candidate_complaint_id must be non-empty")

    if not isinstance(anchor_ids, list):
        raise ValueError("anchor_complaint_ids must be a list")

    complaint_map = {
        item["complaint_id"]: item
        for item in complaints
        if isinstance(item, dict)
        and isinstance(item.get("complaint_id"), str)
    }

    candidate_complaint = complaint_map.get(candidate_id)

    if candidate_complaint is None:
        raise ValueError("candidate complaint does not exist in records")

    candidate_entities = _complaint_entities(candidate_complaint)

    transaction_map = {
        item["transaction_id"]: item
        for item in transactions
        if isinstance(item, dict)
        and isinstance(item.get("transaction_id"), str)
    }

    accepted_evidence = []
    seen_evidence = set()

    for item in corroborating_evidence:
        if not isinstance(item, dict):
            continue

        evidence_type = item.get("type")

        if evidence_type not in ALLOWED_EVIDENCE_TYPES:
            continue

        anchor_id = item.get("anchor_complaint_id")

        if not isinstance(anchor_id, str):
            continue

        anchor_id = anchor_id.strip()

        if anchor_id not in anchor_ids:
            continue

        anchor_complaint = complaint_map.get(anchor_id)

        if anchor_complaint is None:
            continue

        anchor_entities = _complaint_entities(anchor_complaint)

        source_id = None

        if evidence_type in {
            "SHARED_IDENTIFIER",
            "DEVICE_LINK",
        }:
            source_id = _verified_shared_identifier(
                item,
                candidate_entities,
                anchor_entities,
                evidence_type,
            )

        elif evidence_type == "TRANSACTION_LINK":
            source_id = _verified_transaction_link(
                item,
                candidate_entities,
                anchor_entities,
                transaction_map,
            )

        if source_id is None:
            continue

        key = (evidence_type, anchor_id, source_id)

        if key in seen_evidence:
            continue

        seen_evidence.add(key)

        accepted_evidence.append({
            "type": evidence_type,
            "anchor_complaint_id": anchor_id,
            "source_id": source_id,
        })

    review_ready = bool(accepted_evidence)

    return {
        "candidate_complaint_id": candidate_id,
        "anchor_complaint_ids": anchor_ids,
        "original_status": "PROVISIONAL",
        "review_status": (
            "READY_FOR_HUMAN_REVIEW"
            if review_ready
            else "AWAITING_INDEPENDENT_EVIDENCE"
        ),
        "independent_evidence": accepted_evidence,
        "independent_evidence_count": len(accepted_evidence),
        "requires_human_review": True,
        "automatically_confirmed": False,
        "disclaimer": (
            "Independent corroborating evidence may justify further "
            "investigation. This assessment does not establish fraud, "
            "common ownership, or common authorship. Human review "
            "is required."
        ),
    }
