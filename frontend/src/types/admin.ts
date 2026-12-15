// Mirrors app/schemas/admin_schema.py
export interface MonthlyCount {
  month: string; // "YYYY-MM"
  count: number;
}

export interface ActivityItem {
  id: string;
  type: 'USER_REGISTERED' | 'PRESCRIPTION_UPLOADED' | 'PRESCRIPTION_REVIEWED' | 'ORDER_PLACED';
  title: string;
  detail: string;
  occurred_at: string;
}

export interface AdminOverview {
  admin: {
    name: string;
    email: string;
    is_global_admin: boolean;
    region_city: string | null;
    region_state: string | null;
  };
  totals: {
    users: number | null;
    pharmacies: number;
    doctors: number;
    prescriptions: number | null;
    orders: number | null;
  };
  active_accounts: number;
  inactive_accounts: number;
  registrations_by_month: MonthlyCount[];
  pharmacy_registrations_by_month: MonthlyCount[];
  doctor_registrations_by_month: MonthlyCount[];
  prescriptions_by_month: MonthlyCount[];
  orders_by_month: MonthlyCount[];
  recent_activity: ActivityItem[];
  pending: { doctor_accounts: number; pharmacy_accounts: number; prescriptions: number | null };
  pending_accounts: { user_id: number; name: string; role: string; created_at: string }[];
  pending_prescriptions: { prescription_id: number; uploaded_at: string }[];
}

export interface RegionalAdminAccount {
  user_id: number;
  name: string;
  email: string;
  city: string;
  state: string;
}

export interface PaginatedMeta {
  total: number;
  page: number;
  limit: number;
  pages: number;
}

export interface AdminUser {
  user_id: number;
  name: string;
  email: string;
  phone_number: string;
  role: string;
  is_verified: number;
  is_active: number;
  address_line1?: string | null;
  address_line2?: string | null;
  city?: string | null;
  state?: string | null;
  postal_code?: string | null;
  created_at: string;
}

export interface AdminPharmacy {
  pharmacy_id: number;
  user_id: number;
  pharmacy_name: string;
  owner_name: string;
  email: string;
  phone_number: string;
  address: string;
  city: string | null;
  state: string | null;
  license_number: string;
  latitude: number;
  longitude: number;
  registration_date: string;
  verification_status: 'VERIFIED' | 'PENDING';
  is_active: number;
  inventory_count: number | null;
  order_count: number | null;
}

export interface AdminDoctor {
  doctor_id: number;
  user_id: number;
  name: string;
  email: string;
  phone_number: string;
  specialization: string;
  license_number: string;
  hospital_name: string;
  hospital_address: string;
  hospital_city: string | null;
  hospital_state: string | null;
  registration_date: string;
  verification_status: 'VERIFIED' | 'PENDING';
  is_active: number;
}

export interface AdminPrescription {
  prescription_id: number;
  patient_id: number;
  patient_name: string;
  patient_email: string;
  image_url: string;
  cv_verification_status: string;
  cv_confidence_score?: number | null;
  cv_extracted_text?: string | null;
  uploaded_at: string;
  assigned_doctor?: string | null;
  review_status?: string | null;
  review_remarks?: string | null;
  reviewed_at?: string | null;
}

export interface AdminOrderItem {
  medicine_id: number;
  medicine_name: string;
  quantity: number;
  price_at_booking: number;
}

export interface AdminOrder {
  order_id: number;
  patient_id: number;
  patient_name: string;
  pharmacy_id: number;
  pharmacy_name: string;
  prescription_id?: number | null;
  fulfillment_type: string;
  total_amount: number;
  order_status: string;
  created_at: string;
  items: AdminOrderItem[];
}

export interface AdminInventoryItem {
  inventory_id: number;
  medicine_id: number;
  medicine_name: string;
  batch_number: string;
  stock_quantity: number;
  unit_price: number;
  expiry_date?: string | null;
  reorder_threshold: number;
}

export interface AdminAnalytics {
  total_registrations: number;
  users_by_month: MonthlyCount[];
  pharmacies_by_month: MonthlyCount[];
  doctors_by_month: MonthlyCount[];
  prescriptions_by_status: { status: string; count: number }[];
  orders_by_status: { status: string; count: number }[];
}
