import unittest
from unittest.mock import patch

from fastapi import HTTPException
from pydantic import SecretStr

from app.core.config import settings
from app.services.registration_otp import _send_email_otp


class RegistrationOtpDeliveryTests(unittest.TestCase):
    def _smtp_settings(self, **overrides):
        values = {
            "SMTP_HOST": "smtp.example.com",
            "SMTP_PORT": 587,
            "SMTP_USERNAME": "mailer",
            "SMTP_PASSWORD": SecretStr("test-secret"),
            "SMTP_FROM_EMAIL": "noreply@example.com",
            "SMTP_USE_SSL": False,
            "SMTP_USE_STARTTLS": True,
        }
        values.update(overrides)
        return patch.multiple(settings, **values)

    def test_partial_smtp_authentication_is_reported_as_configuration_error(self) -> None:
        with self._smtp_settings(SMTP_PASSWORD=None):
            with patch("app.services.registration_otp.smtplib.SMTP") as smtp:
                with self.assertRaises(HTTPException) as raised:
                    _send_email_otp("patient@example.com", "123456")

        self.assertEqual(raised.exception.status_code, 503)
        self.assertIn("Set both SMTP_USERNAME and SMTP_PASSWORD", raised.exception.detail)
        smtp.assert_not_called()

    def test_smtp_timeout_is_logged_and_returns_safe_client_error(self) -> None:
        with self._smtp_settings(), \
            patch("app.services.registration_otp.smtplib.SMTP", side_effect=TimeoutError("timed out")):
            with self.assertLogs("app.services.registration_otp", level="ERROR") as captured:
                with self.assertRaises(HTTPException) as raised:
                    _send_email_otp("patient@example.com", "123456")

        self.assertEqual(raised.exception.status_code, 502)
        self.assertIn("Unable to send the email verification code", raised.exception.detail)
        self.assertIn("Registration email delivery failed", captured.output[0])


if __name__ == "__main__":
    unittest.main()
