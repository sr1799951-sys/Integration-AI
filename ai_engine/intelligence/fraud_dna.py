
"""TF-IDF based complaint-message similarity and Fraud DNA matching."""

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def message_similarity(messages: list[str]) -> list[list[float]]:
    """Return a pairwise cosine-similarity matrix."""
    if not messages:
        return []

    cleaned_messages = [
        message if isinstance(message, str) else ""
        for message in messages
    ]

    if not any(message.strip() for message in cleaned_messages):
        return [
            [0.0 for _ in cleaned_messages]
            for _ in cleaned_messages
        ]

    try:
        matrix = TfidfVectorizer(
            lowercase=True,
            stop_words="english",
            ngram_range=(1, 2),
        ).fit_transform(cleaned_messages)

        return cosine_similarity(matrix).round(4).tolist()

    except ValueError:
        return [
            [0.0 for _ in cleaned_messages]
            for _ in cleaned_messages
        ]
    return cosine_similarity(matrix).round(4).tolist()


def detect_fraud_dna(
    complaints: list[dict],
    threshold: float = 0.25,
) -> list[dict]:
    """
    Find complaint pairs with similar message patterns.

    Similarity is an investigative signal, not proof of common authorship.
    """
    if not 0.0 <= threshold <= 1.0:
        raise ValueError("threshold must be between 0 and 1")

    if not complaints:
        return []

    complaint_ids = []
    messages = []

    for index, complaint in enumerate(complaints):
        complaint_ids.append(
            str(complaint.get("complaint_id", f"UNKNOWN-{index}"))
        )
        messages.append(complaint.get("message", ""))

    matrix = message_similarity(messages)
    findings = []

    for i in range(len(complaints)):
        for j in range(i + 1, len(complaints)):
            score = matrix[i][j]

            if score >= threshold:
                findings.append({
                    "complaint_ids": [
                        complaint_ids[i],
                        complaint_ids[j],
                    ],
                    "similarity_score": score,
                    "signal": "SIMILAR_FRAUD_MESSAGE",
                    "threshold": threshold,
                    "disclaimer": (
                        "Text similarity does not establish common "
                        "authorship or wrongdoing."
                    ),
                })

    return findings
