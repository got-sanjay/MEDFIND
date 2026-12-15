import csv
import io
import re
import zipfile
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from openpyxl import load_workbook


MAX_IMPORT_ROWS = 1000
MAX_IMPORT_BYTES = 5 * 1024 * 1024
MAX_IMPORT_COLUMNS = 30


@dataclass(frozen=True)
class InventoryImportRow:
    row_number: int
    medicine_name: str
    generic_name: str | None
    strength: str | None
    category: str | None
    is_scheduled_drug: bool | None
    batch_number: str
    stock_quantity: int | None
    unit_price: Decimal | None
    expiry_date: date | None
    reorder_threshold: int | None


def parse_inventory_file(filename: str, content: bytes) -> list[InventoryImportRow]:
    suffix = Path(filename).suffix.lower()
    if suffix not in {".csv", ".xlsx"}:
        raise ValueError("Upload a .csv or .xlsx inventory file.")
    if not content:
        raise ValueError("The uploaded inventory file is empty.")
    if len(content) > MAX_IMPORT_BYTES:
        raise ValueError("Inventory files must be 5 MB or smaller.")

    rows = _read_csv_rows(content) if suffix == ".csv" else _read_xlsx_rows(content)
    if not rows:
        raise ValueError("The inventory file has no header row.")

    headers = [_normalize_header(value) for value in rows[0]]
    columns = _resolve_columns(headers)
    records: list[InventoryImportRow] = []
    errors: list[str] = []

    for row_number, values in enumerate(rows[1:], start=2):
        if not any(_cell_text(value) for value in values):
            continue
        if len(records) + len(errors) >= MAX_IMPORT_ROWS:
            raise ValueError(f"Inventory files can contain at most {MAX_IMPORT_ROWS} data rows.")

        row = {
            column: values[index] if index < len(values) else None
            for column, index in columns.items()
        }
        try:
            records.append(_parse_row(row_number, row))
        except ValueError as exc:
            errors.append(f"Row {row_number}: {exc}")

    if errors:
        raise ValueError("; ".join(errors[:20]))
    if not records:
        raise ValueError("The inventory file has no data rows.")
    return records


def _read_csv_rows(content: bytes) -> list[list[Any]]:
    try:
        text = content.decode("utf-8-sig")
        return [
            row[:MAX_IMPORT_COLUMNS]
            for row in csv.reader(io.StringIO(text, newline=""))
        ]
    except (UnicodeDecodeError, csv.Error) as exc:
        raise ValueError("Could not read the CSV file. Save it as UTF-8 CSV and try again.") from exc


def _read_xlsx_rows(content: bytes) -> list[list[Any]]:
    workbook = None
    try:
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        worksheet = workbook.active
        return [
            list(row)
            for row in worksheet.iter_rows(
                min_row=1,
                max_row=MAX_IMPORT_ROWS + 2,
                max_col=MAX_IMPORT_COLUMNS,
                values_only=True,
            )
        ]
    except (OSError, KeyError, IndexError, zipfile.BadZipFile, ValueError) as exc:
        raise ValueError("Could not read the Excel file. Check that it is a valid .xlsx workbook.") from exc
    finally:
        if workbook is not None:
            workbook.close()


def _normalize_header(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "_", _cell_text(value).casefold()).strip("_")


