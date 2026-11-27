
from pathlib import Path
import re
import pandas as pd

BACKEND_DIR = Path(__file__).resolve().parents[2]
DATASET_DIR = BACKEND_DIR / "datasets"


def validate_phone(number):
    number = str(number).strip()
    digits = re.sub(r"\D", "", number)

    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]

    return len(digits) == 10 and digits[0] in "6789"


def validate_upi(upi):
    pattern = r"^[a-zA-Z0-9._-]+@[a-zA-Z0-9.-]+$"
    return bool(re.fullmatch(pattern, str(upi).strip()))


def validate_bank_account(account):
    account = str(account).strip()
    return bool(re.fullmatch(r"\d{9,18}", account))


def validate_dataset():
    input_file = DATASET_DIR / "processed_complaints.csv"
    output_file = DATASET_DIR / "validated_complaints.csv"

    if not input_file.exists():
        raise FileNotFoundError(
            f"Processed dataset not found: {input_file}"
        )

    df = pd.read_csv(input_file, dtype=str, keep_default_na=False)

    required_columns = [
        "complaint_ref",
        "phone_numbers",
        "upi_ids",
        "bank_accounts"
    ]

    missing = [col for col in required_columns if col not in df.columns]

    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    df["phone_valid"] = df["phone_numbers"].apply(
        lambda x: all(
            validate_phone(v.strip())
            for v in x.split(",") if v.strip()
        )
    )

    df["upi_valid"] = df["upi_ids"].apply(
        lambda x: all(
            validate_upi(v.strip())
            for v in x.split(",") if v.strip()
        )
    )

    df["bank_valid"] = df["bank_accounts"].apply(
        lambda x: all(
            validate_bank_account(v.strip())
            for v in x.split(",") if v.strip()
        )
    )

    df.to_csv(output_file, index=False)

    print("Data validation completed successfully!")
    print(df[
        ["complaint_ref", "phone_valid", "upi_valid", "bank_valid"]
    ].to_string(index=False))


if __name__ == "__main__":
    validate_dataset()
