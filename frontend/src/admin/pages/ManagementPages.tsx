import React, { FormEvent, useEffect, useState } from 'react';
import { CheckCircle2, ChevronDown, ChevronLeft, ChevronRight, Info, KeyRound, MapPin, Pencil, Search, ShieldCheck, UserRound, UserX, XCircle } from 'lucide-react';
import { api } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { PasswordVisibilityToggle } from '../../components/ui/PasswordVisibilityToggle';
import type {
  AdminDoctor,
  AdminOrder,
  AdminPharmacy,
  AdminPrescription,
  AdminUser,
  PaginatedMeta,
  RegionalAdminAccount,
} from '../../types/admin';

const PAGE_SIZE = 20;

const Pager = ({ meta, onPage }: { meta: PaginatedMeta | null; onPage: (page: number) => void }) => (
  meta ? (
    <div className="flex items-center justify-between border-t border-slate-100 px-4 py-3 text-sm text-slate-500">
      <span>{meta.total} records</span>
      <div className="flex items-center gap-2">
        <button className="rounded-lg border p-2 disabled:opacity-40" disabled={meta.page <= 1} onClick={() => onPage(meta.page - 1)} aria-label="Previous page"><ChevronLeft size={16} /></button>
        <span>Page {meta.page} of {meta.pages}</span>
        <button className="rounded-lg border p-2 disabled:opacity-40" disabled={meta.page >= meta.pages} onClick={() => onPage(meta.page + 1)} aria-label="Next page"><ChevronRight size={16} /></button>
      </div>
    </div>
  ) : null
);

const Modal = ({ title, children, onClose }: { title: string; children: React.ReactNode; onClose: () => void }) => (
  <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/40 p-4" role="dialog" aria-modal="true">
    <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white shadow-2xl">
      <div className="flex items-center justify-between border-b px-5 py-4">
        <h2 className="text-lg font-bold text-slate-900">{title}</h2>
        <button onClick={onClose} className="rounded-lg p-2 text-slate-500 hover:bg-slate-100" aria-label="Close"><XCircle size={20} /></button>
      </div>
      <div className="p-5">{children}</div>
    </div>
  </div>
);

const StatusBadge = ({ value }: { value: string | number }) => {
  const text = String(value).replace(/_/g, ' ');
  const active = ['1', 'VERIFIED', 'APPROVED', 'PASSED', 'COMPLETED', 'DELIVERED', 'READY_FOR_PICKUP', 'OUT_FOR_DELIVERY'].includes(text);
  const warning = ['PENDING', 'PLACED'].includes(text);
  return <span className={`rounded-full px-2 py-1 text-xs font-semibold ${active ? 'bg-emerald-50 text-emerald-700' : warning ? 'bg-amber-50 text-amber-700' : 'bg-slate-100 text-slate-600'}`}>{text}</span>;
};

const RegionalAdminField: React.FC<{
  id: string;
  label: string;
  helpText: string;
  children: React.ReactNode;
}> = ({ id, label, helpText, children }) => {
  const [showHelp, setShowHelp] = useState(false);
  const helpId = `${id}-help`;

  return (
    <div className="min-w-0">
      <div className="mb-1.5 flex items-center justify-between gap-2">
        <label htmlFor={id} className="text-sm font-medium text-slate-700">{label}</label>
        <button
          type="button"
          aria-label={`${showHelp ? 'Hide' : 'Show'} details for ${label}`}
          aria-expanded={showHelp}
          aria-controls={helpId}
          onClick={() => setShowHelp((open) => !open)}
          className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-md text-slate-500 transition hover:bg-slate-100 hover:text-slate-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-1"
        >
          <Info size={15} aria-hidden="true" />
        </button>
      </div>
      {children}
      <p id={helpId} hidden={!showHelp} role="note" className="mt-1.5 text-xs leading-5 text-slate-600">
        {helpText}
      </p>
    </div>
  );
};

const REGIONAL_ADMIN_INPUT_CLASS = 'w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-900 transition focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100';
const REGIONAL_ADMIN_PASSWORD_INPUT_CLASS = 'w-full rounded-lg border border-slate-300 bg-white py-2.5 pl-3 pr-11 text-sm text-slate-900 transition focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100';

