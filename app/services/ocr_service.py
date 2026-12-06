from functools import lru_cache
from io import BytesIO
import logging
from typing import Any, NamedTuple

MAX_PDF_PAGES = 10
MAX_IMAGE_PIXELS = 25_000_000
MAX_PDF_PIXELS = 40_000_000
PDF_RENDER_SCALE = 3
logger = logging.getLogger(__name__)


class OCRResult(NamedTuple):
    text: str
    confidence: float | None


class InvalidPrescriptionFile(Exception):
    pass


class OCRUnavailableError(Exception):
    pass


class OCRProcessingError(Exception):
    pass


@lru_cache(maxsize=1)
def _get_ocr_engine() -> Any:
    try:
        from rapidocr_onnxruntime import RapidOCR
    except ImportError as exc:
        raise OCRUnavailableError("Install rapidocr_onnxruntime to enable local OCR.") from exc
    return RapidOCR()


def _image_array(contents: bytes) -> Any:
    try:
        import numpy as np
        from PIL import Image, UnidentifiedImageError

        with Image.open(BytesIO(contents)) as image:
            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise InvalidPrescriptionFile("The uploaded image dimensions are too large.")
            image.load()
            return np.asarray(image.convert("RGB"))
    except ImportError as exc:
        raise OCRUnavailableError("Install Pillow and NumPy to enable image OCR.") from exc
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
        raise InvalidPrescriptionFile("The uploaded file is not a readable image.") from exc


def _pdf_images(contents: bytes) -> list[Any]:
    try:
        import numpy as np
        import pymupdf

        with pymupdf.open(stream=contents, filetype="pdf") as document:
            if not document.page_count:
                raise InvalidPrescriptionFile("The uploaded PDF has no pages.")
            if document.page_count > MAX_PDF_PAGES:
                raise InvalidPrescriptionFile(
                    f"PDFs may contain at most {MAX_PDF_PAGES} pages."
                )
            images = []
            total_pixels = 0
            for page in document:
                width = int(page.rect.width * PDF_RENDER_SCALE)
                height = int(page.rect.height * PDF_RENDER_SCALE)
                total_pixels += width * height
                if width * height > MAX_IMAGE_PIXELS or total_pixels > MAX_PDF_PIXELS:
                    raise InvalidPrescriptionFile("The uploaded PDF dimensions are too large.")
                pixmap = page.get_pixmap(
                    matrix=pymupdf.Matrix(PDF_RENDER_SCALE, PDF_RENDER_SCALE),
                    alpha=False,
                )
                images.append(
                    np.frombuffer(pixmap.samples, dtype=np.uint8).reshape(
                        pixmap.height,
                        pixmap.width,
                        pixmap.n,
                    )
                )
            return images
    except ImportError as exc:
        raise OCRUnavailableError("Install PyMuPDF and NumPy to enable PDF OCR.") from exc
    except InvalidPrescriptionFile:
        raise
    except (pymupdf.FileDataError, pymupdf.EmptyFileError, ValueError, RuntimeError) as exc:
        raise InvalidPrescriptionFile("The uploaded PDF could not be read.") from exc


def extract_prescription_text(contents: bytes, file_ext: str) -> OCRResult:
    if file_ext == ".pdf":
        images = _pdf_images(contents)
    else:
        images = [_image_array(contents)]

    extracted_lines: list[str] = []
    confidences: list[float] = []
    try:
        engine = _get_ocr_engine()
        for image in images:
            result, _ = engine(image)
            if not result:
                continue
            for _, text, confidence in result:
                cleaned_text = text.strip()
                if cleaned_text:
                    extracted_lines.append(cleaned_text)
                    confidences.append(float(confidence))
    except OCRUnavailableError:
        raise
    except Exception as exc:
        logger.exception("Local prescription OCR failed.")
        raise OCRProcessingError(
            "OCR could not process this prescription. Try a clear, upright image or PDF."
        ) from exc

    if not extracted_lines:
        return OCRResult(text="", confidence=None)

    confidence = sum(confidences) / len(confidences) * 100
    return OCRResult(text="\n".join(extracted_lines), confidence=confidence)
