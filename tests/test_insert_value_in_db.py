import unittest
from unittest.mock import patch

import insertValueInDB


class InsertValueInDbTests(unittest.TestCase):
    def test_existing_email_is_reported_without_inserting(self) -> None:
        with (
            patch("insertValueInDB.getpass", return_value="a-secure-password"),
            patch(
                "builtins.input",
                side_effect=["Admin", "admin@example.com", "+15551234567", "admin"],
            ),
            patch("insertValueInDB.engine") as engine,
        ):
            connection = engine.begin.return_value.__enter__.return_value
            connection.execute.return_value.first.return_value = (1,)

            with self.assertRaisesRegex(SystemExit, "email and phone number already exists"):
                insertValueInDB.main()

            self.assertEqual(connection.execute.call_count, 2)

    def test_account_creation_does_not_print_password(self) -> None:
        with (
            patch("builtins.print") as print_output,
            patch("insertValueInDB.get_password_hash", return_value="hashed-password") as hash_password,
            patch("insertValueInDB.getpass", return_value="a-secure-password"),
            patch(
                "builtins.input",
                side_effect=["Admin", "admin@example.com", "+15551234567", "admin"],
            ),
            patch("insertValueInDB.engine") as engine,
        ):
            connection = engine.begin.return_value.__enter__.return_value
            connection.execute.return_value.first.return_value = None

            insertValueInDB.main()

            self.assertEqual(connection.execute.call_count, 3)
            hash_password.assert_called_once_with("a-secure-password")
            print_output.assert_called_once_with("Account created for admin@example.com.")
            self.assertNotIn("a-secure-password", str(print_output.call_args))


if __name__ == "__main__":
    unittest.main()
