
from pathlib import Path
import pandas as pd

from app.services.identifier_extractor import extract_all_identifiers

BACKEND_DIR = Path(__file__).resolve().parents[2]
DATASET_DIR = BACKEND_DIR / "datasets"


def process_dataset():
    input_file = DATASET_DIR / "synthetic_complaints.csv"
    output_file = DATASET_DIR / "processed_complaints.csv"

    if not input_file.exists():
        raise FileNotFoundError(
            f"Dataset not found: {input_file}"
        )

    df = pd.read_csv(input_file, dtype=str, keep_default_na=False)

    if "description" not in df.columns:
        raise ValueError("Dataset must contain a description column")

    def process_complaint(description):
        result = extract_all_identifiers(description)

        return pd.Series({
            "phone_numbers": ", ".join(result["phone_numbers"]),
            "upi_ids": ", ".join(result["upi_ids"]),
            "bank_accounts": ", ".join(result["bank_accounts"])
        })

    extracted_data = df["description"].apply(process_complaint)

    processed_df = pd.concat([df, extracted_data], axis=1)

    processed_df.to_csv(output_file, index=False)

    print("All complaints processed successfully!")
    print(f"Output saved to: {output_file}")
    print(processed_df.to_string(index=False))


if __name__ == "__main__":
    process_dataset()
