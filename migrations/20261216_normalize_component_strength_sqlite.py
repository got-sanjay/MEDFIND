import argparse
import re
import sqlite3
from datetime import datetime
from pathlib import Path


MIGRATION_ID = "20261216_normalize_component_strength_sqlite"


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


def _strength_parts(value: str | None) -> list[str]:
    if not value:
        return []
    return [part.strip() for part in re.split(r"\s*/\s*", value) if part.strip()]


def _is_component_strength(value: str) -> bool:
    return bool(re.match(r"^\d+(?:\.\d+)?\s*\S+", value))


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
        if not has_migration_table:
            raise RuntimeError("The medicine 4NF migration must be applied first.")
        if connection.execute(
            "SELECT 1 FROM SCHEMA_MIGRATIONS WHERE MIGRATION_ID = ?",
            (MIGRATION_ID,),
        ).fetchone():
            print(f"{MIGRATION_ID} is already applied.")
            return None

        backup_path = _backup_database(database_path)
        connection.execute("BEGIN IMMEDIATE")
        medicines = connection.execute(
            """
            SELECT MEDICINE_ID, FORMULATION_STRENGTH
            FROM MEDICINES
            ORDER BY MEDICINE_ID
            """
        ).fetchall()
        normalized_count = 0
        retained_label_count = 0
        for medicine in medicines:
            medicine_id = medicine["MEDICINE_ID"]
            components = connection.execute(
                """
                SELECT INGREDIENT_ID, COMPONENT_STRENGTH
                FROM MEDICINE_INGREDIENTS
                WHERE MEDICINE_ID = ? AND COMPONENT_ROLE = 'ACTIVE'
                ORDER BY COMPONENT_ORDER
                """,
                (medicine_id,),
            ).fetchall()
            if (
                medicine["FORMULATION_STRENGTH"] is None
                and len(components) > 1
                and all(component["COMPONENT_STRENGTH"] for component in components)
            ):
                normalized_count += 1
                continue

            parts = _strength_parts(medicine["FORMULATION_STRENGTH"])
            can_normalize = (
                len(components) > 1
                and len(parts) == len(components)
                and all(_is_component_strength(part) for part in parts)
            )
            if can_normalize:
                for component, strength in zip(components, parts, strict=True):
                    connection.execute(
                        """
                        UPDATE MEDICINE_INGREDIENTS
                        SET COMPONENT_STRENGTH = ?
                        WHERE MEDICINE_ID = ?
                          AND COMPONENT_ROLE = 'ACTIVE'
                          AND INGREDIENT_ID = ?
                        """,
                        (strength, medicine_id, component["INGREDIENT_ID"]),
                    )
                connection.execute(
                    "UPDATE MEDICINES SET FORMULATION_STRENGTH = NULL WHERE MEDICINE_ID = ?",
                    (medicine_id,),
                )
                normalized_count += 1
            else:
                connection.execute(
                    """
                    UPDATE MEDICINE_INGREDIENTS
                    SET COMPONENT_STRENGTH = NULL
                    WHERE MEDICINE_ID = ? AND COMPONENT_ROLE = 'ACTIVE'
                    """,
                    (medicine_id,),
                )
                if medicine["FORMULATION_STRENGTH"] is not None:
                    retained_label_count += 1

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
        print(f"Normalized component strengths for {normalized_count} combination medicine(s).")
        print(f"Kept {retained_label_count} product-level formulation label(s) unchanged.")
        print(f"Verified backup: {backup_path}")
        return backup_path
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Move explicit combination strengths to ingredient relations."
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "medbliz.db",
        help="Path to the SQLite database (defaults to the repository medbliz.db).",
    )
    args = parser.parse_args()
    migrate(args.db.resolve())
