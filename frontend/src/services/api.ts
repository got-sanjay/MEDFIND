import {
  AuthResponse,
  AvailableDoctor,
  DeliveryAddress,
  InventoryItem,
  InventoryImportMedicineProposal,
  MedicineResult,
  MedicineSuggestion,
  OrderRecord,
  OrderAvailableMedicine,
  PharmacyCatalogMedicine,
  PatientAddress,
  PatientProfile,
  PatientOrderUpdate,
  Prescription,
  StockAlert,
  UserRole,
} from '../types';
import type {
  AdminAnalytics,
  AdminDoctor,
  AdminInventoryItem,
  AdminOrder,
  AdminOverview,
  AdminPharmacy,
  AdminPrescription,
  AdminUser,
  PaginatedMeta,
  RegionalAdminAccount,
} from '../types/admin';

const API_BASE = '/api/v1';
export const SESSION_EXPIRED_EVENT = 'medblitz:session-expired';

interface MedicineSearchApiResponse {
  total_matches: number;
  page: number;
  limit: number;
  results: {
    medicine_id: number;
    brand_name: string;
    generic_name: string;
    category: string;
    formulation_strength?: string | null;
    is_scheduled_drug: boolean;
    pharmacy: {
      pharmacy_id: number;
      pharmacy_name: string;
      is_verified?: boolean;
      address: string;
      latitude: number;
      longitude: number;
      distance_km: number;
      stock_quantity: number;
      batch_number: string;
      unit_price: number | string;
    };
  }[];
}

interface InventoryApiItem {
  inventory_id: number;
  medicine_id: number;
  batch_number: string;
  stock_quantity: number;
  unit_price: number | string;
  expiry_date: string | null;
  reorder_threshold: number;
  brand_name: string | null;
  generic_name: string | null;
  formulation_strength: string | null;
}

const getHeaders = (isJson = true): HeadersInit => {
  const headers: Record<string, string> = {};
  const token = getAuthToken();
  if (isJson) headers['Content-Type'] = 'application/json';
  if (token) headers.Authorization = `Bearer ${token}`;
  return headers;
};

/** Error from the API that keeps the HTTP status, so callers can react to 401/403/404. */
export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

const request = async <T>(path: string, init: RequestInit = {}): Promise<T> => {
  const tokenAtRequest = getAuthToken();
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers: { ...getHeaders(!(init.body instanceof FormData)), ...init.headers },
    });
  } catch {
    throw new Error('Cannot reach the MedBlitz backend. Check that the API server is running.');
  }

  if (!response.ok) {
    if (
      response.status === 401 &&
      tokenAtRequest &&
      getAuthToken() === tokenAtRequest &&
      !path.startsWith('/auth/')
    ) {
      clearAuthData();
      window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
      throw new ApiError('Your session expired or is no longer valid. Please sign in again.', 401);
    }

    const body: unknown = await response.json().catch(() => null);
    const detail =
      typeof body === 'object' && body !== null && 'detail' in body
        ? (body as { detail: unknown }).detail
        : null;
    const message =
      typeof detail === 'string'
        ? detail
        : Array.isArray(detail)
          ? detail.map((item) => (typeof item === 'object' && item !== null && 'msg' in item ? item.msg : '')).join(', ')
          : `Backend request failed (${response.status})`;
    throw new ApiError(message, response.status);
  }

  return (await response.json()) as T;
};

export const getAuthToken = (): string | null => localStorage.getItem('medfinder_token');

export const setAuthData = (token: string, role: UserRole, userId: number, name: string, email: string) => {
  localStorage.setItem('medfinder_token', token);
  localStorage.setItem('medfinder_role', role);
  localStorage.setItem('medfinder_user_id', String(userId));
  localStorage.setItem('medfinder_name', name);
  localStorage.setItem('medfinder_email', email);
};

export const clearAuthData = () => {
  localStorage.removeItem('medfinder_token');
  localStorage.removeItem('medfinder_role');
  localStorage.removeItem('medfinder_user_id');
  localStorage.removeItem('medfinder_name');
  localStorage.removeItem('medfinder_email');
};

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null;

