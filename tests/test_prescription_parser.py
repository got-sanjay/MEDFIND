import unittest

from app.schemas.prescription_schema import PrescriptionResponse
from app.services.prescription_parser import (
    parse_prescription_advice,
    parse_prescription_medications,
)


class PrescriptionParserTests(unittest.TestCase):
    def test_extracts_medication_name_strength_and_raw_directions(self) -> None:
        result = parse_prescription_medications(
            "Patient: Alex\n"
            "1. Tab. Paracetamol 500 mg 1-0-1 for 5 days\n"
            "Date: 2026-03-01"
        )

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["medicine_name"], "Paracetamol")
        self.assertEqual(result[0]["strength"], "500 mg")
        self.assertEqual(result[0]["directions"], "1-0-1 for 5 days")

    def test_ignores_duplicate_and_unrelated_lines(self) -> None:
        result = parse_prescription_medications(
            "Patient: Alex\n"
            "Vitamin C 250 mg once daily\n"
            "Vitamin C 250 mg once daily\n"
            "Please return after 5 days"
        )

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["medicine_name"], "Vitamin C")

    def test_extracts_multiple_medicines_from_one_ocr_line(self) -> None:
        result = parse_prescription_medications(
            "Rx: Augmentin 625 Duo 1 tab BD x 5 days. Dolo 650 SOS."
        )

        self.assertEqual(
            [medication["medicine_name"] for medication in result],
            ["Augmentin 625 Duo", "Dolo 650"],
        )
        self.assertEqual(result[0]["directions"], "tab BD x 5 days")
        self.assertEqual(result[1]["directions"], "SOS")

    def test_groups_fragmented_ocr_and_ignores_clinic_branding(self) -> None:
        ocr_text = (
            "SmileDesigning|Teeth Whitening\n"
            "THE WHITE TUSK\n"
            "Dental Implants|General Dentistry\n"
            "@/whitetuskdental\n"
            "Bansaee\n"
            "Me.Sachn\n"
            "2/101\n"
            "281m\n"
            "Tab.Augmentin62Sm\n"
            "x5days\n"
            "meal\n"
            "Tab-E\n"
            "Enzgf lam\n"
            "x5day\n"
            "befoe\n"
            "x5dayg\n"
            "mea\n"
            "Adv:Hexiqel\n"
            "gmpant\n"
            "massage\n"
            "xlweek\n"
            "Ph:+910000000000|Web:example.test|Email:clinic@example.test"
        )

        medications = parse_prescription_medications(ocr_text)

        self.assertEqual(
            [medication["medicine_name"] for medication in medications],
            ["Augmentin 62 Sm", "Enzgf lam"],
        )
        self.assertEqual(medications[0]["directions"], "x 5 days meal")
        self.assertEqual(
            medications[1]["directions"],
            "x 5 day befoe x 5 dayg mea",
        )
        self.assertEqual(
            parse_prescription_advice(ocr_text),
            ["Hexiqel gmpant massage xlweek"],
        )

    def test_response_exposes_parsed_candidates_from_saved_ocr_text(self) -> None:
        prescription = PrescriptionResponse(
            prescription_id=1,
            patient_id=2,
            image_url="/prescription.png",
            cv_extracted_text="Amoxicillin 250 mg capsule twice daily",
            cv_verification_status="PENDING",
            uploaded_at="2026-03-01T10:00:00",
        )

        self.assertEqual(
            prescription.model_dump()["parsed_medications"][0]["medicine_name"],
            "Amoxicillin",
        )
        self.assertEqual(prescription.model_dump()["parsed_advice"], [])


if __name__ == "__main__":
    unittest.main()
