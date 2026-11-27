
import re


def extract_phone_numbers(text):
    pattern = r'(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)'
    return re.findall(pattern, text)


def extract_upi_ids(text):
    pattern = r'\b[a-zA-Z0-9._-]+@[a-zA-Z0-9.-]+\b'
    return re.findall(pattern, text)


def extract_bank_accounts(text):
    # Find phone-number positions first
    phone_pattern = r'(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)'

    # Replace phone numbers with spaces before finding bank accounts
    text_without_phones = re.sub(
        phone_pattern,
        ' ',
        text
    )

    pattern = r'\b\d{9,18}\b'
    return re.findall(pattern, text_without_phones)


def extract_all_identifiers(text):
    text = str(text or "")

    return {
        "phone_numbers": extract_phone_numbers(text),
        "upi_ids": extract_upi_ids(text),
        "bank_accounts": extract_bank_accounts(text)
    }


if __name__ == "__main__":

    complaint = """
    I received a fraud call from 9876543210.
    I transferred money to frauduser@upi.
    My bank account number is 123456789012.
    """

    result = extract_all_identifiers(complaint)

    print("Extracted Identifiers:")
    print(result)