const isMedicineSearchResponse = (value: unknown): value is MedicineSearchApiResponse =>
  isRecord(value) &&
  typeof value.total_matches === 'number' &&
  typeof value.page === 'number' &&
  typeof value.limit === 'number' &&
  Array.isArray(value.results) &&
  value.results.every(
    (item) =>
      isRecord(item) &&
      typeof item.medicine_id === 'number' &&
      typeof item.brand_name === 'string' &&
      typeof item.generic_name === 'string' &&
      typeof item.is_scheduled_drug === 'boolean' &&
      isRecord(item.pharmacy) &&
      typeof item.pharmacy.pharmacy_id === 'number' &&
      typeof item.pharmacy.pharmacy_name === 'string' &&
      (typeof item.pharmacy.is_verified === 'boolean' || typeof item.pharmacy.is_verified === 'undefined') &&
      typeof item.pharmacy.address === 'string' &&
      typeof item.pharmacy.latitude === 'number' &&
      typeof item.pharmacy.longitude === 'number' &&
      typeof item.pharmacy.distance_km === 'number' &&
      typeof item.pharmacy.stock_quantity === 'number' &&
      typeof item.pharmacy.batch_number === 'string' &&
      (typeof item.pharmacy.unit_price === 'number' || typeof item.pharmacy.unit_price === 'string')
  );

const toInventoryItem = (item: InventoryApiItem): InventoryItem => ({
  inventory_id: item.inventory_id,
  medicine_id: item.medicine_id,
  brand_name: item.brand_name || 'Medicine',
  generic_name: item.generic_name || '',
  dosage_form: 'Not specified',
  strength: item.formulation_strength || 'Strength not listed',
  stock_quantity: item.stock_quantity,
  reorder_threshold: item.reorder_threshold,
  batch_number: item.batch_number,
  unit_price: Number(item.unit_price),
  expiry_date: item.expiry_date || '',
});

