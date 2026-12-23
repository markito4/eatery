import re

from rest_framework import serializers


E164_PATTERN = re.compile(r"^\+[1-9][0-9]{7,14}$")


def normalize_phone_number(value: str) -> str:
    phone = re.sub(r"[\s().-]", "", value)
    if phone.startswith("00"):
        phone = f"+{phone[2:]}"
    elif phone.startswith("0"):
        phone = f"+233{phone[1:]}"
    elif phone.startswith("233"):
        phone = f"+{phone}"

    if not E164_PATTERN.fullmatch(phone):
        raise serializers.ValidationError(
            "Enter a valid phone number, such as +233XXXXXXXXX."
        )
    return phone
