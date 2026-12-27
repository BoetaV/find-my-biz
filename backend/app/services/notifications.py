"""Emails about bookings, ads and invoices. Service messages: never add promotion to them."""

from dataclasses import dataclass

from app.core.clock import local_text, utc_now
from app.core.config import get_settings
from app.core.text import rand
from app.models import (
    Booking,
    BookingStatus,
    Campaign,
    CampaignStatus,
    CardCharge,
    Invoice,
    InvoiceStatus,
    Lead,
    LeadStatus,
    Report,
    Review,
)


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


def password_link(token: str, email: str) -> Email:
    # The token stands after the #, so browsers never send it to a server or write it in a log.
    return Email(
        email,
        "Choose a new password for Khangela",
        "You asked to choose a new password. Open this link within one hour. It works once.\n\n"
        f"{_site()}/reset-password#{token}\n\n"
        "Was this not you? Then ignore this email. Your password stays the same.\n",
    )


def password_changed(email: str) -> Email:
    return Email(
        email,
        "Your Khangela password was changed",
        "Your password was changed and all your devices were logged out. "
        f"Log in with the new password: {_site()}/login\n\n"
        f"Was this not you? Choose a new password at once: {_site()}/forgot-password\n",
    )


def lead_waiting(lead: Lead, owner_email: str) -> Email | None:
    """Reminds the owner of a customer who has waited an hour. Has no customer details."""
    if lead.status != LeadStatus.new:
        return None
    return Email(
        owner_email,
        "A customer is still waiting for your answer",
        "Someone asked for your help more than an hour ago and has no answer yet. "
        "A quick reply makes it more likely that you get the job.\n\n"
        f"Open your leads: {_site()}/dashboard/leads\n",
    )


def ad_waiting(campaign: Campaign, owner_email: str) -> Email | None:
    if campaign.status != CampaignStatus.sent:
        return None
    return Email(
        owner_email,
        f"Please check this {campaign.kind}: {campaign.name}",
        f"We prepared a new {campaign.kind} for your business. It does not run until you approve "
        "it. Please check the text, the dates and the budget.\n\n"
        f"Approve it or ask for changes: {_site()}/dashboard/ads\n",
    )


def report_ready(report: Report, owner_email: str) -> Email:
    return Email(
        owner_email,
        f"Your report for {report.month:%B %Y}",
        "See what your page and ads brought in, what worked and what we will change next.\n\n"
        f"Open the report: {_site()}/dashboard/reports/{report.month:%Y-%m}\n",
    )


def review_news(review: Review, booking: Booking) -> Email | None:
    """Needs `booking.business.owner` to be loaded."""
    if review.hidden_for or review.reply:
        return None
    parts = [
        f"{booking.customer_name} gave you {review.rating} out of 5 for "
        f"{booking.service_name} on {local_text(booking.starts_at)}."
    ]
    if review.text:
        parts.append(review.text)
    parts.append(
        "Everyone can read this review on your page. A short, friendly answer helps, also when "
        f"a job went wrong: {_site()}/dashboard/reviews"
    )
    return Email(
        booking.business.owner.email,
        f"A customer reviewed you: {review.rating} out of 5",
        "\n\n".join(parts) + "\n",
    )


def invoice_news(kind: str, invoice: Invoice, owner_email: str) -> Email | None:
    number, total = invoice.reference, rand(invoice.total_cents)
    due = f"{invoice.due_on.day} {invoice.due_on:%B %Y}"
    needed, subject, opening = {
        "owner_invoice_new": (
            InvoiceStatus.open,
            f"Invoice {number}: {total}",
            f"Your invoice for this month is ready. Please pay {total} by {due}. "
            "If you saved a card, we charge it two days from now and you do not need to do "
            "anything.",
        ),
        "owner_invoice_late": (
            InvoiceStatus.open,
            f"Invoice {number} is overdue",
            f"We have not received {total}, which was due on {due}. New ads are paused until it "
            "is paid. Your page and your bookings keep working.",
        ),
        "owner_card_failed": (
            InvoiceStatus.open,
            f"Your card payment for invoice {number} did not go through",
            f"The bank did not accept the payment of {total}. We do not try again by ourselves. "
            f"Please pay online or by bank transfer by {due}.",
        ),
        "owner_invoice_paid": (
            InvoiceStatus.paid,
            f"Thank you: invoice {number} is paid",
            f"We received your payment of {total}.",
        ),
        "owner_plan_ended": (
            InvoiceStatus.void,
            "Your plan has ended",
            f"Invoice {number} was not paid, so your plan has ended and you do not owe anything "
            "for it. Your page and your bookings keep working on the free plan.",
        ),
    }[kind]
    if invoice.status != needed:
        return None  # Paid or cancelled before this email was sent.
    if kind == "owner_invoice_late" and invoice.card_charge == CardCharge.started:
        return None  # We may already have their money, and an admin is looking it up.
    link = f"{_site()}/dashboard/billing/{invoice.id}"
    return Email(owner_email, subject, f"{opening}\n\nSee the invoice: {link}\n")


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
        "customer_review": (
            BookingStatus.completed,
            f"How did it go with {name}?",
            f"{name} marked your job as done. You can say how it went on your booking page. Good "
            "or bad, it helps other people choose. We ask only once.",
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