export const api = {
  getAdminOverview(signal?: AbortSignal): Promise<AdminOverview> {
    return request<AdminOverview>('/admin/overview', { signal });
  },
  createRegionalAdmin(data: {
    name: string;
    email: string;
    phone_number: string;
    city: string;
    state: string;
    password: string;
    confirm_password: string;
  }): Promise<RegionalAdminAccount> {
    return request<RegionalAdminAccount>('/admin/regional-admins', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  getAdminUsers(params: { search?: string; role?: string; status?: string; sort?: string; page: number; limit: number }) {
    const query = new URLSearchParams({ page: String(params.page), limit: String(params.limit) });
    if (params.search) query.set('search', params.search);
    if (params.role) query.set('role', params.role);
    if (params.status) query.set('status', params.status);
    if (params.sort) query.set('sort', params.sort);
    return request<{ meta: PaginatedMeta; results: AdminUser[] }>(`/admin/users?${query}`);
  },
  getAdminUser(userId: number) { return request<AdminUser>(`/admin/users/${userId}`); },
  updateAdminUser(userId: number, data: Partial<AdminUser>) {
    return request<AdminUser>(`/admin/users/${userId}`, { method: 'PATCH', body: JSON.stringify(data) });
  },
  setAdminUserStatus(userId: number, is_active: boolean) {
    return request<AdminUser>(`/admin/users/${userId}/status`, { method: 'PATCH', body: JSON.stringify({ is_active }) });
  },
  getAdminUserPrescriptions(userId: number, page = 1, limit = 20) {
    return request<{ meta: PaginatedMeta; results: AdminPrescription[] }>(`/admin/users/${userId}/prescriptions?page=${page}&limit=${limit}`);
  },
  getAdminUserOrders(userId: number, page = 1, limit = 20) {
    return request<{ meta: PaginatedMeta; results: AdminOrder[] }>(`/admin/users/${userId}/orders?page=${page}&limit=${limit}`);
  },

  getAdminPharmacies(params: { search?: string; verification?: string; status?: string; page: number; limit: number }) {
    const query = new URLSearchParams({ page: String(params.page), limit: String(params.limit) });
    if (params.search) query.set('search', params.search);
    if (params.verification) query.set('verification', params.verification);
    if (params.status) query.set('status', params.status);
    return request<{ meta: PaginatedMeta; results: AdminPharmacy[] }>(`/admin/pharmacies?${query}`);
  },
  getAdminPharmacy(id: number) { return request<AdminPharmacy>(`/admin/pharmacies/${id}`); },
  updateAdminPharmacy(id: number, data: Partial<AdminPharmacy>) {
    return request<AdminPharmacy>(`/admin/pharmacies/${id}`, { method: 'PATCH', body: JSON.stringify(data) });
  },
  verifyAdminPharmacy(id: number, approved: boolean, remarks?: string) {
    return request<AdminPharmacy>(`/admin/pharmacies/${id}/verification`, { method: 'PATCH', body: JSON.stringify({ approved, remarks }) });
  },
  setAdminPharmacyStatus(id: number, is_active: boolean) {
    return request<AdminPharmacy>(`/admin/pharmacies/${id}/status`, { method: 'PATCH', body: JSON.stringify({ is_active }) });
  },
  getAdminPharmacyInventory(id: number) { return request<AdminInventoryItem[]>(`/admin/pharmacies/${id}/inventory`); },
  getAdminPharmacyOrders(id: number, page = 1, limit = 20) {
    return request<{ meta: PaginatedMeta; results: AdminOrder[] }>(`/admin/pharmacies/${id}/orders?page=${page}&limit=${limit}`);
  },

  getAdminDoctors(params: { search?: string; verification?: string; status?: string; page: number; limit: number }) {
    const query = new URLSearchParams({ page: String(params.page), limit: String(params.limit) });
    if (params.search) query.set('search', params.search);
    if (params.verification) query.set('verification', params.verification);
    if (params.status) query.set('status', params.status);
    return request<{ meta: PaginatedMeta; results: AdminDoctor[] }>(`/admin/doctors?${query}`);
  },
  getAdminDoctor(id: number) { return request<AdminDoctor>(`/admin/doctors/${id}`); },
  updateAdminDoctor(id: number, data: Partial<AdminDoctor>) {
    return request<AdminDoctor>(`/admin/doctors/${id}`, { method: 'PATCH', body: JSON.stringify(data) });
  },
  verifyAdminDoctor(id: number, approved: boolean, remarks?: string) {
    return request<AdminDoctor>(`/admin/doctors/${id}/verification`, { method: 'PATCH', body: JSON.stringify({ approved, remarks }) });
  },
  setAdminDoctorStatus(id: number, is_active: boolean) {
    return request<AdminDoctor>(`/admin/doctors/${id}/status`, { method: 'PATCH', body: JSON.stringify({ is_active }) });
  },
  getAdminDoctorPrescriptions(id: number, page = 1, limit = 20) {
    return request<{ meta: PaginatedMeta; results: AdminPrescription[] }>(`/admin/doctors/${id}/prescriptions?page=${page}&limit=${limit}`);
  },

  getAdminPrescriptions(params: { search?: string; cv_status?: string; review_status?: string; page: number; limit: number }) {
    const query = new URLSearchParams({ page: String(params.page), limit: String(params.limit) });
    if (params.search) query.set('search', params.search);
    if (params.cv_status) query.set('cv_status', params.cv_status);
    if (params.review_status) query.set('review_status', params.review_status);
    return request<{ meta: PaginatedMeta; results: AdminPrescription[] }>(`/admin/prescriptions?${query}`);
  },
  getAdminPrescription(id: number) { return request<AdminPrescription>(`/admin/prescriptions/${id}`); },
  getAdminOrders(params: { search?: string; status?: string; fulfillment?: string; page: number; limit: number }) {
    const query = new URLSearchParams({ page: String(params.page), limit: String(params.limit) });
    if (params.search) query.set('search', params.search);
    if (params.status) query.set('status', params.status);
    if (params.fulfillment) query.set('fulfillment', params.fulfillment);
    return request<{ meta: PaginatedMeta; results: AdminOrder[] }>(`/admin/orders?${query}`);
  },
  getAdminOrder(id: number) { return request<AdminOrder>(`/admin/orders/${id}`); },
  getAdminAnalytics(months = 12) { return request<AdminAnalytics>(`/admin/analytics?months=${months}`); },

  login(email: string, password: string): Promise<AuthResponse> {
    return request<AuthResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
  },

  requestRegistrationOtp(data: {
    channel: 'email' | 'sms';
    email: string;
    phone_number: string;
  }): Promise<{ challenge_id: string; expires_in_seconds: number; resend_after_seconds: number }> {
    return request<{
      challenge_id: string;
      expires_in_seconds: number;
      resend_after_seconds: number;
    }>('/auth/register/otp', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  register(data: {
    name: string;
    email: string;
    phone_number: string;
    password: string;
    confirm_password: string;
    role: 'PATIENT' | 'DOCTOR' | 'PHARMACY';
    otp_challenge_id: string;
    otp_code: string;
    license_number?: string;
    specialization?: string;
    hospital_name?: string;
    hospital_registration_number?: string;
    hospital_address?: string;
    hospital_city?: string;
    hospital_state?: string;
    hospital_contact_email?: string;
    pharmacy_name?: string;
    pharmacy_address?: string;
    pharmacy_city?: string;
    pharmacy_state?: string;
    latitude?: number;
    longitude?: number;
  }): Promise<AuthResponse> {
    return request<AuthResponse>('/auth/register', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  getPatientProfile(): Promise<PatientProfile> {
    return request<PatientProfile>('/patients/me/profile');
  },

  updatePatientProfile(data: Omit<PatientProfile, 'user_id' | 'email'>): Promise<PatientProfile> {
    return request<PatientProfile>('/patients/me/profile', {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  },

  getPatientAddresses(): Promise<PatientAddress[]> {
    return request<PatientAddress[]>('/patients/me/addresses');
  },

  createPatientAddress(data: Omit<PatientAddress, 'address_id' | 'patient_id'>): Promise<PatientAddress> {
    return request<PatientAddress>('/patients/me/addresses', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  async searchMedicines(params: {
    query?: string;
    latitude: number;
    longitude: number;
    radius_km?: number;
    page?: number;
    limit?: number;
    signal?: AbortSignal;
  }): Promise<{ items: MedicineResult[]; total: number; page: number; total_pages: number }> {
    const query = new URLSearchParams({
      latitude: String(params.latitude),
      longitude: String(params.longitude),
      radius_km: String(params.radius_km || 15),
      page: String(params.page || 1),
      limit: String(params.limit || 20),
    });
    if (params.query?.trim()) query.set('query', params.query.trim());

    const data = await request<unknown>(`/medicines?${query.toString()}`, { signal: params.signal });
    if (!isMedicineSearchResponse(data)) {
      throw new Error('The backend returned an unexpected medicine search response.');
    }

    return {
      items: data.results.map(({ pharmacy, ...medicine }) => ({
        medicine_id: medicine.medicine_id,
        brand_name: medicine.brand_name,
        generic_name: medicine.generic_name,
        dosage_form: 'Not specified',
        strength: medicine.formulation_strength || 'Strength not listed',
        is_scheduled_drug: medicine.is_scheduled_drug,
        unit_price: Number(pharmacy.unit_price),
        stock_quantity: pharmacy.stock_quantity,
        batch_number: pharmacy.batch_number,
        pharmacy_id: pharmacy.pharmacy_id,
        pharmacy_name: pharmacy.pharmacy_name,
        pharmacy_address: pharmacy.address,
        pharmacy_latitude: pharmacy.latitude,
        pharmacy_longitude: pharmacy.longitude,
        haversine_distance_km: pharmacy.distance_km,
        verified_partner: pharmacy.is_verified === true,
      })),
      total: data.total_matches,
      page: data.page,
      total_pages: Math.ceil(data.total_matches / data.limit) || 1,
    };
  },

  searchMedicineSuggestions(query: string, signal?: AbortSignal): Promise<MedicineSuggestion[]> {
    const search = new URLSearchParams({ query: query.trim(), limit: '5' });
    return request<MedicineSuggestion[]>(`/medicines/suggestions?${search.toString()}`, { signal });
  },

  async getPrescriptions(options: { reviewedByMe?: boolean } = {}): Promise<Prescription[]> {
    const query = new URLSearchParams({ page: '1', limit: '100' });
    if (options.reviewedByMe) query.set('reviewed_by_me', 'true');
    const data = await request<{ results: Prescription[] }>(`/prescriptions?${query.toString()}`);
    return data.results;
  },

  getAvailableDoctors(search = '', signal?: AbortSignal): Promise<AvailableDoctor[]> {
    const query = new URLSearchParams({ limit: '100' });
    if (search.trim()) query.set('search', search.trim());
    return request<AvailableDoctor[]>(`/prescriptions/available-doctors?${query.toString()}`, { signal });
  },

  assignPrescriptionDoctor(prescriptionId: number, doctorId: number): Promise<Prescription> {
    return request<Prescription>(`/prescriptions/${prescriptionId}/doctor`, {
      method: 'PATCH',
      body: JSON.stringify({ doctor_id: doctorId }),
    });
  },

  uploadPrescription(file: File): Promise<Prescription> {
    const formData = new FormData();
    formData.append('file', file);
    return request<Prescription>('/prescriptions', { method: 'POST', body: formData });
  },

  verifyPrescription(prescriptionId: number, status: 'APPROVED' | 'REJECTED', remarks: string): Promise<Prescription> {
    return request<Prescription>(`/prescriptions/${prescriptionId}/verifications`, {
      method: 'PATCH',
      body: JSON.stringify({ status, remarks }),
    });
  },

  async getInventory(): Promise<InventoryItem[]> {
    const data = await request<InventoryApiItem[]>('/pharmacies/inventory');
    return data.map(toInventoryItem);
  },

  searchPharmacyMedicineCatalog(query = ''): Promise<PharmacyCatalogMedicine[]> {
    const search = new URLSearchParams({ limit: '50' });
    if (query.trim()) search.set('query', query.trim());
    return request<PharmacyCatalogMedicine[]>(`/pharmacies/inventory/medicines?${search}`);
  },

  importInventory(file: File, confirmNewMedicines = false): Promise<{
    imported_count: number;
    created_count: number;
    updated_count: number;
    requires_confirmation: boolean;
    new_medicines: InventoryImportMedicineProposal[];
    message: string;
  }> {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('confirm_new_medicines', String(confirmNewMedicines));
    return request('/pharmacies/inventory/import', {
      method: 'POST',
      body: formData,
    });
  },

  async getInventoryAlerts(): Promise<StockAlert[]> {
    const data = await request<{ alerts: StockAlert[] }>('/pharmacies/inventory/alerts');
    return data.alerts;
  },

  async updateInventory(item: {
    inventory_id?: number;
    medicine_id: number;
    stock_quantity: number;
    batch_number: string;
    unit_price: number;
    expiry_date: string | null;
    reorder_threshold?: number;
  }): Promise<InventoryItem> {
    const data = await request<{ updated_items: InventoryApiItem[] }>('/pharmacies/inventory', {
      method: 'PUT',
      body: JSON.stringify({ inventory: [item] }),
    });
    const updated = data.updated_items[0];
    if (!updated) throw new Error('The backend did not return the updated inventory item.');
    return toInventoryItem(updated);
  },

  async getPatientOrders(): Promise<OrderRecord[]> {
    const data = await request<{ results: OrderRecord[] }>('/orders?page=1&limit=100');
    return data.results;
  },

  getOrderAvailableMedicines(orderId: number, query = ''): Promise<OrderAvailableMedicine[]> {
    const search = new URLSearchParams();
    if (query.trim()) search.set('query', query.trim());
    const queryString = search.toString();
    return request<OrderAvailableMedicine[]>(
      `/orders/${orderId}/available-medicines${queryString ? `?${queryString}` : ''}`,
    );
  },

  editPatientOrder(orderId: number, data: PatientOrderUpdate): Promise<OrderRecord> {
    return request<OrderRecord>(`/orders/${orderId}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  },

  cancelPatientOrder(orderId: number): Promise<OrderRecord> {
    return request<OrderRecord>(`/orders/${orderId}`, { method: 'DELETE' });
  },

  async getPharmacyOrders(): Promise<OrderRecord[]> {
    const data = await request<{ results: OrderRecord[] }>('/pharmacies/orders?page=1&limit=100');
    return data.results;
  },

  updateOrderStatus(
    orderId: number,
    status: 'READY_FOR_PICKUP' | 'OUT_FOR_DELIVERY' | 'COMPLETED' | 'DELIVERED',
  ): Promise<OrderRecord> {
    return request<OrderRecord>(`/pharmacies/orders/${orderId}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    });
  },

  createOrder(data: {
    pharmacy_id: number;
    fulfillment_type: 'PICKUP' | 'DELIVERY';
    delivery_address?: DeliveryAddress | null;
    prescription_id?: number | null;
    items: { medicine_id: number; quantity: number }[];
  }): Promise<OrderRecord> {
    return request<OrderRecord>('/orders', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },
};
