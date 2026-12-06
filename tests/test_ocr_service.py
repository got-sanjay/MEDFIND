from io import BytesIO
import unittest
from unittest.mock import MagicMock, patch

import pymupdf
from PIL import Image

from app.services.ocr_service import (
    InvalidPrescriptionFile,
    OCRUnavailableError,
    extract_prescription_text,
)


class OCRServiceTests(unittest.TestCase):
    def _png_bytes(self, color: str = "white") -> bytes:
        image = Image.new("RGB", (32, 32), color=color)
        output = BytesIO()
        image.save(output, format="PNG")
        return output.getvalue()

    def _pdf_bytes(self, page_count: int = 1) -> bytes:
        document = pymupdf.open()
        for _ in range(page_count):
            document.new_page()
        contents = document.tobytes()
        document.close()
        return contents

    @patch("app.services.ocr_service._get_ocr_engine")
    def test_extracts_text_and_average_confidence(self, get_engine: MagicMock) -> None:
        engine = get_engine.return_value
        engine.return_value = (
            [([], "  Medicine One ", 0.8), ([], "Dosage 10 mg", 1.0)],
            0.01,
        )

        result = extract_prescription_text(self._png_bytes(), ".png")

        self.assertEqual(result.text, "Medicine One\nDosage 10 mg")
        self.assertEqual(result.confidence, 90.0)

    @patch("app.services.ocr_service._get_ocr_engine")
    def test_returns_empty_text_when_no_text_is_detected(self, get_engine: MagicMock) -> None:
        get_engine.return_value.return_value = (None, 0.01)

        result = extract_prescription_text(self._png_bytes(), ".png")

        self.assertEqual(result.text, "")
        self.assertIsNone(result.confidence)

    @patch("app.services.ocr_service._get_ocr_engine")
    def test_reads_pdf_pages(self, get_engine: MagicMock) -> None:
        get_engine.return_value.return_value = ([([], "Prescription text", 0.9)], 0.01)

        result = extract_prescription_text(self._pdf_bytes(page_count=2), ".pdf")

        self.assertEqual(result.text, "Prescription text\nPrescription text")
        self.assertEqual(result.confidence, 90.0)

    def test_rejects_invalid_image(self) -> None:
        with self.assertRaises(InvalidPrescriptionFile):
            extract_prescription_text(b"not an image", ".png")

    def test_rejects_pdf_with_too_many_pages(self) -> None:
        with self.assertRaises(InvalidPrescriptionFile):
            extract_prescription_text(self._pdf_bytes(page_count=11), ".pdf")

    @patch("app.services.ocr_service._get_ocr_engine")
    def test_reports_missing_ocr_engine(self, get_engine: MagicMock) -> None:
        get_engine.side_effect = OCRUnavailableError("OCR dependencies are missing.")

        with self.assertRaises(OCRUnavailableError):
            extract_prescription_text(self._png_bytes(), ".png")


if __name__ == "__main__":
    unittest.main()
