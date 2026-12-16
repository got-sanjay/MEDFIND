import argparse
import re
import sqlite3
from datetime import datetime
from pathlib import Path


MIGRATION_ID = "20261216_normalize_medicine_catalog_4nf"


def _normalized_key(value: str) -> str:
    return " ".join(value.split()).casefold()


def _split_values(value: str | None, separator: str) -> list[str]:
    if not value:
        return []
    return _unique_values(_split_ordered_values(value, separator))


def _split_ordered_values(value: str | None, separator: str) -> list[str]:
    if not value:
        return []
    return [part.strip() for part in re.split(separator, value) if part.strip()]


def _unique_values(values: list[str]) -> list[str]:
    unique_values: list[str] = []
    seen: set[str] = set()
    for label in values:
        key = _normalized_key(label)
        if label and key not in seen:
            unique_values.append(label)
            seen.add(key)
    return unique_values


def _backup_database(database_path: Path) -> Path:
    backup_path = database_path.with_suffix(database_path.suffix + ".pre_4nf.bak")
    if backup_path.exists():
        stamp = datetime.now().strftime("%Y%m%d%H%M%S")
        backup_path = database_path.with_suffix(
            database_path.suffix + f".pre_4nf_{stamp}.bak"
        )
    with sqlite3.connect(database_path) as source, sqlite3.connect(backup_path) as backup:
        source.backup(backup)
    return backup_path


def _get_or_create_id(
    connection: sqlite3.Connection,
    table: str,
    id_column: str,
    name_column: str,
    key_column: str,
    value: str,
) -> int:
    key = _normalized_key(value)
    connection.execute(
        f'INSERT OR IGNORE INTO "{table}" ("{name_column}", "{key_column}") VALUES (?, ?)',
        (value, key),
    )
    result = connection.execute(
        f'SELECT "{id_column}" FROM "{table}" WHERE "{key_column}" = ?',
        (key,),
    ).fetchone()
    if result is None:
        raise RuntimeError(f"Failed to create normalized {table} value.")
    return int(result[0])


