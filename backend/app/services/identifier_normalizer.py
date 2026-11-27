
from pathlib import Path
import re
import pandas as pd

BACKEND_DIR = Path(__file__).resolve().parents[2]
DATASET_DIR = BACKEND_DIR / "datasets"


def normalize_phone(number):
    digits = re.sub(r"\D", "", str(number).strip())

    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]

    return digits


def normalize_upi(upi):
    return str(upi).strip().lower()


def normalize_bank_account(account):
    return re.sub(r"\D", "", str(account).strip())


def normalize_multiple(value, function):
    if not str(value).strip():
        return ""

    values = [
        v.strip()
        for v in str(value).split(",")
        if v.strip()
    ]

    normalized = [function(v) for v in values]

    normalized = list(dict.fromkeys(
        v for v in normalized if v
    ))

    return ", ".join(normalized)


def normalize_dataset():
    input_file = DATASET_DIR / "validated_complaints.csv"
    output_file = DATASET_DIR / "normalized_complaints.csv"

    if not input_file.exists():
        raise FileNotFoundError(
            f"Validated dataset not found: {input_file}"
        )

    df = pd.read_csv(input_file, dtype=str, keep_default_na=False)

    required_columns = [
        "complaint_ref",
        "phone_numbers",
        "upi_ids",
        "bank_accounts"
    ]

    missing = [c for c in required_columns if c not in df.columns]

    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    df["normalized_phones"] = df["phone_numbers"].apply(
        lambda x: normalize_multiple(x, normalize_phone)
    )

    df["normalized_upis"] = df["upi_ids"].apply(
        lambda x: normalize_multiple(x, normalize_upi)
    )

    df["normalized_bank_accounts"] = df["bank_accounts"].apply(
        lambda x: normalize_multiple(x, normalize_bank_account)
    )

    df.to_csv(output_file, index=False)

    print("Identifier normalization completed successfully!")
    print(df[
        [
            "complaint_ref",
            "normalized_phones",
            "normalized_upis",
            "normalized_bank_accounts"
        ]
    ].to_string(index=False))


if __name__ == "__main__":
    normalize_dataset()
