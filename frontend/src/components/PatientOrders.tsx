import React, { FormEvent, useEffect, useState } from 'react';
import { api, ApiError } from '../services/api';
import { OrderAvailableMedicine, OrderRecord, PatientOrderUpdate } from '../types';
import { ClipboardList, Pencil, RefreshCw, Save, Trash2, X } from 'lucide-react';

const formatCurrency = (amount: number) => `₹${Number(amount).toFixed(2)}`;
const formatOrderStatus = (status: OrderRecord['order_status']) =>
  status.replace(/_/g, ' ').toLowerCase().replace(/\b\w/g, (letter) => letter.toUpperCase());

export const PatientOrders: React.FC = () => {
  const [orders, setOrders] = useState<OrderRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [editingOrder, setEditingOrder] = useState<OrderRecord | null>(null);
  const [editDraft, setEditDraft] = useState<PatientOrderUpdate | null>(null);
  const [availableMedicines, setAvailableMedicines] = useState<OrderAvailableMedicine[]>([]);
  const [availableLoading, setAvailableLoading] = useState(false);
  const [availableError, setAvailableError] = useState<string | null>(null);
  const [selectedMedicineId, setSelectedMedicineId] = useState('');
  const [confirmCancelOrder, setConfirmCancelOrder] = useState<OrderRecord | null>(null);
  const [cancelAcknowledged, setCancelAcknowledged] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [cancellingOrderId, setCancellingOrderId] = useState<number | null>(null);

  const loadOrders = async (): Promise<OrderRecord[] | null> => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const currentOrders = await api.getPatientOrders();
      setOrders(currentOrders);
      return currentOrders;
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : 'Could not load your order history.');
      return null;
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadOrders();
  }, []);

  const startEditing = (order: OrderRecord) => {
    setActionError(null);
    setAvailableError(null);
    setAvailableMedicines([]);
    setSelectedMedicineId('');
    setEditingOrder(order);
    setEditDraft({
      fulfillment_type: order.fulfillment_type ?? 'PICKUP',
      delivery_address: order.delivery_address ?? null,
      prescription_id: order.prescription_id,
      items: order.items.map(({ medicine_id, quantity }) => ({ medicine_id, quantity })),
    });
    setAvailableLoading(true);
    void api.getOrderAvailableMedicines(order.order_id)
      .then(setAvailableMedicines)
      .catch((error: unknown) => {
        setAvailableError(error instanceof Error ? error.message : 'Could not load additional pharmacy stock.');
      })
      .finally(() => setAvailableLoading(false));
  };

  const saveOrder = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!editingOrder || !editDraft) return;
    if (editDraft.items.some((item) => !Number.isInteger(item.quantity) || item.quantity < 1)) {
      setActionError('Each medicine quantity must be at least one.');
      return;
    }
    if (editDraft.fulfillment_type === 'DELIVERY' && !editDraft.delivery_address?.trim()) {
      setActionError('Enter a delivery address to choose delivery.');
      return;
    }
    const originalMedicineIds = new Set(editingOrder.items.map((item) => item.medicine_id));
    const invalidNewItem = editDraft.items.find((item) => {
      if (originalMedicineIds.has(item.medicine_id)) return false;
      const available = availableMedicines.find((medicine) => medicine.medicine_id === item.medicine_id);
      return !available || item.quantity > available.stock_quantity;
    });
    if (invalidNewItem) {
      setActionError('A newly added medicine quantity exceeds the available stock. Refresh the edit form and try again.');
      return;
    }
    const unprescribedScheduledMedicine = editDraft.items.find((item) => {
      const available = availableMedicines.find((medicine) => medicine.medicine_id === item.medicine_id);
      return !originalMedicineIds.has(item.medicine_id)
        && available?.is_scheduled_drug
        && !editDraft.prescription_id;
    });
    if (unprescribedScheduledMedicine) {
      setActionError('A scheduled medicine requires an approved prescription before it can be added.');
      return;
    }

    setSaving(true);
    setActionError(null);
    try {
      const updated = await api.editPatientOrder(editingOrder.order_id, {
        ...editDraft,
        delivery_address: editDraft.fulfillment_type === 'DELIVERY'
          ? editDraft.delivery_address?.trim() || null
          : null,
      });
      setOrders((current) => current.map((order) => (
        order.order_id === updated.order_id ? updated : order
      )));
      setEditingOrder(null);
      setEditDraft(null);
      setAvailableMedicines([]);
      setNotice(`Order #${updated.order_id} was updated.`);
    } catch (error) {
      setActionError(error instanceof Error ? error.message : 'Could not update this order.');
    } finally {
      setSaving(false);
    }
  };

  const cancelOrder = async () => {
    if (!confirmCancelOrder || !cancelAcknowledged) return;
    setCancellingOrderId(confirmCancelOrder.order_id);
    setActionError(null);
    try {
      const cancelled = await api.cancelPatientOrder(confirmCancelOrder.order_id);
      setOrders((current) => current.map((order) => (
        order.order_id === cancelled.order_id ? cancelled : order
      )));
      setNotice(`Order #${cancelled.order_id} was cancelled. It remains in your order history.`);
      setConfirmCancelOrder(null);
      setCancelAcknowledged(false);
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) {
        const orderId = confirmCancelOrder.order_id;
        const currentOrders = await loadOrders();
        setConfirmCancelOrder(null);
        setCancelAcknowledged(false);
        if (currentOrders) {
          const orderStillListed = currentOrders.some((order) => order.order_id === orderId);
          setNotice(orderStillListed
            ? `The server did not recognize order #${orderId}, although it still appears in your refreshed history. Please sign in again and retry.`
            : `Order #${orderId} is no longer in your active order list. Your order history has been refreshed.`);
        }
        return;
      }
      setActionError(error instanceof Error ? error.message : 'Could not cancel this order.');
    } finally {
      setCancellingOrderId(null);
    }
  };

  const draftTotal = editDraft && editingOrder
    ? editDraft.items.reduce((total, item) => {
      const originalItem = editingOrder.items.find((line) => line.medicine_id === item.medicine_id);
      const availableItem = availableMedicines.find((medicine) => medicine.medicine_id === item.medicine_id);
      return total + Number(originalItem?.price_at_booking ?? availableItem?.unit_price ?? 0) * item.quantity;
    }, 0)
    : 0;
  const selectedMedicine = availableMedicines.find(
    (medicine) => medicine.medicine_id === Number(selectedMedicineId),
  );
  const selectedMedicineAlreadyAdded = editDraft?.items.some(
    (item) => item.medicine_id === selectedMedicine?.medicine_id,
  ) ?? false;
  const selectedMedicineNeedsPrescription = Boolean(
    selectedMedicine?.is_scheduled_drug && !editDraft?.prescription_id,
  );

  return (
    <section className="space-y-5">
      <div className="flex flex-col gap-3 rounded-2xl border border-slate-200 bg-white p-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <span className="text-xs font-semibold uppercase tracking-[0.18em] text-brand-700">Patient workspace</span>
          <h1 className="mt-2 text-2xl font-semibold text-slate-900">Order status</h1>
          <p className="mt-1 text-sm text-slate-600">View and manage your pharmacy pickup and delivery orders.</p>
          <p className="mt-1 text-xs text-slate-500">Orders can be edited or cancelled only while they are still PLACED.</p>
        </div>
        <button
          type="button"
          onClick={() => void loadOrders()}
          disabled={loading}
          className="inline-flex items-center justify-center gap-2 rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} /> Refresh
        </button>
      </div>

      {errorMessage && (
        <div role="alert" className="rounded-xl border border-brand-200 bg-brand-50 px-4 py-3 text-sm text-brand-900">
          {errorMessage}
        </div>
      )}
      {notice && (
        <div role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
          {notice}
        </div>
      )}

      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
        {loading && orders.length === 0 ? (
          <p className="p-6 text-sm text-slate-500">Loading your orders…</p>
        ) : orders.length === 0 ? (
          <div className="px-6 py-14 text-center">
            <ClipboardList className="mx-auto h-8 w-8 text-brand-700" />
            <h2 className="mt-3 font-medium text-slate-900">No orders yet</h2>
            <p className="mt-1 text-sm text-slate-600">Orders you place from the medicine locator will appear here.</p>
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {orders.map((order) => (
              <article key={order.order_id} className="flex flex-col gap-4 px-5 py-5 sm:flex-row sm:items-center sm:justify-between">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="font-medium text-slate-900">Order #{order.order_id}</h2>
                    <span className={`rounded-full px-3 py-1 text-xs font-medium ${
                      order.order_status === 'CANCELLED'
                        ? 'bg-red-50 text-red-800'
                        : 'bg-brand-50 text-brand-800'
                    }`}>
                      {formatOrderStatus(order.order_status)}
                    </span>
                  </div>
                  <p className="mt-1 text-sm text-slate-700">
                    {order.items.map((item) => `${item.medicine_name || 'Medicine'} × ${item.quantity}`).join(', ')}
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    Pharmacy #{order.pharmacy_id} · {new Date(order.created_at).toLocaleString()}
                    {order.prescription_id ? ` · Prescription #${order.prescription_id}` : ''}
                  </p>
                  {order.fulfillment_type === 'DELIVERY' && order.delivery_address && (
                    <p className="mt-1 text-xs text-slate-600">Delivery to {order.delivery_address}</p>
                  )}
                  {order.fulfillment_type !== 'DELIVERY' && (
                    <p className="mt-1 text-xs text-slate-600">Pickup at the selected pharmacy</p>
                  )}
                </div>
                <div className="flex shrink-0 flex-col gap-3 sm:items-end">
                  <p className="text-lg font-semibold text-slate-900">{formatCurrency(Number(order.total_amount))}</p>
                  {order.order_status === 'PLACED' && (
                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        onClick={() => startEditing(order)}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
                      >
                        <Pencil size={14} /> Edit order
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setActionError(null);
                          setCancelAcknowledged(false);
                          setConfirmCancelOrder(order);
                        }}
                        disabled={cancellingOrderId === order.order_id}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-red-200 px-3 py-2 text-sm font-medium text-red-700 hover:bg-red-50 disabled:opacity-60"
                      >
                        <Trash2 size={14} /> Cancel order
                      </button>
                    </div>
                  )}
                </div>
              </article>
            ))}
          </div>
        )}
      </div>

      {editingOrder && editDraft && (
        <div className="fixed inset-0 z-[70] flex items-center justify-center bg-slate-950/50 p-4">
          <form
            role="dialog"
            aria-modal="true"
            aria-labelledby="edit-order-title"
            onSubmit={(event) => void saveOrder(event)}
            className="max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-2xl bg-white p-5 shadow-2xl sm:p-6"
          >
            <div className="flex items-start justify-between gap-4">
              <div>
                <h2 id="edit-order-title" className="text-xl font-semibold text-slate-900">Edit order #{editingOrder.order_id}</h2>
                <p className="mt-1 text-sm text-slate-600">You can change quantities, remove items, and update fulfillment before the pharmacy starts processing.</p>
              </div>
              <button
                type="button"
                aria-label="Close edit order"
                disabled={saving}
                onClick={() => {
                  setEditingOrder(null);
                  setEditDraft(null);
                  setAvailableMedicines([]);
                  setActionError(null);
                }}
                className="rounded-lg p-2 text-slate-500 hover:bg-slate-100"
              >
                <X size={18} />
              </button>
            </div>

            {actionError && (
              <p role="alert" className="mt-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">
                {actionError}
              </p>
            )}

            <div className="mt-5 space-y-3">
              <h3 className="text-sm font-semibold text-slate-800">Medicines</h3>
              {editDraft.items.map((item) => {
                const originalItem = editingOrder.items.find((line) => line.medicine_id === item.medicine_id);
                const availableItem = availableMedicines.find((medicine) => medicine.medicine_id === item.medicine_id);
                return (
                  <div key={item.medicine_id} className="grid gap-3 rounded-xl border border-slate-200 p-3 sm:grid-cols-[1fr_110px_auto] sm:items-center">
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-slate-900">
                        {originalItem?.medicine_name || availableItem?.brand_name || 'Medicine'}
                      </p>
                      <p className="text-xs text-slate-500">
                        {formatCurrency(Number(originalItem?.price_at_booking ?? availableItem?.unit_price ?? 0))} per unit
                        {!originalItem && availableItem ? ` · ${availableItem.stock_quantity} available` : ''}
                      </p>
                    </div>
                    <label className="grid gap-1 text-xs font-medium text-slate-600">
                      Quantity
                      <input
                        type="number"
                        min="1"
                        step="1"
                        max={!originalItem ? availableItem?.stock_quantity : undefined}
                        value={item.quantity}
                        onChange={(event) => {
                          const quantity = Number(event.currentTarget.value);
                          setEditDraft((current) => current ? {
                            ...current,
                            items: current.items.map((line) => (
                              line.medicine_id === item.medicine_id ? { ...line, quantity } : line
                            )),
                          } : current);
                        }}
                        className="w-full rounded-lg border border-slate-300 px-2 py-2 text-sm text-slate-900"
                      />
                    </label>
                    <button
                      type="button"
                      disabled={editDraft.items.length === 1}
                      title={editDraft.items.length === 1 ? 'Cancel the whole order to remove its final medicine' : 'Remove this medicine'}
                      onClick={() => setEditDraft((current) => current ? {
                        ...current,
                        items: current.items.filter((line) => line.medicine_id !== item.medicine_id),
                      } : current)}
                      className="inline-flex items-center justify-center gap-1 rounded-lg px-2 py-2 text-sm text-red-700 hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-40"
                    >
                      <Trash2 size={14} /> Remove
                    </button>
                  </div>
                );
              })}
            </div>

            <section className="mt-5 rounded-xl border border-slate-200 p-3">
              <h3 className="text-sm font-semibold text-slate-800">Add another medicine</h3>
              {availableError && (
                <p role="alert" className="mt-3 text-sm text-red-700">{availableError}</p>
              )}
              {availableLoading ? (
                <p className="mt-3 text-sm text-slate-500">Loading pharmacy stock…</p>
              ) : availableMedicines.length === 0 ? (
                <p className="mt-3 text-sm text-slate-500">
                  No additional medicines are currently in stock at this pharmacy.
                </p>
              ) : (
                <div className="mt-3 flex flex-col gap-2 sm:flex-row">
                  <select
                    aria-label="Select another medicine"
                    value={selectedMedicineId}
                    onChange={(event) => setSelectedMedicineId(event.currentTarget.value)}
                    className="min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
                  >
                    <option value="">Choose a medicine…</option>
                    {availableMedicines.map((medicine) => {
                      const alreadyAdded = editDraft.items.some(
                        (item) => item.medicine_id === medicine.medicine_id,
                      );
                      const needsPrescription = medicine.is_scheduled_drug && !editDraft.prescription_id;
                      const details = [
                        medicine.generic_name,
                        medicine.formulation_strength,
                        `${formatCurrency(Number(medicine.unit_price))} · ${medicine.stock_quantity} available`,
                        needsPrescription ? 'approved prescription required' : '',
                        alreadyAdded ? 'already added' : '',
                      ].filter(Boolean).join(' · ');
                      return (
                        <option
                          key={medicine.medicine_id}
                          value={medicine.medicine_id}
                          disabled={alreadyAdded || needsPrescription}
                        >
                          {medicine.brand_name} — {details}
                        </option>
                      );
                    })}
                  </select>
                  <button
                    type="button"
                    disabled={!selectedMedicine || selectedMedicineAlreadyAdded || selectedMedicineNeedsPrescription}
                    onClick={() => {
                      if (!selectedMedicine) return;
                      setEditDraft((current) => current && !current.items.some(
                        (item) => item.medicine_id === selectedMedicine.medicine_id,
                      ) ? {
                        ...current,
                        items: [...current.items, { medicine_id: selectedMedicine.medicine_id, quantity: 1 }],
                      } : current);
                      setSelectedMedicineId('');
                    }}
                    className="rounded-lg border border-brand-200 px-3 py-2 text-sm font-medium text-brand-800 hover:bg-brand-50 disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    Add medicine
                  </button>
                </div>
              )}
              {selectedMedicineNeedsPrescription && (
                <p className="mt-2 text-xs text-amber-700">
                  An approved prescription is required to add this scheduled medicine.
                </p>
              )}
            </section>

            <div className="mt-5 grid gap-3 sm:grid-cols-2">
              <label className="grid gap-1 text-sm font-medium text-slate-700">
                Fulfillment
                <select
                  value={editDraft.fulfillment_type}
                  onChange={(event) => setEditDraft((current) => current ? {
                    ...current,
                    fulfillment_type: event.currentTarget.value === 'DELIVERY' ? 'DELIVERY' : 'PICKUP',
                  } : current)}
                  className="rounded-lg border border-slate-300 bg-white px-3 py-2"
                >
                  <option value="PICKUP">Pickup</option>
                  <option value="DELIVERY">Delivery</option>
                </select>
              </label>
              <div className="rounded-lg bg-slate-50 px-3 py-2 text-sm">
                <span className="text-slate-600">Updated total</span>
                <strong className="ml-2 text-slate-900">{formatCurrency(draftTotal)}</strong>
              </div>
            </div>

            {editDraft.fulfillment_type === 'DELIVERY' && (
              <label className="mt-4 grid gap-1 text-sm font-medium text-slate-700">
                Delivery address
                <textarea
                  required
                  rows={3}
                  maxLength={1000}
                  value={editDraft.delivery_address ?? ''}
                  onChange={(event) => setEditDraft((current) => current ? {
                    ...current,
                    delivery_address: event.currentTarget.value,
                  } : current)}
                  className="rounded-lg border border-slate-300 px-3 py-2"
                  placeholder="Enter your complete delivery address"
                />
              </label>
            )}

            <div className="mt-6 flex flex-col-reverse justify-end gap-2 sm:flex-row">
              <button
                type="button"
                disabled={saving}
                onClick={() => {
                  setEditingOrder(null);
                  setEditDraft(null);
                  setAvailableMedicines([]);
                  setActionError(null);
                }}
                className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Keep current order
              </button>
              <button
                type="submit"
                disabled={saving || editDraft.items.length === 0 || editDraft.items.some((item) => item.quantity < 1)}
                className="inline-flex items-center justify-center gap-2 rounded-lg bg-brand-700 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-800 disabled:opacity-60"
              >
                <Save size={15} /> {saving ? 'Saving…' : 'Save changes'}
              </button>
            </div>
          </form>
        </div>
      )}

      {confirmCancelOrder && (
        <div className="fixed inset-0 z-[70] flex items-center justify-center bg-slate-950/50 p-4">
          <div role="dialog" aria-modal="true" aria-labelledby="cancel-order-title" className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl">
            <h2 id="cancel-order-title" className="text-lg font-semibold text-slate-900">Cancel order #{confirmCancelOrder.order_id}?</h2>
            <p className="mt-2 text-sm text-slate-600">
              The order will be marked CANCELLED and its reserved stock returned. It will remain in your order history; it will not be permanently erased.
            </p>
            <label className="mt-4 flex items-start gap-2 text-sm text-slate-700">
              <input
                type="checkbox"
                checked={cancelAcknowledged}
                onChange={(event) => setCancelAcknowledged(event.currentTarget.checked)}
                className="mt-0.5 h-4 w-4 rounded border-slate-300 text-red-700 focus:ring-red-600"
              />
              <span>I understand this will cancel the order and return its reserved stock.</span>
            </label>
            {actionError && (
              <p role="alert" className="mt-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">
                {actionError}
              </p>
            )}
            <div className="mt-6 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => {
                  setConfirmCancelOrder(null);
                  setCancelAcknowledged(false);
                  setActionError(null);
                }}
                disabled={cancellingOrderId === confirmCancelOrder.order_id}
                className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Keep order
              </button>
              <button
                type="button"
                onClick={() => void cancelOrder()}
                disabled={!cancelAcknowledged || cancellingOrderId === confirmCancelOrder.order_id}
                className="rounded-lg bg-red-700 px-4 py-2 text-sm font-semibold text-white hover:bg-red-800 disabled:opacity-60"
              >
                {cancellingOrderId === confirmCancelOrder.order_id ? 'Cancelling…' : 'Cancel order'}
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
};
