"""
Ghost-Link pair-level robustness evaluation.

This script:
- Generates isolated synthetic complaint pairs.
- Builds graphs using the real graph_builder.
- Runs the real Ghost-Link detector.
- Calculates TP, FP, FN, TN, precision, recall, F1 and accuracy.
- Saves a JSON evaluation report.

It does not modify the detection engine or database.
"""

import json
from pathlib import Path

from ai_engine.core.graph_builder import build_graph
from ai_engine.detection.ghost_link import detect_common_sinks


MAX_HOPS = 3
POSITIVE_PAIRS = 20
NEGATIVE_PAIRS = 20


def make_complaint(complaint_id, upi_id):
    """Create a complaint using the graph builder's expected schema."""

    return {
        "complaint_id": complaint_id,
        "date": "2026-01-01",
        "phone_numbers": [],
        "upi_ids": [upi_id],
        "bank_accounts": [],
        "device_ids": [],
        "message": "Synthetic Ghost-Link evaluation complaint",
    }


def add_transaction(
    transactions,
    transaction_id,
    source_type,
    source_id,
    destination_type,
    destination_id,
):
    """Add a graph-builder-compatible synthetic transaction."""

    transactions.append(
        {
            "transaction_id": transaction_id,
            "source": {
                "type": source_type,
                "id": source_id,
            },
            "destination": {
                "type": destination_type,
                "id": destination_id,
            },
            "amount": 100.0,
            "timestamp": "2026-01-01T10:00:00+00:00",
        }
    )


def add_path(
    transactions,
    pair_prefix,
    source_upi,
    sink_id,
    hops,
):
    """Create a transaction path of the requested length."""

    current_type = "UPI"
    current_id = source_upi

    for hop in range(1, hops + 1):
        if hop == hops:
            destination_type = "BANK_ACCOUNT"
            destination_id = sink_id
        else:
            destination_type = "BANK_ACCOUNT"
            destination_id = (
                f"EVAL-INTERMEDIATE-{pair_prefix}-{hop}"
            )

        add_transaction(
            transactions=transactions,
            transaction_id=f"TX-{pair_prefix}-{hop}",
            source_type=current_type,
            source_id=current_id,
            destination_type=destination_type,
            destination_id=destination_id,
        )

        current_type = destination_type
        current_id = destination_id


def create_pair_case(index, positive, hops):
    """
    Create one independent complaint pair.

    Positive:
        Both complaints have transaction paths to the same sink.

    Negative:
        Each complaint has a different terminal sink.
    """

    prefix = f"{'POS' if positive else 'NEG'}-{index:03d}"

    complaint_a_id = f"{prefix}-A"
    complaint_b_id = f"{prefix}-B"

    source_a = f"eval-source-a-{index:03d}@sampleupi"
    source_b = f"eval-source-b-{index:03d}@sampleupi"

    if positive:
        sink_a = f"EVAL-COMMON-SINK-{index:03d}"
        sink_b = sink_a
    else:
        sink_a = f"EVAL-NEGATIVE-SINK-A-{index:03d}"
        sink_b = f"EVAL-NEGATIVE-SINK-B-{index:03d}"

    complaints = [
        make_complaint(complaint_a_id, source_a),
        make_complaint(complaint_b_id, source_b),
    ]

    transactions = []

    add_path(
        transactions,
        f"{prefix}-A",
        source_a,
        sink_a,
        hops,
    )

    add_path(
        transactions,
        f"{prefix}-B",
        source_b,
        sink_b,
        hops,
    )

    return {
        "case_id": prefix,
        "ground_truth_positive": positive,
        "complaint_ids": [
            complaint_a_id,
            complaint_b_id,
        ],
        "complaints": complaints,
        "transactions": transactions,
        "hops": hops,
    }


def pair_was_detected(findings, complaint_ids):
    """Return True only if a finding contains both complaint IDs."""

    expected = set(complaint_ids)

    for finding in findings:
        found_ids = set(finding.get("complaint_ids", []))

        if expected.issubset(found_ids):
            return True

    return False


def safe_divide(numerator, denominator):
    if denominator == 0:
        return 0.0

    return numerator / denominator


def evaluate():
    cases = []

    # Positive cases use 1-, 2-, and 3-hop paths.
    for index in range(1, POSITIVE_PAIRS + 1):
        hops = ((index - 1) % MAX_HOPS) + 1

        cases.append(
            create_pair_case(
                index=index,
                positive=True,
                hops=hops,
            )
        )

    # Negative cases use distinct terminal destinations.
    for index in range(1, NEGATIVE_PAIRS + 1):
        hops = ((index - 1) % MAX_HOPS) + 1

        cases.append(
            create_pair_case(
                index=index,
                positive=False,
                hops=hops,
            )
        )

    tp = 0
    fp = 0
    fn = 0
    tn = 0

    case_results = []

    for case in cases:
        graph = build_graph(
            case["complaints"],
            case["transactions"],
        )

        findings = detect_common_sinks(
            graph,
            max_hops=MAX_HOPS,
        )

        detected = pair_was_detected(
            findings,
            case["complaint_ids"],
        )

        actual_positive = case["ground_truth_positive"]

        if actual_positive and detected:
            tp += 1
            outcome = "TP"

        elif actual_positive and not detected:
            fn += 1
            outcome = "FN"

        elif not actual_positive and detected:
            fp += 1
            outcome = "FP"

        else:
            tn += 1
            outcome = "TN"

        case_results.append(
            {
                "case_id": case["case_id"],
                "ground_truth_positive": actual_positive,
                "detected": detected,
                "outcome": outcome,
                "hops": case["hops"],
                "complaint_ids": case["complaint_ids"],
                "finding_count": len(findings),
            }
        )

    precision = safe_divide(tp, tp + fp)
    recall = safe_divide(tp, tp + fn)

    f1 = safe_divide(
        2 * precision * recall,
        precision + recall,
    )

    accuracy = safe_divide(
        tp + tn,
        tp + fp + fn + tn,
    )

    report = {
        "evaluation": "Ghost-Link Pair-Level Evaluation",
        "max_hops": MAX_HOPS,
        "positive_pairs": POSITIVE_PAIRS,
        "negative_pairs": NEGATIVE_PAIRS,
        "total_pairs": len(cases),
        "metrics": {
            "TP": tp,
            "FP": fp,
            "FN": fn,
            "TN": tn,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1_score": round(f1, 4),
            "accuracy": round(accuracy, 4),
        },
        "case_results": case_results,
        "disclaimer": (
            "Synthetic evaluation only. A common transaction "
            "destination is an investigative lead, not proof "
            "of wrongdoing."
        ),
    }

    output_path = (
        Path("data")
        / "synthetic"
        / "ghost_link_pair_evaluation.json"
    )

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path.write_text(
        json.dumps(
            report,
            indent=2,
            allow_nan=False,
        ),
        encoding="utf-8",
    )

    print(json.dumps(report["metrics"], indent=2))
    print(f"\nReport saved to: {output_path}")


if __name__ == "__main__":
    evaluate()