import re
import unicodedata


def slugify(value: str) -> str:
    ascii_value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_value.lower().replace("'", "")).strip("-")


def rand(cents: int) -> str:
    """For example "R1 250.00"."""
    sign = "-" if cents < 0 else ""
    whole, rest = divmod(abs(cents), 100)
    return f"{sign}R{whole:,}.{rest:02}".replace(",", " ")