export const PrescriptionsPage: React.FC = () => {
  const [rows, setRows] = useState<AdminPrescription[]>([]);
  const [meta, setMeta] = useState<PaginatedMeta | null>(null);
  const [search, setSearch] = useState('');
  const [cvStatus, setCvStatus] = useState('');
  const [reviewStatus, setReviewStatus] = useState('');
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<AdminPrescription | null>(null);
  const [error, setError] = useState('');
  const load = async () => {
    try { const data = await api.getAdminPrescriptions({ search, cv_status: cvStatus, review_status: reviewStatus, page, limit: PAGE_SIZE }); setRows(data.results); setMeta(data.meta); setError(''); }
    catch (e) { setError(e instanceof Error ? e.message : 'Unable to load prescriptions'); }
  };
  useEffect(() => { void load(); }, [search, page, cvStatus, reviewStatus]);
  return <div className="space-y-4">
    <div className="flex flex-wrap gap-3 rounded-xl border bg-white p-3">
      <div className="relative min-w-64 flex-1"><Search className="absolute left-3 top-2.5 text-slate-400" size={17}/><input className="w-full rounded-lg border py-2 pl-9 pr-3" value={search} onChange={e => { setSearch(e.target.value); setPage(1); }} placeholder="Search patient or prescription ID"/></div>
      <select className="rounded-lg border px-3" value={cvStatus} onChange={e => { setPage(1); setCvStatus(e.target.value); }}><option value="">All CV status</option><option>PENDING</option><option>PASSED</option><option>FLAGGED_SUSPICIOUS</option><option>UNREADABLE</option></select>
      <select className="rounded-lg border px-3" value={reviewStatus} onChange={e => { setPage(1); setReviewStatus(e.target.value); }}><option value="">All reviews</option><option>APPROVED</option><option>REJECTED</option></select>
    </div>
    {error && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}
    <div className="overflow-x-auto rounded-xl border bg-white"><table className="w-full text-left text-sm"><thead className="bg-slate-50"><tr>{['Prescription','Patient','Uploaded','CV status','Doctor review','Actions'].map(h => <th key={h} className="px-4 py-3">{h}</th>)}</tr></thead><tbody>
      {rows.map(row => <tr key={row.prescription_id} className="border-t"><td className="px-4 py-3 font-semibold">#{row.prescription_id}</td><td className="px-4 py-3">{row.patient_name}<br/><span className="text-slate-500">{row.patient_email}</span></td><td className="px-4 py-3">{new Date(row.uploaded_at).toLocaleDateString()}</td><td className="px-4 py-3"><StatusBadge value={row.cv_verification_status}/></td><td className="px-4 py-3"><StatusBadge value={row.review_status || 'PENDING'}/></td><td className="px-4 py-3"><button onClick={() => setSelected(row)} className="rounded p-2 hover:bg-slate-100" title="View details"><ShieldCheck size={16}/></button></td></tr>)}
      {rows.length === 0 && <tr><td colSpan={6} className="p-8 text-center text-slate-500">No prescriptions found.</td></tr>}
    </tbody></table><Pager meta={meta} onPage={setPage}/></div>
    {selected && <Modal title={`Prescription #${selected.prescription_id}`} onClose={() => setSelected(null)}>
      <div className="grid gap-4 sm:grid-cols-2"><div><p className="text-sm text-slate-500">Patient</p><p className="font-semibold">{selected.patient_name}</p><p className="text-sm">{selected.patient_email}</p></div><div><p className="text-sm text-slate-500">Uploaded</p><p className="font-semibold">{new Date(selected.uploaded_at).toLocaleString()}</p></div><div><p className="text-sm text-slate-500">CV status</p><StatusBadge value={selected.cv_verification_status}/></div><div><p className="text-sm text-slate-500">Assigned doctor</p><p className="font-semibold">{selected.assigned_doctor || 'Not assigned'}</p></div></div>
      <div className="mt-4 rounded-lg bg-slate-50 p-4"><p className="mb-2 font-semibold">OCR text</p><p className="whitespace-pre-wrap text-sm text-slate-700">{selected.cv_extracted_text || 'No readable text was extracted.'}</p></div>
      <div className="mt-4 border-t pt-4"><p className="font-semibold">Doctor review</p><p className="mt-2 text-sm"><StatusBadge value={selected.review_status || 'PENDING'}/></p>{selected.review_remarks && <p className="mt-2 text-sm text-slate-600">{selected.review_remarks}</p>}<p className="mt-3 text-xs text-slate-500">Medical verification can only be changed by an authorized doctor account.</p></div>
    </Modal>}
  </div>;
};

export const OrdersPage: React.FC = () => {
  const [rows, setRows] = useState<AdminOrder[]>([]);
  const [meta, setMeta] = useState<PaginatedMeta | null>(null);
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  const [fulfillment, setFulfillment] = useState('');
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<AdminOrder | null>(null);
  const [error, setError] = useState('');
  const load = async () => {
    try { const data = await api.getAdminOrders({ search, status, fulfillment, page, limit: PAGE_SIZE }); setRows(data.results); setMeta(data.meta); setError(''); }
    catch (e) { setError(e instanceof Error ? e.message : 'Unable to load orders'); }
  };
  useEffect(() => { void load(); }, [search, page, status, fulfillment]);
  return <div className="space-y-4">
    <div className="flex flex-wrap gap-3 rounded-xl border bg-white p-3">
      <div className="relative min-w-64 flex-1"><Search className="absolute left-3 top-2.5 text-slate-400" size={17}/><input className="w-full rounded-lg border py-2 pl-9 pr-3" value={search} onChange={e => { setSearch(e.target.value); setPage(1); }} placeholder="Search order, patient or pharmacy"/></div>
      <select className="rounded-lg border px-3" value={status} onChange={e => { setPage(1); setStatus(e.target.value); }}><option value="">All statuses</option><option>PLACED</option><option>READY_FOR_PICKUP</option><option>OUT_FOR_DELIVERY</option><option>COMPLETED</option><option>DELIVERED</option><option>CANCELLED</option></select>
      <select className="rounded-lg border px-3" value={fulfillment} onChange={e => { setPage(1); setFulfillment(e.target.value); }}><option value="">All fulfillment</option><option>PICKUP</option><option>DELIVERY</option></select>
    </div>
    {error && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}
    <div className="overflow-x-auto rounded-xl border bg-white"><table className="w-full text-left text-sm"><thead className="bg-slate-50"><tr>{['Order','Patient','Pharmacy','Date','Amount','Status','Actions'].map(h => <th key={h} className="px-4 py-3">{h}</th>)}</tr></thead><tbody>
      {rows.map(row => <tr key={row.order_id} className="border-t"><td className="px-4 py-3 font-semibold">#{row.order_id}</td><td className="px-4 py-3">{row.patient_name}</td><td className="px-4 py-3">{row.pharmacy_name}</td><td className="px-4 py-3">{new Date(row.created_at).toLocaleDateString()}</td><td className="px-4 py-3">₹{Number(row.total_amount).toFixed(2)}</td><td className="px-4 py-3"><StatusBadge value={row.order_status}/></td><td className="px-4 py-3"><button onClick={() => setSelected(row)} className="rounded p-2 hover:bg-slate-100" title="View order"><Search size={16}/></button></td></tr>)}
      {rows.length === 0 && <tr><td colSpan={7} className="p-8 text-center text-slate-500">No orders found.</td></tr>}
    </tbody></table><Pager meta={meta} onPage={setPage}/></div>
    {selected && <Modal title={`Order #${selected.order_id}`} onClose={() => setSelected(null)}><div className="grid gap-4 sm:grid-cols-2"><div><p className="text-sm text-slate-500">Patient</p><p className="font-semibold">{selected.patient_name}</p></div><div><p className="text-sm text-slate-500">Pharmacy</p><p className="font-semibold">{selected.pharmacy_name}</p></div><div><p className="text-sm text-slate-500">Fulfillment</p><p className="font-semibold">{selected.fulfillment_type}</p></div><div><p className="text-sm text-slate-500">Status</p><StatusBadge value={selected.order_status}/></div></div><div className="mt-5 rounded-lg border"><div className="border-b bg-slate-50 px-3 py-2 font-semibold">Items</div>{selected.items.map(item => <div key={item.medicine_id} className="flex justify-between border-b px-3 py-2 text-sm"><span>{item.medicine_name} × {item.quantity}</span><span>₹{Number(item.price_at_booking).toFixed(2)}</span></div>)}</div><div className="mt-4 flex justify-end text-lg font-bold">Total ₹{Number(selected.total_amount).toFixed(2)}</div></Modal>}
  </div>;
};

export const AnalyticsPage: React.FC = () => {
  const [data, setData] = useState<import('../../types/admin').AdminAnalytics | null>(null);
  const [months, setMonths] = useState(12);
  const [error, setError] = useState('');
  useEffect(() => { api.getAdminAnalytics(months).then(setData).catch(e => setError(e instanceof Error ? e.message : 'Unable to load analytics')); }, [months]);
  if (error) return <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-red-700">{error}</div>;
  if (!data) return <div className="p-8 text-center text-slate-500">Loading analytics...</div>;
  const series = [
    { label: 'Registrations', values: data.users_by_month },
    { label: 'Pharmacies', values: data.pharmacies_by_month },
    { label: 'Doctors', values: data.doctors_by_month },
  ];
  return <div className="space-y-4">
    <div className="flex items-center justify-between"><p className="text-sm text-slate-500">Total registrations</p><select className="rounded-lg border px-3 py-2" value={months} onChange={e => setMonths(Number(e.target.value))}><option value={6}>Last 6 months</option><option value={12}>Last 12 months</option><option value={24}>Last 24 months</option></select></div>
    <div className="grid gap-4 sm:grid-cols-3">{series.map(item => <div key={item.label} className="rounded-xl border bg-white p-4"><p className="text-sm font-medium text-slate-500">{item.label}</p><p className="mt-1 text-2xl font-bold">{item.values.reduce((sum, point) => sum + point.count, 0)}</p><div className="mt-4 flex h-24 items-end gap-1">{item.values.map(point => { const max = Math.max(...item.values.map(v => v.count), 1); return <div title={`${point.month}: ${point.count}`} key={point.month} className="flex-1 rounded-t bg-blue-500" style={{ height: `${Math.max(4, point.count / max * 100)}%` }} />; })}</div></div>)}</div>
    <div className="grid gap-4 md:grid-cols-2"><div className="rounded-xl border bg-white p-4"><p className="mb-3 font-semibold">Prescription status</p>{data.prescriptions_by_status.map(item => <div key={item.status} className="flex justify-between border-t py-2 text-sm"><span>{item.status}</span><span className="font-semibold">{item.count}</span></div>)}</div><div className="rounded-xl border bg-white p-4"><p className="mb-3 font-semibold">Order status</p>{data.orders_by_status.map(item => <div key={item.status} className="flex justify-between border-t py-2 text-sm"><span>{item.status}</span><span className="font-semibold">{item.count}</span></div>)}</div></div>
  </div>;
};

export const PharmaciesPage: React.FC<{ isGlobalAdmin?: boolean }> = ({ isGlobalAdmin = true }) => {
  const [rows, setRows] = useState<AdminPharmacy[]>([]);
  const [meta, setMeta] = useState<PaginatedMeta | null>(null);
  const [search, setSearch] = useState('');
  const [verification, setVerification] = useState('');
  const [status, setStatus] = useState('');
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<AdminPharmacy | null>(null);
  const [inventory, setInventory] = useState<import('../../types/admin').AdminInventoryItem[]>([]);
  const [error, setError] = useState('');
  const [verifyingPharmacyId, setVerifyingPharmacyId] = useState<number | null>(null);
  const load = async () => {
    try { const data = await api.getAdminPharmacies({ search, verification, status, page, limit: PAGE_SIZE }); setRows(data.results); setMeta(data.meta); setError(''); }
    catch (e) { setError(e instanceof Error ? e.message : 'Unable to load pharmacies'); }
  };
  useEffect(() => { void load(); }, [search, page, verification, status]);
  const reviewPharmacy = async (row: AdminPharmacy, approved: boolean) => {
    const remarks = approved ? undefined : window.prompt('Rejection remarks');
    if (!approved && !remarks?.trim()) return;

    setVerifyingPharmacyId(row.pharmacy_id);
    setError('');
    try {
      const updated = await api.verifyAdminPharmacy(row.pharmacy_id, approved, remarks?.trim());
      setRows(current => current.map(item => item.pharmacy_id === updated.pharmacy_id ? updated : item));
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : `Unable to ${approved ? 'approve' : 'reject'} pharmacy`);
    } finally {
      setVerifyingPharmacyId(null);
    }
  };
  const open = async (row: AdminPharmacy) => {
    setSelected(row);
    setInventory([]);
    if (isGlobalAdmin) {
      try {
        setInventory(await api.getAdminPharmacyInventory(row.pharmacy_id));
      } catch (e) {
        setError(e instanceof Error ? e.message : 'Unable to load pharmacy inventory');
      }
    }
  };
  const save = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); if (!selected) return;
    const form = new FormData(event.currentTarget);
    try {
      await api.updateAdminPharmacy(selected.pharmacy_id, { pharmacy_name: String(form.get('name')), license_number: String(form.get('license')), address: String(form.get('address')), city: String(form.get('city')), state: String(form.get('state')), latitude: Number(form.get('latitude')), longitude: Number(form.get('longitude')) });
      setSelected(null); await load();
    } catch (e) { setError(e instanceof Error ? e.message : 'Unable to update pharmacy'); }
  };
  return <div className="space-y-4">
    <div className="flex flex-wrap gap-3 rounded-xl border bg-white p-3">
      <div className="relative min-w-64 flex-1"><Search className="absolute left-3 top-2.5 text-slate-400" size={17}/><input className="w-full rounded-lg border py-2 pl-9 pr-3" value={search} onChange={e => { setSearch(e.target.value); setPage(1); }} placeholder="Search pharmacy, owner or licence"/></div>
      <select className="rounded-lg border px-3" value={verification} onChange={e => { setPage(1); setVerification(e.target.value); }}><option value="">All verification</option><option value="verified">Verified</option><option value="pending">Pending</option></select>
      <select className="rounded-lg border px-3" value={status} onChange={e => { setPage(1); setStatus(e.target.value); }}><option value="">All accounts</option><option value="active">Active</option><option value="inactive">Inactive</option></select>
    </div>
    {error && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}
    <div className="overflow-x-auto rounded-xl border bg-white"><table className="w-full text-left text-sm"><thead className="bg-slate-50"><tr>{['Pharmacy','Owner','Address','Verification','Status','Actions'].map(h => <th key={h} className="px-4 py-3">{h}</th>)}</tr></thead><tbody>
      {rows.map(row => <tr key={row.pharmacy_id} className="border-t"><td className="px-4 py-3 font-semibold">{row.pharmacy_name}</td><td className="px-4 py-3">{row.owner_name}<br/><span className="text-slate-500">{row.email}</span></td><td className="max-w-xs px-4 py-3">{row.address}<br/><span className="text-slate-500">{[row.city, row.state].filter(Boolean).join(', ') || 'Location unassigned'}</span></td><td className="px-4 py-3"><StatusBadge value={row.verification_status}/></td><td className="px-4 py-3"><StatusBadge value={row.is_active ? 'ACTIVE' : 'INACTIVE'}/></td><td className="px-4 py-3"><div className="flex gap-1"><button title="View and edit" onClick={() => void open(row)} className="rounded p-2 hover:bg-slate-100"><Pencil size={16}/></button>{row.verification_status === 'PENDING' && <><button title="Approve" disabled={verifyingPharmacyId === row.pharmacy_id} onClick={() => void reviewPharmacy(row, true)} className="rounded p-2 text-emerald-700 hover:bg-emerald-50 disabled:opacity-50"><CheckCircle2 size={16}/></button><button title="Reject" disabled={verifyingPharmacyId === row.pharmacy_id} onClick={() => void reviewPharmacy(row, false)} className="rounded p-2 text-red-700 hover:bg-red-50 disabled:opacity-50"><XCircle size={16}/></button></>}</div></td></tr>)}
      {rows.length === 0 && <tr><td colSpan={6} className="p-8 text-center text-slate-500">No pharmacies found.</td></tr>}
    </tbody></table><Pager meta={meta} onPage={setPage}/></div>
    {selected && <Modal title={selected.pharmacy_name} onClose={() => setSelected(null)}><form onSubmit={save} className="grid gap-3 sm:grid-cols-2">
      <label className="text-sm font-medium">Pharmacy name<input name="name" defaultValue={selected.pharmacy_name} className="mt-1 w-full rounded-lg border p-2"/></label>
      <label className="text-sm font-medium">Licence number<input name="license" defaultValue={selected.license_number} className="mt-1 w-full rounded-lg border p-2"/></label>
      <label className="text-sm font-medium sm:col-span-2">Address<input name="address" defaultValue={selected.address} className="mt-1 w-full rounded-lg border p-2"/></label>
      <label className="text-sm font-medium">City<input name="city" required minLength={2} defaultValue={selected.city || ''} readOnly={!isGlobalAdmin} className="mt-1 w-full rounded-lg border p-2 read-only:bg-slate-50"/></label>
      <label className="text-sm font-medium">State<input name="state" required minLength={2} defaultValue={selected.state || ''} readOnly={!isGlobalAdmin} className="mt-1 w-full rounded-lg border p-2 read-only:bg-slate-50"/></label>
      <label className="text-sm font-medium">Latitude<input name="latitude" type="number" step="any" defaultValue={selected.latitude} className="mt-1 w-full rounded-lg border p-2"/></label>
      <label className="text-sm font-medium">Longitude<input name="longitude" type="number" step="any" defaultValue={selected.longitude} className="mt-1 w-full rounded-lg border p-2"/></label>
      {isGlobalAdmin && <div className="sm:col-span-2"><p className="mb-2 font-semibold">Inventory ({inventory.length} lines)</p><div className="max-h-40 overflow-y-auto rounded-lg border">{inventory.map(item => <div key={item.inventory_id} className="flex justify-between border-b px-3 py-2 text-sm"><span>{item.medicine_name} · {item.batch_number}</span><span>{item.stock_quantity} units</span></div>)}</div></div>}
      <div className="sm:col-span-2 flex justify-end gap-2"><button type="button" onClick={async () => { await api.setAdminPharmacyStatus(selected.pharmacy_id, !selected.is_active); setSelected(null); await load(); }} className="rounded-lg border px-4 py-2">{selected.is_active ? 'Deactivate' : 'Activate'}</button><button className="rounded-lg bg-blue-700 px-4 py-2 text-white">Save changes</button></div>
    </form></Modal>}
  </div>;
};

export const SettingsPage: React.FC = () => {
  const { userName, userEmail, logout } = useAuth();
  return <div className="grid gap-4 md:grid-cols-2">
    <div className="rounded-xl border bg-white p-5"><h2 className="text-lg font-bold">Administrator profile</h2><dl className="mt-4 space-y-3 text-sm"><div><dt className="text-slate-500">Name</dt><dd className="font-semibold">{userName}</dd></div><div><dt className="text-slate-500">Email</dt><dd className="font-semibold">{userEmail}</dd></div><div><dt className="text-slate-500">Role</dt><dd className="font-semibold">ADMIN</dd></div></dl></div>
    <div className="rounded-xl border bg-white p-5"><h2 className="text-lg font-bold">Security</h2><p className="mt-2 text-sm text-slate-600">Admin routes are protected by JWT authentication and server-side role validation.</p><button onClick={() => { window.history.replaceState(null, '', window.location.pathname); logout(); }} className="mt-5 rounded-lg border border-red-200 px-4 py-2 text-sm font-semibold text-red-700 hover:bg-red-50">Sign out</button></div>
  </div>;
};

export const UsersPage: React.FC = () => {
  const [rows, setRows] = useState<AdminUser[]>([]);
  const [meta, setMeta] = useState<PaginatedMeta | null>(null);
  const [search, setSearch] = useState('');
  const [role, setRole] = useState('');
  const [status, setStatus] = useState('');
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selected, setSelected] = useState<AdminUser | null>(null);
  const [history, setHistory] = useState<{ prescriptions: AdminPrescription[]; orders: AdminOrder[] } | null>(null);
  const [regionalAdmin, setRegionalAdmin] = useState<RegionalAdminAccount | null>(null);
  const [regionalAdminError, setRegionalAdminError] = useState('');
  const [creatingRegionalAdmin, setCreatingRegionalAdmin] = useState(false);
  const [regionalAdminPassword, setRegionalAdminPassword] = useState('');
  const [regionalAdminPasswordConfirmation, setRegionalAdminPasswordConfirmation] = useState('');
  const [regionalAdminPasswordVisible, setRegionalAdminPasswordVisible] = useState(false);
  const [regionalAdminConfirmationVisible, setRegionalAdminConfirmationVisible] = useState(false);
  const [regionalAdminFormOpen, setRegionalAdminFormOpen] = useState(false);

  const load = async () => {
    setLoading(true); setError('');
    try {
      const data = await api.getAdminUsers({ search, role, status, page, limit: PAGE_SIZE });
      setRows(data.results); setMeta(data.meta);
    } catch (e) { setError(e instanceof Error ? e.message : 'Unable to load users'); }
    finally { setLoading(false); }
  };
  useEffect(() => { void load(); }, [search, page, role, status]);

  const open = async (user: AdminUser) => {
    setSelected(user); setHistory(null);
    const [prescriptions, orders] = await Promise.all([api.getAdminUserPrescriptions(user.user_id, 1, 5), api.getAdminUserOrders(user.user_id, 1, 5)]);
    setHistory({ prescriptions: prescriptions.results, orders: orders.results });
  };
  const save = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selected) return;
    const form = new FormData(event.currentTarget);
    try {
      await api.updateAdminUser(selected.user_id, {
        name: String(form.get('name')), email: String(form.get('email')), phone_number: String(form.get('phone')),
        role: String(form.get('role')) as AdminUser['role'], address_line1: String(form.get('address') || ''),
        city: String(form.get('city') || ''), state: String(form.get('state') || ''), postal_code: String(form.get('postal') || ''),
      });
      setSelected(null); await load();
    } catch (e) { setError(e instanceof Error ? e.message : 'Unable to update user'); }
  };
  const createRegionalAdmin = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    const password = String(form.get('regional-password'));
    const confirmPassword = String(form.get('regional-confirm-password'));
    setRegionalAdmin(null);
    setRegionalAdminError('');
    if (password !== confirmPassword) {
      setRegionalAdminError('Passwords do not match. Re-enter the password confirmation.');
      return;
    }
    setCreatingRegionalAdmin(true);
    try {
      const created = await api.createRegionalAdmin({
        name: String(form.get('regional-name')),
        email: String(form.get('regional-email')),
        phone_number: String(form.get('regional-phone')),
        city: String(form.get('regional-city')),
        state: String(form.get('regional-state')),
        password,
        confirm_password: confirmPassword,
      });
      setRegionalAdmin(created);
      formElement.reset();
      setRegionalAdminPassword('');
      setRegionalAdminPasswordConfirmation('');
      setRegionalAdminPasswordVisible(false);
      setRegionalAdminConfirmationVisible(false);
    } catch (e) {
      setRegionalAdminError(e instanceof Error ? e.message : 'Unable to create regional administrator');
    } finally {
      setCreatingRegionalAdmin(false);
    }
  };

  return (
    <div className="space-y-4">
      <section className="rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
        <div className="mb-5 flex items-start justify-between gap-4 border-b border-slate-100 pb-4">
          <div className="flex min-w-0 items-start gap-3">
            <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-slate-50 text-slate-600">
              <ShieldCheck size={18} aria-hidden="true" />
            </div>
            <div className="min-w-0">
              <h2 className="text-lg font-bold text-slate-900">Create a regional administrator</h2>
              <p className="mt-1 max-w-2xl text-sm leading-5 text-slate-600">Access is limited to pharmacies and doctors in the assigned city and state. Passwords are stored as secure hashes.</p>
            </div>
          </div>
          <button
            type="button"
            aria-label={`${regionalAdminFormOpen ? 'Hide' : 'Show'} regional administrator form`}
            aria-expanded={regionalAdminFormOpen}
            aria-controls="regional-admin-form-panel"
            onClick={() => {
              if (regionalAdminFormOpen) {
                setRegionalAdminPasswordVisible(false);
                setRegionalAdminConfirmationVisible(false);
              }
              setRegionalAdminFormOpen((open) => !open);
            }}
            className="inline-flex min-h-9 shrink-0 items-center gap-1.5 rounded-lg border border-slate-200 px-3 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-1"
          >
            {regionalAdminFormOpen ? 'Hide' : 'Create'}
            <ChevronDown size={16} className={`transition-transform ${regionalAdminFormOpen ? 'rotate-180' : ''}`} aria-hidden="true" />
          </button>
        </div>
        <div id="regional-admin-form-panel" hidden={!regionalAdminFormOpen} className="mt-5">
          {regionalAdminError && <p role="alert" className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{regionalAdminError}</p>}
          <form onSubmit={createRegionalAdmin} className="max-w-5xl space-y-5">
          <fieldset className="grid min-w-0 gap-x-5 gap-y-4 sm:grid-cols-2 xl:grid-cols-3">
            <legend className="mb-3 flex w-full items-center gap-2 border-b border-slate-100 pb-2 text-sm font-semibold text-slate-800 sm:col-span-2 xl:col-span-3">
              <UserRound size={16} className="text-slate-500" aria-hidden="true" />
              Administrator details
            </legend>
            <RegionalAdminField id="regional-name" label="Name" helpText="Enter the name that should appear in the administrator profile.">
              <input id="regional-name" name="regional-name" required minLength={2} maxLength={100} className={REGIONAL_ADMIN_INPUT_CLASS} />
            </RegionalAdminField>
            <RegionalAdminField id="regional-email" label="Email" helpText="Enter the email address associated with this administrator account.">
              <input id="regional-email" name="regional-email" required type="email" className={REGIONAL_ADMIN_INPUT_CLASS} />
            </RegionalAdminField>
            <RegionalAdminField id="regional-phone" label="Phone number" helpText="Enter a contact number for this administrator.">
              <input id="regional-phone" name="regional-phone" required minLength={7} maxLength={20} className={REGIONAL_ADMIN_INPUT_CLASS} />
            </RegionalAdminField>
          </fieldset>
          <fieldset className="grid min-w-0 gap-x-5 gap-y-4 border-t border-slate-100 pt-4 sm:grid-cols-2">
            <legend className="mb-3 flex w-full items-center gap-2 border-b border-slate-100 pb-2 text-sm font-semibold text-slate-800 sm:col-span-2">
              <MapPin size={16} className="text-slate-500" aria-hidden="true" />
              Service area
            </legend>
            <RegionalAdminField id="regional-city" label="City" helpText="Pharmacy and doctor access is limited to records assigned to this city and state.">
              <input id="regional-city" name="regional-city" required minLength={2} maxLength={100} className={REGIONAL_ADMIN_INPUT_CLASS} />
            </RegionalAdminField>
            <RegionalAdminField id="regional-state" label="State" helpText="Together with the city, this defines the administrator's service area.">
              <input id="regional-state" name="regional-state" required minLength={2} maxLength={100} className={REGIONAL_ADMIN_INPUT_CLASS} />
            </RegionalAdminField>
          </fieldset>
          <fieldset className="grid min-w-0 gap-x-5 gap-y-4 border-t border-slate-100 pt-4 sm:grid-cols-2">
            <legend className="mb-3 flex w-full items-center gap-2 border-b border-slate-100 pb-2 text-sm font-semibold text-slate-800 sm:col-span-2">
              <KeyRound size={16} className="text-slate-500" aria-hidden="true" />
              Sign-in credentials
            </legend>
            <RegionalAdminField id="regional-password" label="Password" helpText="Use 8–64 characters. The password is stored as a secure hash.">
              <div className="relative">
                <input id="regional-password" name="regional-password" type={regionalAdminPasswordVisible ? 'text' : 'password'} autoComplete="new-password" required minLength={8} maxLength={64} value={regionalAdminPassword} onChange={(event) => setRegionalAdminPassword(event.target.value)} className={REGIONAL_ADMIN_PASSWORD_INPUT_CLASS} />
                <PasswordVisibilityToggle
                  visible={regionalAdminPasswordVisible}
                  fieldLabel="password"
                  onToggle={() => setRegionalAdminPasswordVisible((visible) => !visible)}
                />
              </div>
            </RegionalAdminField>
            <RegionalAdminField id="regional-confirm-password" label="Confirm password" helpText="Re-enter the same password to confirm it.">
              <div className="relative">
                <input id="regional-confirm-password" name="regional-confirm-password" type={regionalAdminConfirmationVisible ? 'text' : 'password'} autoComplete="new-password" required minLength={8} maxLength={64} value={regionalAdminPasswordConfirmation} onChange={(event) => setRegionalAdminPasswordConfirmation(event.target.value)} className={REGIONAL_ADMIN_PASSWORD_INPUT_CLASS} />
                <PasswordVisibilityToggle
                  visible={regionalAdminConfirmationVisible}
                  fieldLabel="confirm password"
                  onToggle={() => setRegionalAdminConfirmationVisible((visible) => !visible)}
                />
              </div>
              {regionalAdminPasswordConfirmation && (
                <p aria-live="polite" className={`mt-1.5 flex items-center gap-1.5 text-xs font-medium ${regionalAdminPassword === regionalAdminPasswordConfirmation ? 'text-emerald-700' : 'text-red-600'}`}>
                  {regionalAdminPassword === regionalAdminPasswordConfirmation
                    ? <CheckCircle2 size={14} aria-hidden="true" />
                    : <XCircle size={14} aria-hidden="true" />}
                  {regionalAdminPassword === regionalAdminPasswordConfirmation ? 'Passwords match.' : 'Passwords do not match.'}
                </p>
              )}
            </RegionalAdminField>
          </fieldset>
            <div className="flex justify-end border-t border-slate-100 pt-4">
              <button type="submit" disabled={creatingRegionalAdmin || (regionalAdminPasswordConfirmation.length > 0 && regionalAdminPassword !== regionalAdminPasswordConfirmation)} className="w-full rounded-lg bg-blue-700 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-800 disabled:cursor-wait disabled:opacity-60 sm:w-auto sm:min-w-52">
                {creatingRegionalAdmin ? 'Creating…' : 'Create regional admin'}
              </button>
            </div>
          </form>
        </div>
        {regionalAdmin && (
          <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900">
            <p className="font-semibold">{regionalAdmin.name} · {regionalAdmin.city}, {regionalAdmin.state}</p>
            <p>{regionalAdmin.email}</p>
            <p className="mt-1 text-xs">Account created. The password is stored as a secure hash and cannot be retrieved from the database.</p>
          </div>
        )}
      </section>
      <div className="flex flex-wrap gap-3 rounded-xl border bg-white p-3">
        <div className="relative min-w-64 flex-1"><Search className="absolute left-3 top-2.5 text-slate-400" size={17}/><input className="w-full rounded-lg border py-2 pl-9 pr-3" value={search} onChange={e => { setSearch(e.target.value); setPage(1); }} placeholder="Search name, email or ID"/></div>
        <select className="rounded-lg border px-3" value={role} onChange={e => { setPage(1); setRole(e.target.value); }}><option value="">All roles</option><option>PATIENT</option><option>DOCTOR</option><option>PHARMACY</option><option>ADMIN</option></select>
        <select className="rounded-lg border px-3" value={status} onChange={e => { setPage(1); setStatus(e.target.value); }}><option value="">All statuses</option><option value="active">Active</option><option value="inactive">Inactive</option></select>
      </div>
      {error && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}
      <div className="overflow-x-auto rounded-xl border bg-white">
        <table className="w-full text-left text-sm"><thead className="bg-slate-50 text-slate-600"><tr>{['User','Email','Role','Verified','Status','Actions'].map(h => <th key={h} className="px-4 py-3">{h}</th>)}</tr></thead>
          <tbody>{loading ? <tr><td colSpan={6} className="p-8 text-center">Loading users...</td></tr> : rows.map(user => (
            <tr key={user.user_id} className="border-t hover:bg-slate-50"><td className="px-4 py-3 font-semibold">#{user.user_id} {user.name}</td><td className="px-4 py-3">{user.email}</td><td className="px-4 py-3">{user.role}</td><td className="px-4 py-3"><StatusBadge value={user.is_verified ? 'VERIFIED' : 'PENDING'}/></td><td className="px-4 py-3"><StatusBadge value={user.is_active ? 'ACTIVE' : 'INACTIVE'}/></td><td className="px-4 py-3"><div className="flex gap-1"><button title="View and edit" onClick={() => void open(user)} className="rounded p-2 hover:bg-slate-100"><Pencil size={16}/></button><button title={user.is_active ? 'Deactivate' : 'Activate'} onClick={async () => { await api.setAdminUserStatus(user.user_id, !user.is_active); await load(); }} className="rounded p-2 hover:bg-slate-100"><UserX size={16}/></button></div></td></tr>
          ))}{!loading && rows.length === 0 && <tr><td colSpan={6} className="p-8 text-center text-slate-500">No users found.</td></tr>}</tbody></table>
        <Pager meta={meta} onPage={setPage}/>
      </div>
      {selected && <Modal title={`User #${selected.user_id}`} onClose={() => setSelected(null)}>
        <form onSubmit={save} className="grid gap-3 sm:grid-cols-2">
          <label className="text-sm font-medium">Name<input name="name" defaultValue={selected.name} className="mt-1 w-full rounded-lg border p-2"/></label>
          <label className="text-sm font-medium">Email<input name="email" type="email" defaultValue={selected.email} className="mt-1 w-full rounded-lg border p-2"/></label>
          <label className="text-sm font-medium">Phone<input name="phone" defaultValue={selected.phone_number} className="mt-1 w-full rounded-lg border p-2"/></label>
          <label className="text-sm font-medium">Role<select name="role" defaultValue={selected.role} className="mt-1 w-full rounded-lg border p-2"><option>PATIENT</option><option>DOCTOR</option><option>PHARMACY</option><option>ADMIN</option></select></label>
          <label className="text-sm font-medium sm:col-span-2">Address<input name="address" defaultValue={selected.address_line1 || ''} className="mt-1 w-full rounded-lg border p-2"/></label>
          <label className="text-sm font-medium">City<input name="city" defaultValue={selected.city || ''} className="mt-1 w-full rounded-lg border p-2"/></label>
          <label className="text-sm font-medium">State<input name="state" defaultValue={selected.state || ''} className="mt-1 w-full rounded-lg border p-2"/></label>
          <label className="text-sm font-medium">Postal code<input name="postal" defaultValue={selected.postal_code || ''} className="mt-1 w-full rounded-lg border p-2"/></label>
          {history && <div className="sm:col-span-2 rounded-lg bg-slate-50 p-3"><p className="font-semibold">Recent activity</p><p className="text-sm text-slate-600">{history.prescriptions.length} recent prescriptions · {history.orders.length} recent orders</p></div>}
          <div className="sm:col-span-2 flex justify-end gap-2"><button type="button" onClick={async () => { await api.setAdminUserStatus(selected.user_id, !selected.is_active); setSelected(null); await load(); }} className="rounded-lg border px-4 py-2">{selected.is_active ? 'Deactivate' : 'Activate'}</button><button className="rounded-lg bg-blue-700 px-4 py-2 text-white">Save changes</button></div>
        </form>
      </Modal>}
    </div>
  );
};

