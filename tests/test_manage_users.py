import unittest
from unittest.mock import MagicMock, patch

from app.manage_users import check_login, create_admin, reset_doctor_password
from app.models.user import User


class ManageUsersTests(unittest.TestCase):
    @patch("app.manage_users.get_password_hash", return_value="hashed-password")
    @patch("app.manage_users.getpass", side_effect=["a-secure-admin-password", "a-secure-admin-password"])
    @patch("builtins.input", side_effect=["Admin User", "admin@example.com", "+15551234567"])
    @patch("app.manage_users.SessionLocal")
    @patch("builtins.print")
    def test_create_admin_uses_prompted_details_and_admin_role(
        self,
        _print: MagicMock,
        session_local: MagicMock,
        _input: MagicMock,
        _getpass: MagicMock,
        _hash_password: MagicMock,
    ) -> None:
        db = session_local.return_value.__enter__.return_value
        db.scalar.side_effect = [None, None]

        result = create_admin()

        created_user = db.add.call_args.args[0]
        self.assertEqual(result, 0)
        self.assertEqual(created_user.role, "ADMIN")
        self.assertEqual(created_user.email, "admin@example.com")
        self.assertEqual(created_user.password_hash, "hashed-password")
        self.assertEqual(created_user.is_verified, 1)
        db.commit.assert_called_once()
        _input.assert_called()
        _getpass.assert_called()
        _hash_password.assert_called_once_with("a-secure-admin-password")
        _print.assert_called_once()

    @patch("app.manage_users.get_password_hash", return_value="new-hash")
    @patch("app.manage_users.getpass", side_effect=["a-secure-doctor-password", "a-secure-doctor-password"])
    @patch("builtins.input", return_value="doctor@example.com")
    @patch("app.manage_users.SessionLocal")
    @patch("builtins.print")
    def test_reset_password_updates_only_existing_doctor(
        self,
        _print: MagicMock,
        session_local: MagicMock,
        _input: MagicMock,
        _getpass: MagicMock,
        _hash_password: MagicMock,
    ) -> None:
        db = session_local.return_value.__enter__.return_value
        doctor = User(
            name="Doctor",
            email="doctor@example.com",
            phone_number="+15551234567",
            password_hash="old-hash",
            role="DOCTOR",
            is_verified=1,
        )
        db.scalar.return_value = doctor

        result = reset_doctor_password()

        self.assertEqual(result, 0)
        self.assertEqual(doctor.password_hash, "new-hash")
        db.commit.assert_called_once()
        _input.assert_called_once_with("Account email: ")
        _getpass.assert_called()
        _hash_password.assert_called_once_with("a-secure-doctor-password")
        _print.assert_called_once()

    @patch("app.manage_users.getpass", side_effect=["a-secure-doctor-password", "a-secure-doctor-password"])
    @patch("builtins.input", return_value="patient@example.com")
    @patch("app.manage_users.SessionLocal")
    def test_reset_password_refuses_non_doctor_account(
        self,
        session_local: MagicMock,
        _input: MagicMock,
        _getpass: MagicMock,
    ) -> None:
        db = session_local.return_value.__enter__.return_value
        db.scalar.return_value = User(
            name="Patient",
            email="patient@example.com",
            phone_number="+15551234568",
            password_hash="old-hash",
            role="PATIENT",
            is_verified=1,
        )

        with self.assertRaisesRegex(ValueError, "No doctor account"):
            reset_doctor_password()

        db.commit.assert_not_called()
        _input.assert_called_once_with("Account email: ")
        _getpass.assert_called()

    @patch("app.manage_users.getpass", side_effect=["short", "short"])
    def test_admin_password_must_meet_minimum_length(self, _getpass: MagicMock) -> None:
        from app.manage_users import _prompt_new_password

        with self.assertRaisesRegex(ValueError, "between 12 and 64"):
            _prompt_new_password()
        _getpass.assert_called_once()

    @patch("app.manage_users.verify_password", return_value=True)
    @patch("app.manage_users.getpass", return_value="hidden-password")
    @patch("builtins.input", return_value="doctor@example.com")
    @patch("app.manage_users.SessionLocal")
    @patch("builtins.print")
    def test_check_login_verifies_password_without_mutating_account(
        self,
        print_output: MagicMock,
        session_local: MagicMock,
        _input: MagicMock,
        _getpass: MagicMock,
        verify_password: MagicMock,
    ) -> None:
        db = session_local.return_value.__enter__.return_value
        doctor = User(
            name="Doctor",
            email="doctor@example.com",
            phone_number="+15551234567",
            password_hash="stored-hash",
            role="DOCTOR",
            is_verified=1,
        )
        db.scalar.return_value = doctor

        result = check_login()

        self.assertEqual(result, 0)
        verify_password.assert_called_once_with("hidden-password", "stored-hash")
        print_output.assert_called_once_with(
            "The password matches the DOCTOR account in this configured database."
        )
        _input.assert_called_once_with("Account email: ")
        _getpass.assert_called_once_with("Password to check (hidden): ")
        db.commit.assert_not_called()
        db.add.assert_not_called()


if __name__ == "__main__":
    unittest.main()
