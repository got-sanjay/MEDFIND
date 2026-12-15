export type UserRole = 'PATIENT' | 'DOCTOR' | 'PHARMACY' | 'ADMIN';

export interface User {
  user_id: number;
  name: string;
  email: string;
  phone_number?: string;
  role: UserRole;
  is_verified?: number;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  role: UserRole;
  user_id: number;
}

export interface PatientProfile {
  user_id: number;
  name: string;
  email: string;
  phone_number: string;
  address_line1: string | null;
  address_line2: string | null;
  city: string | null;
  state: string | null;
  postal_code: string | null;
}

export interface DeliveryAddress {
  address_line1: string;
  address_line2?: string | null;
  city: string;
  state: string;
  postal_code: string;
}

export interface PatientAddress extends DeliveryAddress {
  address_id: number;
  patient_id: number;
  label: string;
}

export interface MedicineResult {
  medicine_id: number;
  brand_name: string;
  generic_name: string;
  dosage_form: string;
  strength: string;
  is_scheduled_drug: boolean;
  unit_price: number;
  stock_quantity: number;
  batch_number: string;
  pharmacy_id: number;
  pharmacy_name: string;
  pharmacy_address: string;
  pharmacy_latitude: number;
  pharmacy_longitude: number;
  haversine_distance_km: number;
  verified_partner?: boolean;
}

export interface MedicineSuggestion {
  medicine_id: number;
  brand_name: string;
  generic_name: string;
  formulation_strength: string | null;
}

export interface Prescription {
  prescription_id: number;
  patient_id: number;
  image_url: string;
  cv_extracted_text?: string | null;
  cv_confidence_score?: number | string | null;
  cv_verification_status: 'PENDING' | 'PASSED' | 'FLAGGED_SUSPICIOUS' | 'UNREADABLE';
  detected_doctor_reg?: string | null;
  detected_hospital_name?: string | null;
  assigned_doctor_id?: number | null;
  assigned_doctor_name?: string | null;
  uploaded_at: string;
  parsed_medications: {
    medicine_name: string;
    strength: string | null;
    directions: string | null;
    source_text: string;
  }[];
  parsed_advice: string[];
  verification_logs: {
    verification_id: number;
    status: string;
    remarks: string | null;
    verified_at: string | null;
  }[];
}

export interface AvailableDoctor {
  doctor_id: number;
  name: string;
  specialization: string;
  hospital_name: string;
  hospital_city: string | null;
  hospital_state: string | null;
}

export interface StockAlert {
  inventory_id: number;
  medicine_id: number;
  brand_name: string;
  generic_name: string;
  batch_number: string;
  stock_quantity: number;
  reorder_threshold: number;
  expiry_date: string | null;
  alert_type: 'LOW_STOCK' | 'EXPIRING_SOON' | 'CRITICAL_BOTH';
}

export interface InventoryItem {
  inventory_id: number;
  medicine_id: number;
  brand_name: string;
  generic_name: string;
  dosage_form: string;
  strength: string;
  stock_quantity: number;
  reorder_threshold: number;
  batch_number: string;
  unit_price: number;
  expiry_date: string;
}

export interface PharmacyCatalogMedicine {
  medicine_id: number;
  brand_name: string;
  generic_name: string;
  formulation_strength: string | null;
}

export interface InventoryImportMedicineProposal {
  brand_name: string;
  generic_name: string;
  formulation_strength: string | null;
  category: string;
  is_scheduled_drug: boolean;
}

export interface CartItem {
  medicine_id: number;
  brand_name: string;
  generic_name: string;
  dosage_form: string;
  strength: string;
  unit_price: number;
  quantity: number;
  stock_quantity: number;
  pharmacy_id: number;
  pharmacy_name: string;
  pharmacy_address: string;
  is_scheduled_drug: boolean;
  pharmacy_options?: PharmacyOption[];
}

export interface PharmacyOption {
  pharmacy_id: number;
  pharmacy_name: string;
  pharmacy_address: string;
  unit_price: number;
  stock_quantity: number;
  distance_km: number;
}

export interface OrderRecord {
  order_id: number;
  patient_id: number;
  pharmacy_id: number;
  prescription_id: number | null;
  total_amount: number;
  order_status: 'PLACED' | 'READY_FOR_PICKUP' | 'OUT_FOR_DELIVERY' | 'COMPLETED' | 'DELIVERED' | 'CANCELLED';
  fulfillment_type?: 'PICKUP' | 'DELIVERY';
  delivery_recipient_name?: string | null;
  delivery_recipient_phone?: string | null;
  delivery_address?: string | null;
  created_at: string;
  items: {
    medicine_id: number;
    medicine_name: string | null;
    quantity: number;
    price_at_booking: number;
    subtotal: number;
  }[];
}

export interface PatientOrderUpdate {
  fulfillment_type: 'PICKUP' | 'DELIVERY';
  delivery_address: string | null;
  prescription_id: number | null;
  items: { medicine_id: number; quantity: number }[];
}

export interface OrderAvailableMedicine {
  medicine_id: number;
  brand_name: string;
  generic_name: string;
  formulation_strength: string | null;
  is_scheduled_drug: boolean;
  unit_price: number | string;
  stock_quantity: number;
}