export const DoctorsPage: React.FC<{ isGlobalAdmin?: boolean }> = ({ isGlobalAdmin = true }) => {
  const [rows, setRows] = useState<AdminDoctor[]>([]);
  const [meta, setMeta] = useState<PaginatedMeta | null>(null);
  const [search, setSearch] = useState('');
  const [verification, setVerification] = useState('');
  const [status, setStatus] = useState('');
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<AdminDoctor | null>(null);
  const [history, setHistory] = useState<AdminPrescription[]>([]);
  const [error, setError] = useState('');
  const load = async () => {
    try { const data = await api.getAdminDoctors({ search, verification, status, page, limit: PAGE_SIZE }); setRows(data.results); setMeta(data.meta); setError(''); }
    catch (e) { setError(e instanceof Error ? e.message : 'Unable to load doctors'); }
  };
  useEffect(() => { void load(); }, [search, page, verification, status]);
  const open = async (row: AdminDoctor) => {
    setSelected(row);
    setHistory([]);
    if (isGlobalAdmin) {
      try {
        setHistory((await api.getAdminDoctorPrescriptions(row.doctor_id, 1, 5)).results);
      } catch (e) {
        setError(e instanceof Error ? e.message : 'Unable to load doctor history');
      }
    }
  };
  const save = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); if (!selected) return;
    const form = new FormData(event.currentTarget);
    try {
      await api.updateAdminDoctor(selected.doctor_id, { name: String(form.get('name')), specialization: String(form.get('specialization')), license_number: String(form.get('license')), hospital_name: String(form.get('hospital')), hospital_address: String(form.get('hospital_address')), hospital_city: String(form.get('hospital_city')), hospital_state: String(form.get('hospital_state')) });
      setSelected(null); await load();
    } catch (e) { setError(e instanceof Error ? e.message : 'Unable to update doctor'); }
  };
  return <div className="space-y-4">
    <div className="flex flex-wrap gap-3 rounded-xl border bg-white p-3">
      <div className="relative min-w-64 flex-1"><Search className="absolute left-3 top-2.5 text-slate-400" size={17}/><input className="w-full rounded-lg border py-2 pl-9 pr-3" value={search} onChange={e => { setSearch(e.target.value); setPage(1); }} placeholder="Search doctor, licence or hospital"/></div>
      <select className="rounded-lg border px-3" value={verification} onChange={e => { setPage(1); setVerification(e.target.value); }}><option value="">All verification</option><option value="verified">Verified</option><option value="pending">Pending</option></select>
      <select className="rounded-lg border px-3" value={status} onChange={e => { setPage(1); setStatus(e.target.value); }}><option value="">All accounts</option><option value="active">Active</option><option value="inactive">Inactive</option></select>
    </div>
    {error && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}
    <div className="overflow-x-auto rounded-xl border bg-white"><table className="w-full text-left text-sm"><thead className="bg-slate-50"><tr>{['Doctor','Specialization','Hospital','Licence','Verification','Status','Actions'].map(h => <th key={h} className="px-4 py-3">{h}</th>)}</tr></thead><tbody>
      {rows.map(row => <tr key={row.doctor_id} className="border-t"><td className="px-4 py-3 font-semibold">{row.name}<br/><span className="text-slate-500">{row.email}</span></td><td className="px-4 py-3">{row.specialization}</td><td className="px-4 py-3">{row.hospital_name}<br/><span className="text-slate-500">{[row.hospital_city, row.hospital_state].filter(Boolean).join(', ') || 'Location unassigned'}</span></td><td className="px-4 py-3">{row.license_number}</td><td className="px-4 py-3"><StatusBadge value={row.verification_status}/></td><td className="px-4 py-3"><StatusBadge value={row.is_active ? 'ACTIVE' : 'INACTIVE'}/></td><td className="px-4 py-3"><div className="flex gap-1"><button title="View and edit" onClick={() => void open(row)} className="rounded p-2 hover:bg-slate-100"><Pencil size={16}/></button>{row.verification_status === 'PENDING' && <><button title="Approve" onClick={async () => { await api.verifyAdminDoctor(row.doctor_id, true); await load(); }} className="rounded p-2 text-emerald-700 hover:bg-emerald-50"><CheckCircle2 size={16}/></button><button title="Reject" onClick={async () => { const remarks = window.prompt('Rejection remarks'); if (remarks?.trim()) { await api.verifyAdminDoctor(row.doctor_id, false, remarks); await load(); } }} className="rounded p-2 text-red-700 hover:bg-red-50"><XCircle size={16}/></button></>}</div></td></tr>)}
      {rows.length === 0 && <tr><td colSpan={7} className="p-8 text-center text-slate-500">No doctors found.</td></tr>}
    </tbody></table><Pager meta={meta} onPage={setPage}/></div>
    {selected && <Modal title={`Dr. ${selected.name}`} onClose={() => setSelected(null)}><form onSubmit={save} className="grid gap-3 sm:grid-cols-2">
      <label className="text-sm font-medium">Name<input name="name" defaultValue={selected.name} className="mt-1 w-full rounded-lg border p-2"/></label>
      <label className="text-sm font-medium">Specialization<input name="specialization" defaultValue={selected.specialization} className="mt-1 w-full rounded-lg border p-2"/></label>
      <label className="text-sm font-medium">Licence number<input name="license" defaultValue={selected.license_number} className="mt-1 w-full rounded-lg border p-2"/></label>
      <label className="text-sm font-medium">Hospital<input name="hospital" defaultValue={selected.hospital_name} className="mt-1 w-full rounded-lg border p-2"/></label>
      <label className="text-sm font-medium sm:col-span-2">Hospital address<input name="hospital_address" defaultValue={selected.hospital_address} className="mt-1 w-full rounded-lg border p-2"/></label>
      <label className="text-sm font-medium">Hospital city<input name="hospital_city" required minLength={2} defaultValue={selected.hospital_city || ''} readOnly={!isGlobalAdmin} className="mt-1 w-full rounded-lg border p-2 read-only:bg-slate-50"/></label>
      <label className="text-sm font-medium">Hospital state<input name="hospital_state" required minLength={2} defaultValue={selected.hospital_state || ''} readOnly={!isGlobalAdmin} className="mt-1 w-full rounded-lg border p-2 read-only:bg-slate-50"/></label>
      {isGlobalAdmin && <div className="sm:col-span-2 rounded-lg bg-slate-50 p-3"><p className="font-semibold">Prescription review history</p><p className="text-sm text-slate-600">{history.length} recent reviewed prescriptions</p></div>}
      <div className="sm:col-span-2 flex justify-end gap-2"><button type="button" onClick={async () => { await api.setAdminDoctorStatus(selected.doctor_id, !selected.is_active); setSelected(null); await load(); }} className="rounded-lg border px-4 py-2">{selected.is_active ? 'Deactivate' : 'Activate'}</button><button className="rounded-lg bg-blue-700 px-4 py-2 text-white">Save changes</button></div>
    </form></Modal>}
  </div>;
};
