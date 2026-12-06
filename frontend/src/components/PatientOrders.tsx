import React, { useEffect, useState } from 'react';
import { api } from '../services/api';
import { OrderRecord } from '../types';
import { ClipboardList, RefreshCw } from 'lucide-react';

export const PatientOrders: React.FC = () => {
  const [orders, setOrders] = useState<OrderRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadOrders = async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      setOrders(await api.getPatientOrders());
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : 'Could not load your order history.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadOrders();
  }, []);

  return (
    <section className="space-y-5">
      <div className="flex flex-col gap-3 rounded-2xl border border-slate-200 bg-white p-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <span className="text-xs font-semibold uppercase tracking-[0.18em] text-emerald-700">Patient workspace</span>
          <h1 className="mt-2 text-2xl font-semibold text-slate-900">Order status</h1>
          <p className="mt-1 text-sm text-slate-600">View your pharmacy pickup and delivery orders.</p>
        </div>
        <button
          type="button"
          onClick={loadOrders}
          disabled={loading}
          className="inline-flex items-center justify-center gap-2 rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} /> Refresh
        </button>
      </div>

      {errorMessage && (
        <div role="alert" className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
          {errorMessage}
        </div>
      )}

      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
        {loading && orders.length === 0 ? (
          <p className="p-6 text-sm text-slate-500">Loading your orders…</p>
        ) : orders.length === 0 ? (
          <div className="px-6 py-14 text-center">
            <ClipboardList className="mx-auto h-8 w-8 text-emerald-700" />
            <h2 className="mt-3 font-medium text-slate-900">No orders yet</h2>
            <p className="mt-1 text-sm text-slate-600">Orders you place from the medicine locator will appear here.</p>
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {orders.map((order) => (
              <article key={order.order_id} className="flex flex-col gap-3 px-5 py-5 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="font-medium text-slate-900">Order #{order.order_id}</h2>
                    <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-800">
                      {order.order_status.replace(/_/g, ' ')}
                    </span>
                  </div>
                  <p className="mt-1 text-sm text-slate-600">
                    {order.items.map((item) => `${item.medicine_name || 'Medicine'} × ${item.quantity}`).join(', ')}
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    Pharmacy #{order.pharmacy_id} · {new Date(order.created_at).toLocaleString()}
                    {order.prescription_id ? ` · Prescription #${order.prescription_id}` : ''}
                  </p>
                  {order.fulfillment_type === 'DELIVERY' && order.delivery_address && (
                    <p className="mt-1 text-xs text-slate-600">
                      Delivery to {order.delivery_address}
                    </p>
                  )}
                  {order.fulfillment_type !== 'DELIVERY' && (
                    <p className="mt-1 text-xs text-slate-600">Pickup at the selected pharmacy</p>
                  )}
                </div>
                <p className="text-lg font-semibold text-slate-900">₹{Number(order.total_amount).toFixed(2)}</p>
              </article>
            ))}
          </div>
        )}
      </div>
    </section>
  );
};