def _resolve_columns(headers: list[str]) -> dict[str, int]:
    columns: dict[str, int] = {}
    medicine_headers = {"medicine_name", "medicine", "brand_name"}
    for index, header in enumerate(headers):
        if header in medicine_headers:
            columns["medicine_name"] = index
            break
    if "medicine_name" not in columns and "generic_name" in headers:
        columns["medicine_name"] = headers.index("generic_name")

    aliases = {
        "generic_name": {"generic_name"},
        "strength": {"strength", "formulation_strength"},
        "category": {"category", "therapeutic_class"},
        "is_scheduled_drug": {"is_scheduled_drug", "rx_required", "prescription_required"},
        "batch_number": {"batch_number", "batch"},
        "stock_quantity": {"stock_quantity", "stock_qty", "quantity", "stock"},
        "unit_price": {"unit_price", "unit_mrp_inr", "mrp", "price"},
        "expiry_date": {"expiry_date", "expiry"},
        "reorder_threshold": {"reorder_threshold"},
    }
    for field, names in aliases.items():
        matching = [index for index, header in enumerate(headers) if header in names]
        if matching:
            columns[field] = matching[0]
    missing = {"medicine_name", "batch_number"} - columns.keys()
    if missing:
        raise ValueError(
            "Required columns are medicine_name and batch_number. "
            "The medicine dataset columns brand_name, generic_name, batch_number, stock_qty, "
            "unit_mrp_inr, and expiry_date are also supported."
        )
    return columns


def _parse_row(row_number: int, row: dict[str, Any]) -> InventoryImportRow:
    medicine_name = _cell_text(row.get("medicine_name"))
    batch_number = _cell_text(row.get("batch_number"))
    if not medicine_name:
        raise ValueError("medicine_name is required.")
    if not batch_number:
        raise ValueError("batch_number is required.")
    if len(batch_number) > 50:
        raise ValueError("batch_number cannot exceed 50 characters.")

    stock_quantity = _parse_quantity(row.get("stock_quantity"))
    unit_price = _parse_price(row.get("unit_price"))
    expiry_date = _parse_expiry(row.get("expiry_date"))
    reorder_threshold = _parse_quantity(row.get("reorder_threshold"), "reorder_threshold")
    if (
        stock_quantity is None
        and unit_price is None
        and expiry_date is None
        and reorder_threshold is None
    ):
        raise ValueError("Provide at least one inventory value to update.")

    strength = _cell_text(row.get("strength")) or None
    generic_name = _cell_text(row.get("generic_name")) or None
    category = _cell_text(row.get("category")) or None
    is_scheduled_drug = _parse_bool(row.get("is_scheduled_drug"))
    return InventoryImportRow(
        row_number=row_number,
        medicine_name=medicine_name,
        generic_name=generic_name,
        strength=strength,
        category=category,
        is_scheduled_drug=is_scheduled_drug,
        batch_number=batch_number,
        stock_quantity=stock_quantity,
        unit_price=unit_price,
        expiry_date=expiry_date,
        reorder_threshold=reorder_threshold,
    )


def _parse_quantity(value: Any, field: str = "stock_quantity") -> int | None:
    text = _cell_text(value)
    if not text:
        return None
    try:
        number = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"{field} must be a whole number.") from exc
    if (
        not number.is_finite()
        or number < 0
        or number > 2_147_483_647
        or number != number.to_integral_value()
    ):
        raise ValueError(f"{field} must be a non-negative whole number.")
    return int(number)


def _parse_price(value: Any) -> Decimal | None:
    text = _cell_text(value)
    if not text:
        return None
    try:
        price = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError("unit_price must be a valid amount.") from exc
    if not price.is_finite() or price < 0 or price > Decimal("99999999.99"):
        raise ValueError("unit_price must be non-negative with at most two decimal places.")
    try:
        has_excess_precision = price.quantize(Decimal("0.01")) != price
    except InvalidOperation as exc:
        raise ValueError("unit_price must be non-negative with at most two decimal places.") from exc
    if has_excess_precision:
        raise ValueError("unit_price must be non-negative with at most two decimal places.")
    return price


def _parse_expiry(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value

    text = _cell_text(value)
    for date_format in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(text, date_format).date()
        except ValueError:
            continue
    raise ValueError("expiry_date must use YYYY-MM-DD or DD/MM/YYYY format.")


def _parse_bool(value: Any) -> bool | None:
    text = _cell_text(value).casefold()
    if not text:
        return None
    if text in {"true", "1", "yes", "y"}:
        return True
    if text in {"false", "0", "no", "n"}:
        return False
    raise ValueError("rx_required must be true or false.")


def _cell_text(value: Any) -> str:
    return "" if value is None else str(value).strip()
