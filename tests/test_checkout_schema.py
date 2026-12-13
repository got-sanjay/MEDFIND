import unittest

from pydantic import ValidationError

from app.schemas.order_schema import DeliveryAddressRequest, OrderCreateRequest, OrderEditRequest
from app.schemas.patient_schema import PatientAddressCreateRequest, PatientProfileUpdateRequest


class OrderCreateRequestTests(unittest.TestCase):
    def test_existing_pickup_order_defaults_to_pickup(self) -> None:
        request = OrderCreateRequest(
            pharmacy_id=1,
            items=[{"medicine_id": 10, "quantity": 1}],
        )

        self.assertEqual(request.fulfillment_type, "PICKUP")
        self.assertIsNone(request.delivery_address)

    def test_delivery_order_requires_complete_destination(self) -> None:
        with self.assertRaises(ValidationError):
            OrderCreateRequest(
                pharmacy_id=1,
                fulfillment_type="DELIVERY",
                items=[{"medicine_id": 10, "quantity": 1}],
            )

        address = DeliveryAddressRequest(
            address_line1="  12 Main Road ",
            city="Coimbatore",
            state="Tamil Nadu",
            postal_code="641001",
        )
        request = OrderCreateRequest(
            pharmacy_id=1,
            fulfillment_type="DELIVERY",
            delivery_address=address,
            items=[{"medicine_id": 10, "quantity": 1}],
        )

        self.assertEqual(request.delivery_address.address_line1, "12 Main Road")

    def test_order_edit_requires_delivery_address_and_unique_medicine_lines(self) -> None:
        with self.assertRaises(ValidationError):
            OrderEditRequest(
                fulfillment_type="DELIVERY",
                items=[{"medicine_id": 10, "quantity": 1}],
            )

        with self.assertRaises(ValidationError):
            OrderEditRequest(
                fulfillment_type="PICKUP",
                items=[
                    {"medicine_id": 10, "quantity": 1},
                    {"medicine_id": 10, "quantity": 2},
                ],
            )


class PatientProfileUpdateRequestTests(unittest.TestCase):
    def test_contact_and_optional_delivery_details_are_accepted(self) -> None:
        profile = PatientProfileUpdateRequest(
            name="  Example Patient ",
            phone_number="+919876543210",
            address_line1="",
            city="Coimbatore",
        )

        self.assertEqual(profile.name, "Example Patient")
        self.assertIsNone(profile.address_line1)
        self.assertEqual(profile.city, "Coimbatore")

    def test_saved_address_requires_a_complete_destination(self) -> None:
        address = PatientAddressCreateRequest(
            label="  Work ",
            address_line1="  5 Market Road ",
            address_line2=" ",
            city=" Coimbatore ",
            state=" Tamil Nadu ",
            postal_code="641001",
        )

        self.assertEqual(address.label, "Work")
        self.assertEqual(address.address_line1, "5 Market Road")
        self.assertIsNone(address.address_line2)

        with self.assertRaises(ValidationError):
            PatientAddressCreateRequest(
                address_line1="5 Market Road",
                city="Coimbatore",
                state="Tamil Nadu",
                postal_code="",
            )


if __name__ == "__main__":
    unittest.main()
