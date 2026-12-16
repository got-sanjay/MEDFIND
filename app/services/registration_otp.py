import base64
import hashlib
import hmac
import logging
import secrets
import smtplib
import ssl
from email.message import EmailMessage
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from fastapi import HTTPException, status

from app.core.config import settings

logger = logging.getLogger(__name__)


def create_otp_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp(challenge_id: str, code: str) -> str:
    payload = f"{challenge_id}:{code}".encode()
    return hmac.new(settings.JWT_SECRET_KEY.encode(), payload, hashlib.sha256).hexdigest()


def send_registration_otp(channel: str, destination: str, code: str) -> None:
    if channel == "email":
        _send_email_otp(destination, code)
    elif channel == "sms":
        _send_sms_otp(destination, code)
    else:
        raise ValueError(f"Unsupported OTP channel: {channel}")


def _send_email_otp(destination: str, code: str) -> None:
    if not settings.SMTP_HOST or not settings.SMTP_FROM_EMAIL:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Email OTP is not configured. Set SMTP_HOST and SMTP_FROM_EMAIL.",
        )
    if bool(settings.SMTP_USERNAME) != bool(settings.SMTP_PASSWORD):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="SMTP authentication is incomplete. Set both SMTP_USERNAME and SMTP_PASSWORD.",
        )

    message = EmailMessage()
    message["Subject"] = "Your MedBlitz registration code"
    message["From"] = settings.SMTP_FROM_EMAIL
    message["To"] = destination
    message.set_content(
        f"Your MedBlitz registration code is {code}. "
        f"It expires in {settings.REGISTRATION_OTP_TTL_MINUTES} minutes."
    )

    try:
        smtp_class = smtplib.SMTP_SSL if settings.SMTP_USE_SSL else smtplib.SMTP
        with smtp_class(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as smtp:
            if settings.SMTP_USE_STARTTLS and not settings.SMTP_USE_SSL:
                smtp.starttls(context=ssl.create_default_context())
            if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD.get_secret_value())
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        logger.exception(
            "Registration email delivery failed using SMTP %s:%s (SSL=%s, STARTTLS=%s).",
            settings.SMTP_HOST,
            settings.SMTP_PORT,
            settings.SMTP_USE_SSL,
            settings.SMTP_USE_STARTTLS,
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to send the email verification code. Check SMTP settings and try again.",
        ) from exc


def _send_sms_otp(destination: str, code: str) -> None:
    if not settings.TWILIO_ACCOUNT_SID or not settings.TWILIO_AUTH_TOKEN or not settings.TWILIO_FROM_NUMBER:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="SMS OTP is not configured. Set the Twilio account, token, and sender settings.",
        )

    url = (
        f"https://api.twilio.com/2010-04-01/Accounts/"
        f"{settings.TWILIO_ACCOUNT_SID}/Messages.json"
    )
    body = urlencode(
        {
            "To": destination,
            "From": settings.TWILIO_FROM_NUMBER,
            "Body": (
                f"Your MedBlitz registration code is {code}. "
                f"It expires in {settings.REGISTRATION_OTP_TTL_MINUTES} minutes."
            ),
        }
    ).encode()
    credentials = f"{settings.TWILIO_ACCOUNT_SID}:{settings.TWILIO_AUTH_TOKEN.get_secret_value()}".encode()
    request = Request(
        url,
        data=body,
        headers={
            "Authorization": f"Basic {base64.b64encode(credentials).decode()}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=10) as response:
            if response.status >= 400:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="SMS provider rejected the verification message.",
                )
    except (HTTPError, URLError, TimeoutError, OSError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to send the SMS verification code. Check the SMS provider settings and try again.",
        ) from exc
