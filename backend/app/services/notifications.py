"""Booking emails. These are service messages: never add promotion to them."""

from dataclasses import dataclass

from app.core.clock import local_text, utc_now
from app.core.config import get_settings
from app.models import Booking, BookingStatus


@dataclass(frozen=True)
class Email:
    to: str
    subject: str
    body: str


def build(kind: str, booking: Booking) -> Email | None:
    """The email for a job, or None if there is nothing to send any more.

    Needs `booking.business.owner` to be loaded.
    """
    if kind.startswith("owner_"):
        return _to_owner(kind, booking)
    return _to_customer(kind, booking) if booking.customer_email else None


def _site() -> str:
    return get_settings().site_url.rstrip("/")


def _summary(booking: Booking) -> str:
    return (
        f"Service: {booking.service_name}\n"
        f"Time: {local_text(booking.starts_at)}\n"
        f"Area: {booking.suburb}\n"
        f"Reference: {booking.reference}\n"
    )


def _to_owner(kind: str, booking: Booking) -> Email | None:
    when = local_text(booking.starts_at)
    needed, subject, opening = {
        "owner_new_request": (
            BookingStatus.requested,
            f"New booking request: {when}",
            f"{booking.customer_name} would like to book you. "
            "Please confirm or decline. The time is held until you do.",
        ),
        "owner_cancelled": (
            BookingStatus.cancelled,
            f"Booking cancelled: {when}",
            f"{booking.customer_name} cancelled this booking. The time is free again.",
        ),
    }[kind]
    if booking.status != needed:
        return None
    link = f"Open your bookings: {_site()}/dashboard/bookings"
    return Email(
        booking.business.owner.email, subject, f"{opening}\n\n{_summary(booking)}\n{link}\n"
    )


def _to_customer(kind: str, booking: Booking) -> Email | None:
    name, when = booking.business.name, local_text(booking.starts_at)
    needed, subject, opening = {
        "customer_requested": (
            BookingStatus.requested,
            f"Request sent to {name}",
            f"We sent your request to {name}. It is not confirmed yet. "
            "We will email you when they answer.",
        ),
        "customer_confirmed": (
            BookingStatus.confirmed,
            f"Confirmed: {name}, {when}",
            f"{name} confirmed your booking.",
        ),
        "customer_declined": (
            BookingStatus.declined,
            f"{name} cannot take your booking",
            f"{name} cannot help at this time. You can choose another time here: "
            f"{_site()}/b/{booking.business.slug}",
        ),
        "customer_cancelled": (
            BookingStatus.cancelled,
            f"Cancelled: {name}, {when}",
            f"{name} cancelled this booking.",
        ),
        "customer_reminder": (
            BookingStatus.confirmed,
            f"Reminder: {name}, {when}",
            f"This is a reminder of your booking with {name}.",
        ),
    }[kind]
    if booking.status != needed or (kind == "customer_reminder" and booking.starts_at <= utc_now()):
        return None  # The booking moved on before this email was sent.
    parts = [f"Hi {booking.customer_name}", opening]
    if booking.status_note:
        parts.append(f"Message from {name}: {booking.status_note}")
    parts += [
        _summary(booking).rstrip(),
        f"See your booking: {_site()}/booking/{booking.manage_token}",
    ]
    return Email(booking.customer_email or "", subject, "\n\n".join(parts) + "\n")
