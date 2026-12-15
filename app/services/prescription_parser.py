import re
from dataclasses import dataclass, field
from typing import TypedDict


_STRENGTH_PATTERN = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|iu|units?|%)"
    r"(?:\s*/\s*\d+(?:\.\d+)?\s*(?:ml|g|mg))?\b",
    re.IGNORECASE,
)
_FORM_PATTERN = re.compile(
    r"\b(?:tablets?|tabs?|capsules?|caps?|syrups?|suspensions?|"
    r"injections?|injs?|creams?|ointments?|drops?|inhalers?|patches?|suppositories)\b",
    re.IGNORECASE,
)
_INSTRUCTION_PATTERN = re.compile(
    r"\b(?:take|apply|use|inhale|instill|once|twice|thrice|daily|weekly|"
    r"every|morning|night|bedtime|before|after|with|for\s+\d+|"
    r"od|bd|bid|tid|qid|hs|sos)\b|\b\d+\s*-\s*\d+\s*-\s*\d+\b",
    re.IGNORECASE,
)
_DIRECTION_START_PATTERN = re.compile(
    r"^(?:x\s*\d|\d+\s*-\s*\d+(?:\s*-\s*\d+)?|for\s+\d+|"
    r"od\b|bd\b|bid\b|tid\b|qid\b|hs\b|sos\b|"
    r"daily\b|weekly\b|once\b|twice\b|every\b|morning\b|night\b|"
    r"before\b|befoe\b|after\b|meal\b|mea\b|with\b|take\b|apply\b|use\b)",
    re.IGNORECASE,
)
_MEDICATION_PREFIX = re.compile(
    r"^\s*(?:tablets?|tabs?|capsules?|caps?|syrups?|suspensions?|"
    r"injections?|injs?|creams?|ointments?|drops?|inhalers?|patches?|"
    r"suppositories)\b[\s.:-]*(.*)$",
    re.IGNORECASE,
)
_DOSAGE_FORM_PREFIX = re.compile(
    r"^(?:tablets?|tabs?|capsules?|caps?|syrups?|suspensions?|"
    r"injections?|injs?|creams?|ointments?|drops?|inhalers?|patches?|"
    r"suppositories)\b[\s.:-]*",
    re.IGNORECASE,
)
_ADVICE_PREFIX = re.compile(r"^\s*adv(?:ice)?\s*[:.-]\s*(.*)$", re.IGNORECASE)
_FOOTER_PATTERN = re.compile(
    r"^\s*(?:ph(?:one)?\s*:|tel\s*:|web\s*:|email\s*:|www\.|https?://|@)",
    re.IGNORECASE,
)
_HEADER_PATTERN = re.compile(
    r"^\s*(?:patient|prescription|doctor|dr\.?|clinic|hospital|date|age|"
    r"diagnosis|allerg(?:y|ies)|phone|address)\s*[:#-]",
    re.IGNORECASE,
)
_LINE_NUMBER_PREFIX = re.compile(r"^\s*(?:(?:rx)\s*[:#-]?\s*)?(?:\d+[.)]\s*)?", re.IGNORECASE)
_BARE_STRENGTH_PATTERN = re.compile(r"\b\d{2,4}\b")
_SENTENCE_BOUNDARY = re.compile(r"(?<=[a-z0-9])\.\s+(?=[A-Z0-9])")


class ParsedMedication(TypedDict):
    medicine_name: str
    strength: str | None
    directions: str | None
    source_text: str


@dataclass
class _MedicationBlock:
    name_lines: list[str] = field(default_factory=list)
    direction_lines: list[str] = field(default_factory=list)
    source_lines: list[str] = field(default_factory=list)
    directions_started: bool = False


def _clean_fragment(value: str) -> str:
    value = " ".join(value.split())
    value = re.sub(r"(?<=[A-Za-z])(?=\d)", " ", value)
    value = re.sub(r"(?<=\d)(?=[A-Za-z])", " ", value)
    return re.sub(r"\s+", " ", value).strip(" .,:;-")


def _join_fragments(values: list[str]) -> str:
    return _clean_fragment(" ".join(value for value in values if value.strip()))


def _build_medication(block: _MedicationBlock) -> ParsedMedication | None:
    name_text = _join_fragments(block.name_lines)
    if not name_text:
        return None

    strength_match = _STRENGTH_PATTERN.search(name_text)
    form_match = _FORM_PATTERN.search(name_text)
    instruction_match = _INSTRUCTION_PATTERN.search(name_text)
    boundaries = [
        match.start()
        for match in (strength_match, form_match, instruction_match)
        if match is not None
    ]
    name_end = min(boundaries) if boundaries else len(name_text)
    medicine_name = _clean_fragment(name_text[:name_end])
    if form_match and _BARE_STRENGTH_PATTERN.search(medicine_name):
        medicine_name = re.sub(r"\s+[1-9]$", "", medicine_name)
    if not medicine_name:
        return None

    inline_directions = name_text[name_end:]
    if strength_match and strength_match.start() >= name_end:
        relative_start = strength_match.start() - name_end
        relative_end = strength_match.end() - name_end
        inline_directions = (
            inline_directions[:relative_start] + inline_directions[relative_end:]
        )
    directions = _join_fragments([inline_directions, *block.direction_lines]) or None

    return {
        "medicine_name": medicine_name,
        "strength": strength_match.group(0) if strength_match else None,
        "directions": directions,
        "source_text": " ".join(block.source_lines),
    }


