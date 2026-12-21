import smtplib
import ssl
import uuid
from email.message import EmailMessage
from typing import Protocol

from app.core.config import get_settings


class EmailSender(Protocol):
    def send(self, to: str, subject: str, body: str) -> None: ...


def _message(to: str, subject: str, body: str) -> EmailMessage:
    message = EmailMessage()
    message["From"] = get_settings().email_from
    message["To"] = to
    # One line only, so text from a form can never add its own headers.
    message["Subject"] = " ".join(subject.split())
    message.set_content(body)
    return message


class SmtpSender:
    def send(self, to: str, subject: str, body: str) -> None:
        settings = get_settings()
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            if settings.smtp_user:
                smtp.login(settings.smtp_user, settings.smtp_password.get_secret_value())
            smtp.send_message(_message(to, subject, body))


class OutboxSender:
    """For development: writes each email to a file and sends nothing."""

    def send(self, to: str, subject: str, body: str) -> None:
        folder = get_settings().email_outbox_dir
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{uuid.uuid4()}.eml").write_bytes(bytes(_message(to, subject, body)))


def get_sender() -> EmailSender:
    settings = get_settings()
    if settings.smtp_host:
        return SmtpSender()
    if settings.is_production:
        raise RuntimeError("Set SMTP_HOST: email cannot be sent")
    return OutboxSender()
