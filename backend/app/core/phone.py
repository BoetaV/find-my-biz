import phonenumbers


def normalise_phone(raw: str) -> str:
    """Return E.164. Local input such as 082 123 4567 is read as South African."""
    try:
        number = phonenumbers.parse(raw, "ZA")
    except phonenumbers.NumberParseException as exc:
        raise ValueError("Enter a valid phone number, for example 082 123 4567") from exc
    # The library also accepts short South African service numbers, so check the length too.
    wrong_length = number.country_code == 27 and len(str(number.national_number)) != 9
    if wrong_length or not phonenumbers.is_valid_number(number):
        raise ValueError("Enter a valid phone number, for example 082 123 4567")
    return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)