def _collect_explicit_blocks(
    text: str,
) -> tuple[list[ParsedMedication], list[str], set[int]]:
    medication_blocks: list[_MedicationBlock] = []
    parsed_advice: list[str] = []
    consumed_lines: set[int] = set()
    current_medication: _MedicationBlock | None = None
    current_advice: list[str] | None = None
    footer_started = False

    def flush_current() -> None:
        nonlocal current_medication, current_advice
        if current_medication is not None:
            medication_blocks.append(current_medication)
        if current_advice is not None:
            advice_text = _join_fragments(current_advice)
            if advice_text:
                parsed_advice.append(advice_text)
        current_medication = None
        current_advice = None

    for line_index, raw_line in enumerate(text.splitlines()):
        line = " ".join(raw_line.split()).strip()
        if not line:
            continue
        if footer_started:
            consumed_lines.add(line_index)
            continue
        if _FOOTER_PATTERN.match(line):
            consumed_lines.add(line_index)
            if current_medication is not None or current_advice is not None:
                flush_current()
                footer_started = True
            continue

        medication_match = _MEDICATION_PREFIX.match(line)
        advice_match = _ADVICE_PREFIX.match(line)
        if medication_match:
            flush_current()
            consumed_lines.add(line_index)
            current_medication = _MedicationBlock(source_lines=[line])
            remainder = medication_match.group(1).strip()
            if len(remainder.strip(" .,:;-")) > 1:
                if _DIRECTION_START_PATTERN.match(remainder):
                    current_medication.direction_lines.append(remainder)
                    current_medication.directions_started = True
                else:
                    current_medication.name_lines.append(remainder)
            continue
        if advice_match:
            flush_current()
            consumed_lines.add(line_index)
            current_advice = []
            if advice_match.group(1).strip():
                current_advice.append(advice_match.group(1))
            continue

        if current_medication is not None:
            consumed_lines.add(line_index)
            current_medication.source_lines.append(line)
            if (
                current_medication.directions_started
                or _DIRECTION_START_PATTERN.match(line)
            ):
                current_medication.directions_started = True
                current_medication.direction_lines.append(line)
            else:
                current_medication.name_lines.append(line)
        elif current_advice is not None:
            consumed_lines.add(line_index)
            current_advice.append(line)

    flush_current()
    medications = [
        parsed
        for block in medication_blocks
        if (parsed := _build_medication(block)) is not None
    ]
    return medications, parsed_advice, consumed_lines


def _parse_generic_candidate(line: str) -> ParsedMedication | None:
    if not line or _HEADER_PATTERN.match(line):
        return None

    cleaned = _LINE_NUMBER_PREFIX.sub("", line).strip()
    cleaned = _DOSAGE_FORM_PREFIX.sub("", cleaned).strip()
    strength_match = _STRENGTH_PATTERN.search(cleaned)
    form_match = _FORM_PATTERN.search(cleaned)
    instruction_match = _INSTRUCTION_PATTERN.search(cleaned)
    if not (
        strength_match
        or form_match
        or (instruction_match and _BARE_STRENGTH_PATTERN.search(cleaned))
    ):
        return None

    boundaries = [
        match.start()
        for match in (strength_match, form_match, instruction_match)
        if match is not None
    ]
    name_end = min(boundaries)
    medicine_name = _clean_fragment(cleaned[:name_end])
    if form_match and _BARE_STRENGTH_PATTERN.search(medicine_name):
        medicine_name = re.sub(r"\s+[1-9]$", "", medicine_name)
    if not medicine_name or (instruction_match and instruction_match.start() == 0):
        return None

    directions = cleaned[name_end:]
    if strength_match and strength_match.start() >= name_end:
        relative_start = strength_match.start() - name_end
        relative_end = strength_match.end() - name_end
        directions = directions[:relative_start] + directions[relative_end:]
    return {
        "medicine_name": medicine_name,
        "strength": strength_match.group(0) if strength_match else None,
        "directions": _clean_fragment(directions) or None,
        "source_text": line,
    }


def parse_prescription_medications(text: str | None) -> list[ParsedMedication]:
    """Group OCR prescription fragments without guessing unclear medicine text."""
    if not text:
        return []

    medications, _, consumed_lines = _collect_explicit_blocks(text)
    seen = {medication["source_text"].casefold() for medication in medications}
    for line_index, raw_line in enumerate(text.splitlines()):
        if line_index in consumed_lines:
            continue
        for segment in _SENTENCE_BOUNDARY.split(raw_line):
            line = " ".join(segment.split()).strip(" -:;.")
            medication = _parse_generic_candidate(line)
            if medication is None:
                continue
            dedupe_key = medication["source_text"].casefold()
            if dedupe_key not in seen:
                medications.append(medication)
                seen.add(dedupe_key)
    return medications


def parse_prescription_advice(text: str | None) -> list[str]:
    if not text:
        return []
    _, advice, _ = _collect_explicit_blocks(text)
    return advice