def migrate(database_path: Path) -> Path | None:
    if not database_path.is_file():
        raise FileNotFoundError(f"SQLite database not found: {database_path}")

    connection = sqlite3.connect(database_path, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        has_migration_table = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'SCHEMA_MIGRATIONS'"
        ).fetchone()
        already_applied = (
            connection.execute(
                "SELECT 1 FROM SCHEMA_MIGRATIONS WHERE MIGRATION_ID = ?",
                (MIGRATION_ID,),
            ).fetchone()
            if has_migration_table
            else None
        )
        if already_applied:
            print(f"{MIGRATION_ID} is already applied.")
            return None

        medicine_columns = {
            row["name"].upper()
            for row in connection.execute('PRAGMA table_info("MEDICINES")')
        }
        required_columns = {
            "MEDICINE_ID",
            "GENERIC_NAME",
            "CATEGORY",
            "SALT_COMPOSITION",
            "FORMULATION_STRENGTH",
        }
        if not required_columns.issubset(medicine_columns):
            raise RuntimeError(
                "MEDICINES is not in the expected legacy shape; refusing a partial migration."
            )

        violations = list(connection.execute("PRAGMA foreign_key_check"))
        if violations:
            raise RuntimeError(
                f"Existing foreign-key violations found ({len(violations)}); no changes applied."
            )

        backup_path = _backup_database(database_path)
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            "CREATE TABLE IF NOT EXISTS SCHEMA_MIGRATIONS "
            "(MIGRATION_ID TEXT PRIMARY KEY, APPLIED_AT DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS INGREDIENTS (
                INGREDIENT_ID INTEGER PRIMARY KEY AUTOINCREMENT,
                INGREDIENT_NAME VARCHAR(150) NOT NULL,
                INGREDIENT_KEY VARCHAR(150) NOT NULL UNIQUE
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS MEDICINE_INGREDIENTS (
                MEDICINE_ID INTEGER NOT NULL,
                COMPONENT_ROLE VARCHAR(10) NOT NULL
                    CHECK (COMPONENT_ROLE IN ('ACTIVE', 'SALT')),
                INGREDIENT_ID INTEGER NOT NULL,
                COMPONENT_ORDER INTEGER NOT NULL CHECK (COMPONENT_ORDER >= 1),
                COMPONENT_STRENGTH VARCHAR(50),
                PRIMARY KEY (MEDICINE_ID, COMPONENT_ROLE, INGREDIENT_ID),
                UNIQUE (MEDICINE_ID, COMPONENT_ROLE, COMPONENT_ORDER),
                FOREIGN KEY (MEDICINE_ID) REFERENCES MEDICINES(MEDICINE_ID) ON DELETE CASCADE,
                FOREIGN KEY (INGREDIENT_ID) REFERENCES INGREDIENTS(INGREDIENT_ID) ON DELETE RESTRICT
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS MEDICINE_CATEGORIES (
                CATEGORY_ID INTEGER PRIMARY KEY AUTOINCREMENT,
                CATEGORY_NAME VARCHAR(100) NOT NULL,
                CATEGORY_KEY VARCHAR(100) NOT NULL UNIQUE
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS MEDICINE_CATEGORY_MAP (
                MEDICINE_ID INTEGER NOT NULL,
                CATEGORY_ID INTEGER NOT NULL,
                CATEGORY_ORDER INTEGER NOT NULL CHECK (CATEGORY_ORDER >= 1),
                PRIMARY KEY (MEDICINE_ID, CATEGORY_ID),
                UNIQUE (MEDICINE_ID, CATEGORY_ORDER),
                FOREIGN KEY (MEDICINE_ID) REFERENCES MEDICINES(MEDICINE_ID) ON DELETE CASCADE,
                FOREIGN KEY (CATEGORY_ID) REFERENCES MEDICINE_CATEGORIES(CATEGORY_ID) ON DELETE RESTRICT
            )
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS IDX_MEDICINE_INGREDIENT_LOOKUP "
            "ON MEDICINE_INGREDIENTS (COMPONENT_ROLE, INGREDIENT_ID, MEDICINE_ID)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS IDX_MEDICINE_CATEGORY_LOOKUP "
            "ON MEDICINE_CATEGORY_MAP (CATEGORY_ID, MEDICINE_ID)"
        )

        medicines = connection.execute(
            """
            SELECT MEDICINE_ID, GENERIC_NAME, CATEGORY, SALT_COMPOSITION, FORMULATION_STRENGTH
            FROM MEDICINES
            ORDER BY MEDICINE_ID
            """
        ).fetchall()
        for row in medicines:
            medicine_id = int(row["MEDICINE_ID"])
            active_ingredients = _split_values(row["GENERIC_NAME"], r"\s*\+\s*")
            categories = _split_values(row["CATEGORY"], r"\s*/\s*")
            salts = _split_values(row["SALT_COMPOSITION"], r"\s*\+\s*")
            if not active_ingredients or not categories:
                raise RuntimeError(
                    f"Medicine {medicine_id} has no active ingredient or category; migration stopped."
                )

            strengths = _split_ordered_values(row["FORMULATION_STRENGTH"], r"\s*/\s*")
            component_strengths = (
                strengths
                if len(active_ingredients) > 1
                and len(strengths) == len(active_ingredients)
                and all(
                    re.match(r"^\d+(?:\.\d+)?\s*\S+", strength)
                    for strength in strengths
                )
                else []
            )
            for role, labels in (("ACTIVE", active_ingredients), ("SALT", salts)):
                for position, label in enumerate(labels, start=1):
                    ingredient_id = _get_or_create_id(
                        connection,
                        "INGREDIENTS",
                        "INGREDIENT_ID",
                        "INGREDIENT_NAME",
                        "INGREDIENT_KEY",
                        label,
                    )
                    component_strength = (
                        component_strengths[position - 1]
                        if role == "ACTIVE" and component_strengths
                        else None
                    )
                    connection.execute(
                        """
                        INSERT OR IGNORE INTO MEDICINE_INGREDIENTS
                            (MEDICINE_ID, COMPONENT_ROLE, INGREDIENT_ID, COMPONENT_ORDER, COMPONENT_STRENGTH)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (medicine_id, role, ingredient_id, position, component_strength),
                    )
            if component_strengths:
                connection.execute(
                    "UPDATE MEDICINES SET FORMULATION_STRENGTH = NULL WHERE MEDICINE_ID = ?",
                    (medicine_id,),
                )

            for position, label in enumerate(categories, start=1):
                category_id = _get_or_create_id(
                    connection,
                    "MEDICINE_CATEGORIES",
                    "CATEGORY_ID",
                    "CATEGORY_NAME",
                    "CATEGORY_KEY",
                    label,
                )
                connection.execute(
                    """
                    INSERT OR IGNORE INTO MEDICINE_CATEGORY_MAP
                        (MEDICINE_ID, CATEGORY_ID, CATEGORY_ORDER)
                    VALUES (?, ?, ?)
                    """,
                    (medicine_id, category_id, position),
                )

        connection.execute("DROP INDEX IF EXISTS IDX_MEDS_GENERIC")
        connection.execute("DROP INDEX IF EXISTS IDX_MEDS_SALT")
        for column in ("GENERIC_NAME", "CATEGORY", "SALT_COMPOSITION"):
            connection.execute(f'ALTER TABLE MEDICINES DROP COLUMN "{column}"')

        prescription_columns = {
            row["name"].upper()
            for row in connection.execute('PRAGMA table_info("PRESCRIPTIONS")')
        }
        if "ASSIGNED_DOCTOR_ID" not in prescription_columns:
            connection.execute(
                "ALTER TABLE PRESCRIPTIONS ADD COLUMN ASSIGNED_DOCTOR_ID INTEGER "
                "REFERENCES DOCTORS(DOCTOR_ID) ON DELETE SET NULL"
            )

        missing_links = connection.execute(
            """
            SELECT COUNT(*) FROM MEDICINES AS m
            WHERE NOT EXISTS (
                SELECT 1 FROM MEDICINE_INGREDIENTS AS mi
                WHERE mi.MEDICINE_ID = m.MEDICINE_ID AND mi.COMPONENT_ROLE = 'ACTIVE'
            ) OR NOT EXISTS (
                SELECT 1 FROM MEDICINE_CATEGORY_MAP AS mc
                WHERE mc.MEDICINE_ID = m.MEDICINE_ID
            )
            """
        ).fetchone()[0]
        if missing_links:
            raise RuntimeError(f"{missing_links} medicine(s) are missing normalized relations.")

        violations = list(connection.execute("PRAGMA foreign_key_check"))
        if violations:
            raise RuntimeError(
                f"Migration produced foreign-key violations ({len(violations)}); changes rolled back."
            )
        connection.execute(
            "INSERT INTO SCHEMA_MIGRATIONS (MIGRATION_ID) VALUES (?)",
            (MIGRATION_ID,),
        )
        connection.commit()
        print(f"Migrated {len(medicines)} medicines to normalized ingredient/category tables.")
        print(f"Verified backup: {backup_path}")
        return backup_path
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Normalize the SQLite medicine catalog.")
    parser.add_argument(
        "--db",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "medbliz.db",
        help="Path to the SQLite database (defaults to the repository medbliz.db).",
    )
    args = parser.parse_args()
    migrate(args.db.resolve())
