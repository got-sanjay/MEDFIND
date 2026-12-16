import React, { useEffect, useState } from 'react';
import { api } from '../services/api';
import {
  InventoryImportMedicineProposal,
  InventoryItem,
  OrderRecord,
  PharmacyCatalogMedicine,
  StockAlert,
} from '../types';
import {
  AlertTriangle,
  Boxes,
  Check,
  Clock3,
  FileDown,
  PackageCheck,
  Plus,
  RefreshCw,
  TrendingUp,
  Upload,
} from 'lucide-react';

interface PharmacyInventoryDeskProps {
  view: 'INVENTORY' | 'SALES';
}

const formatDate = (value: string | null) => value ? new Date(value).toLocaleDateString() : 'Not set';

const downloadInventoryTemplate = () => {
  const contents = '\uFEFFmedicine_name,strength,batch_number,stock_quantity,unit_price,expiry_date\r\n';
  const url = URL.createObjectURL(new Blob([contents], { type: 'text/csv;charset=utf-8' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = 'pharmacy-inventory-template.csv';
  link.click();
  URL.revokeObjectURL(url);
};

export const PharmacyInventoryDesk: React.FC<PharmacyInventoryDeskProps> = ({ view }) => {
  const [alerts, setAlerts] = useState<StockAlert[]>([]);
  const [inventory, setInventory] = useState<InventoryItem[]>([]);
  const [orders, setOrders] = useState<OrderRecord[]>([]);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [editItem, setEditItem] = useState<InventoryItem | null>(null);
  const [isAddingInventory, setIsAddingInventory] = useState(false);
  const [medicineSearch, setMedicineSearch] = useState('');
  const [catalogMedicines, setCatalogMedicines] = useState<PharmacyCatalogMedicine[]>([]);
  const [selectedMedicine, setSelectedMedicine] = useState<PharmacyCatalogMedicine | null>(null);
  const [pendingImport, setPendingImport] = useState<{
    file: File;
    medicines: InventoryImportMedicineProposal[];
  } | null>(null);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [formStock, setFormStock] = useState(0);
  const [formBatch, setFormBatch] = useState('');
  const [formPrice, setFormPrice] = useState(0);
  const [formExpiry, setFormExpiry] = useState('');
  const [formReorderThreshold, setFormReorderThreshold] = useState(10);

  const loadData = async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      if (view === 'INVENTORY') {
        const [items, stockAlerts, pharmacyOrders] = await Promise.all([
          api.getInventory(),
          api.getInventoryAlerts(),
          api.getPharmacyOrders(),
        ]);
        setInventory(items);
        setAlerts(stockAlerts);
        setOrders(pharmacyOrders);
      } else {
        setOrders(await api.getPharmacyOrders());
      }
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : 'Could not load pharmacy data.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [view]);

  useEffect(() => {
    if (!isAddingInventory) return;
    let active = true;
    const timeoutId = window.setTimeout(() => {
      api.searchPharmacyMedicineCatalog(medicineSearch)
        .then((medicines) => {
          if (active) setCatalogMedicines(medicines);
        })
        .catch((error) => {
          if (active) {
            setErrorMessage(error instanceof Error ? error.message : 'Could not load the medicine catalog.');
          }
        });
    }, 250);
    return () => {
      active = false;
      window.clearTimeout(timeoutId);
    };
  }, [isAddingInventory, medicineSearch]);

  const openEdit = (item: InventoryItem) => {
    setEditItem(item);
    setIsAddingInventory(false);
    setFormStock(item.stock_quantity);
    setFormBatch(item.batch_number);
    setFormPrice(item.unit_price);
    setFormExpiry(item.expiry_date);
    setFormReorderThreshold(item.reorder_threshold);
    setSaveMessage(null);
  };

  const openAdd = () => {
    setEditItem(null);
    setSelectedMedicine(null);
    setMedicineSearch('');
    setFormStock(0);
    setFormBatch('');
    setFormPrice(0);
    setFormExpiry('');
    setFormReorderThreshold(10);
    setSaveMessage(null);
    setErrorMessage(null);
    setIsAddingInventory(true);
  };

  const saveInventory = async (event: React.FormEvent) => {
    event.preventDefault();
    const medicineId = editItem?.medicine_id ?? selectedMedicine?.medicine_id;
    if (medicineId === undefined) return;
    setLoading(true);
    setErrorMessage(null);
    try {
      const updated = await api.updateInventory({
        ...(editItem ? { inventory_id: editItem.inventory_id } : {}),
        medicine_id: medicineId,
        stock_quantity: formStock,
        batch_number: formBatch.trim(),
        unit_price: formPrice,
        expiry_date: formExpiry || null,
        reorder_threshold: formReorderThreshold,
      });
      setInventory((current) => editItem
        ? current.map((item) => item.inventory_id === updated.inventory_id ? updated : item)
        : [...current, updated]);
      setSaveMessage(`${updated.brand_name} was saved to your pharmacy inventory.`);
      setEditItem(null);
      setIsAddingInventory(false);
      setSelectedMedicine(null);
      try {
        setAlerts(await api.getInventoryAlerts());
      } catch (error) {
        setErrorMessage(
          `Inventory saved, but alerts could not be refreshed: ${
            error instanceof Error ? error.message : 'backend request failed'
          }`
        );
      }
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : 'Could not save this inventory item.');
    } finally {
      setLoading(false);
    }
  };

  const submitInventoryImport = async (file: File, confirmNewMedicines: boolean) => {
    setLoading(true);
    setErrorMessage(null);
    setSaveMessage(null);
    try {
      const result = await api.importInventory(file, confirmNewMedicines);
      if (result.requires_confirmation) {
        setPendingImport({ file, medicines: result.new_medicines });
        return;
      }
      setPendingImport(null);
      setSaveMessage(result.message);
      try {
        const [items, stockAlerts] = await Promise.all([
          api.getInventory(),
          api.getInventoryAlerts(),
        ]);
        setInventory(items);
        setAlerts(stockAlerts);
      } catch (error) {
        setErrorMessage(
          `Import completed, but inventory could not be refreshed: ${
            error instanceof Error ? error.message : 'backend request failed'
          }`
        );
      }
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : 'Could not import this inventory file.');
    } finally {
      setLoading(false);
    }
  };

  const importInventoryFile = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const input = event.currentTarget;
    const file = input.files?.[0];
    if (!file) return;
    await submitInventoryImport(file, false);
    input.value = '';
  };

  const confirmPendingImport = () => {
    if (pendingImport) void submitInventoryImport(pendingImport.file, true);
  };

  const declinePendingImport = () => {
    setPendingImport(null);
    setErrorMessage(null);
    setSaveMessage('Import canceled. No catalog or inventory changes were made.');
  };

  const updateOrder = async (
    order: OrderRecord,
    status: 'READY_FOR_PICKUP' | 'OUT_FOR_DELIVERY' | 'COMPLETED' | 'DELIVERED',
  ) => {
    setErrorMessage(null);
    try {
      const updated = await api.updateOrderStatus(order.order_id, status);
      setOrders((current) => current.map((item) => item.order_id === updated.order_id ? updated : item));
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : 'Could not update this order.');
    }
  };

  const days = Array.from({ length: 7 }, (_, index) => {
    const date = new Date();
    date.setDate(date.getDate() - (6 - index));
    date.setHours(0, 0, 0, 0);
    const dayOrders = orders.filter((order) => {
      const orderDate = new Date(order.created_at);
      return ['COMPLETED', 'DELIVERED'].includes(order.order_status) &&
        orderDate.toDateString() === date.toDateString();
    });
    return {
      label: date.toLocaleDateString(undefined, { weekday: 'short' }),
      units: dayOrders.reduce((sum, order) => sum + order.items.reduce((itemSum, item) => itemSum + item.quantity, 0), 0),
      revenue: dayOrders.reduce((sum, order) => sum + Number(order.total_amount), 0),
    };
  });
  const maxUnits = Math.max(1, ...days.map((day) => day.units));
  const completedOrders = orders.filter((order) => ['COMPLETED', 'DELIVERED'].includes(order.order_status));
  const totalRevenue = completedOrders.reduce((sum, order) => sum + Number(order.total_amount), 0);
  const totalUnits = completedOrders.reduce(
    (sum, order) => sum + order.items.reduce((itemSum, item) => itemSum + item.quantity, 0),
    0
  );

  return (
    <div className="space-y-6">
      <section className="flex flex-col gap-4 rounded-2xl border border-slate-200 bg-white p-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <span className="text-xs font-semibold uppercase tracking-[0.18em] text-brand-700">Pharmacy workspace</span>
          <h1 className="mt-2 text-2xl font-semibold text-slate-900">
            {view === 'INVENTORY' ? 'Inventory desk' : 'Sales history'}
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            {view === 'INVENTORY'
              ? 'Manage live stock and review batches that need attention.'
              : 'Completed orders are used to calculate sold units and revenue.'}
          </p>
        </div>
        <button
          type="button"
          onClick={loadData}
          disabled={loading}
          className="inline-flex items-center justify-center gap-2 rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </section>

      {errorMessage && (
        <div role="alert" className="rounded-xl border border-brand-200 bg-brand-50 px-4 py-3 text-sm text-brand-900">
          {errorMessage}
        </div>
      )}
      {saveMessage && (
        <div className="flex items-center gap-2 rounded-xl border border-brand-200 bg-brand-50 px-4 py-3 text-sm text-brand-900">
          <Check className="h-4 w-4" /> {saveMessage}
        </div>
      )}

      {view === 'INVENTORY' ? (
        <>
          <section className="grid gap-3 sm:grid-cols-3">
            <div className="rounded-2xl border border-slate-200 bg-white p-5">
              <Boxes className="h-5 w-5 text-brand-700" />
              <p className="mt-3 text-sm text-slate-600">Stock records</p>
              <p className="mt-1 text-2xl font-semibold text-slate-900">{inventory.length}</p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-5">
              <AlertTriangle className="h-5 w-5 text-brand-700" />
              <p className="mt-3 text-sm text-slate-600">Items to review</p>
              <p className="mt-1 text-2xl font-semibold text-slate-900">{alerts.length}</p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-5">
              <Clock3 className="h-5 w-5 text-brand-700" />
              <p className="mt-3 text-sm text-slate-600">Orders awaiting fulfillment</p>
              <p className="mt-1 text-2xl font-semibold text-slate-900">
                {orders.filter((order) => order.order_status === 'PLACED').length}
              </p>
            </div>
          </section>

          {alerts.length > 0 && (
            <section className="rounded-2xl border border-slate-200 bg-white p-5">
              <h2 className="font-semibold text-slate-900">Stock and expiry alerts</h2>
              <div className="mt-3 divide-y divide-slate-100">
                {alerts.map((alert) => (
                  <div key={alert.inventory_id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
                    <div>
                      <p className="font-medium text-slate-800">{alert.brand_name}</p>
                      <p className="text-xs text-slate-500">{alert.batch_number} · {alert.stock_quantity} units</p>
                    </div>
                    <span className="rounded-full bg-brand-50 px-3 py-1 text-xs font-medium text-brand-800">
                      {alert.alert_type.replace(/_/g, ' ')}
                    </span>
                  </div>
                ))}
              </div>
            </section>
          )}

          <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
            <div className="flex flex-col gap-3 border-b border-slate-100 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h2 className="font-semibold text-slate-900">Current inventory</h2>
                <p className="mt-1 text-sm text-slate-600">
                  Update batches manually or import CSV/XLSX, including the medicine inventory dataset. Blank cells leave existing values unchanged; new catalog medicines require your approval.
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={downloadInventoryTemplate}
                  className="inline-flex items-center justify-center gap-2 rounded-xl border border-slate-200 px-3 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
                >
                  <FileDown className="h-4 w-4" /> Template
                </button>
                <label className={`inline-flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-slate-200 px-3 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50 ${loading ? 'pointer-events-none opacity-60' : ''}`}>
                  <Upload className="h-4 w-4" /> Import file
                  <input
                    type="file"
                    accept=".csv,.xlsx"
                    onChange={importInventoryFile}
                    disabled={loading}
                    className="sr-only"
                  />
                </label>
                <button
                  type="button"
                  onClick={openAdd}
                  className="inline-flex items-center justify-center gap-2 rounded-xl bg-brand-700 px-4 py-2.5 text-sm font-medium text-white hover:bg-brand-800"
                >
                  <Plus className="h-4 w-4" /> Add inventory
                </button>
              </div>
            </div>
            {loading && inventory.length === 0 ? (
              <p className="p-6 text-sm text-slate-500">Loading inventory…</p>
            ) : inventory.length === 0 ? (
              <div className="p-6">
                <p className="text-sm text-slate-500">No inventory records yet. Add the first medicine batch to start listing stock.</p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[720px] text-left text-sm">
                  <thead className="bg-slate-50 text-xs font-medium uppercase tracking-wide text-slate-500">
                    <tr>
                      <th className="px-5 py-3">Medicine</th>
                      <th className="px-4 py-3">Batch</th>
                      <th className="px-4 py-3">Expiry</th>
                      <th className="px-4 py-3">Price</th>
                      <th className="px-4 py-3">Stock</th>
                      <th className="px-5 py-3 text-right"> </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {inventory.map((item) => (
                      <tr key={item.inventory_id}>
                        <td className="px-5 py-4">
                          <p className="font-medium text-slate-900">{item.brand_name}</p>
                          <p className="text-xs text-slate-500">{item.generic_name} · {item.strength}</p>
                        </td>
                        <td className="px-4 py-4 text-slate-700">{item.batch_number}</td>
                        <td className="px-4 py-4 text-slate-700">{formatDate(item.expiry_date)}</td>
                        <td className="px-4 py-4 text-slate-700">₹{item.unit_price.toFixed(2)}</td>
                        <td className="px-4 py-4 text-slate-700">{item.stock_quantity}</td>
                        <td className="px-5 py-4 text-right">
                          <button
                            onClick={() => openEdit(item)}
                            className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                          >
                            Edit stock
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      ) : (
        <>
          <section className="grid gap-3 sm:grid-cols-3">
            <div className="rounded-2xl border border-slate-200 bg-white p-5">
              <TrendingUp className="h-5 w-5 text-brand-700" />
              <p className="mt-3 text-sm text-slate-600">Completed sales</p>
              <p className="mt-1 text-2xl font-semibold text-slate-900">{completedOrders.length}</p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-5">
              <PackageCheck className="h-5 w-5 text-brand-700" />
              <p className="mt-3 text-sm text-slate-600">Units sold</p>
              <p className="mt-1 text-2xl font-semibold text-slate-900">{totalUnits}</p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-5">
              <TrendingUp className="h-5 w-5 text-brand-700" />
              <p className="mt-3 text-sm text-slate-600">Completed revenue</p>
              <p className="mt-1 text-2xl font-semibold text-slate-900">₹{totalRevenue.toFixed(2)}</p>
            </div>
          </section>

          <section className="rounded-2xl border border-slate-200 bg-white p-5">
            <h2 className="font-semibold text-slate-900">Units sold · last 7 days</h2>
            <div className="mt-5 grid h-48 grid-cols-7 items-end gap-3" role="img" aria-label="Completed medicine units sold per day for the last seven days">
              {days.map((day) => (
                <div key={day.label} className="flex h-full flex-col items-center justify-end gap-2">
                  <span className="text-xs text-slate-600">{day.units}</span>
                  <div
                    className="w-full max-w-12 rounded-t-lg bg-brand-600/80"
                    style={{ height: `${Math.max(4, (day.units / maxUnits) * 70)}%` }}
                    title={`${day.units} units · ₹${day.revenue.toFixed(2)}`}
                  />
                  <span className="text-xs text-slate-500">{day.label}</span>
                </div>
              ))}
            </div>
            <p className="mt-3 text-xs text-slate-500">Only orders marked completed are counted as sold.</p>
          </section>

          <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
            <div className="border-b border-slate-100 px-5 py-4">
              <h2 className="font-semibold text-slate-900">Order and sales history</h2>
              <p className="mt-1 text-sm text-slate-600">Update an order as it moves through fulfillment.</p>
            </div>
            {loading && orders.length === 0 ? (
              <p className="p-6 text-sm text-slate-500">Loading order history…</p>
            ) : orders.length === 0 ? (
              <p className="p-6 text-sm text-slate-500">No pharmacy orders were found.</p>
            ) : (
              <div className="divide-y divide-slate-100">
                {orders.map((order) => (
                  <div key={order.order_id} className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
                    <div>
                      <p className="font-medium text-slate-900">Order #{order.order_id} · ₹{Number(order.total_amount).toFixed(2)}</p>
                      <p className="mt-1 text-xs text-slate-500">
                        {order.items.map((item) => `${item.medicine_name || 'Medicine'} × ${item.quantity}`).join(', ')}
                         {' · '}{new Date(order.created_at).toLocaleString()}
                         {' · '}{order.fulfillment_type === 'DELIVERY' ? `Delivery to ${order.delivery_address || 'address not recorded'}` : 'Pickup'}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="rounded-full bg-brand-50 px-3 py-1 text-xs font-medium text-brand-800">
                        {order.order_status.replace(/_/g, ' ')}
                      </span>
                      {order.order_status === 'PLACED' && order.fulfillment_type !== 'DELIVERY' && (
                        <button
                          onClick={() => updateOrder(order, 'READY_FOR_PICKUP')}
                          className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                        >
                          Mark ready for pickup
                        </button>
                      )}
                      {order.order_status === 'PLACED' && order.fulfillment_type === 'DELIVERY' && (
                        <button
                          onClick={() => updateOrder(order, 'OUT_FOR_DELIVERY')}
                          className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                        >
                          Dispatch delivery
                        </button>
                      )}
                      {order.order_status === 'OUT_FOR_DELIVERY' && (
                        <button
                          onClick={() => updateOrder(order, 'DELIVERED')}
                          className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                        >
                          Mark delivered
                        </button>
                      )}
                      {order.order_status === 'READY_FOR_PICKUP' && (
                        <button
                          onClick={() => updateOrder(order, 'COMPLETED')}
                          className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                        >
                          Complete sale
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        </>
      )}

      {(editItem || isAddingInventory) && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/30 p-4">
          <form onSubmit={saveInventory} className="w-full max-w-md add-inventory-modal space-y-4 rounded-2xl bg-white p-6 shadow-xl overflow-y-auto [&::-webkit-scrollbar]:hidden [-ms-overflow-style:none] [scrollbar-width:none]">
            <div>
              <h2 className="text-lg font-semibold text-slate-900">{isAddingInventory ? 'Add inventory' : 'Edit inventory'}</h2>
              <p className="mt-1 text-sm text-slate-600">
                {isAddingInventory
                  ? 'Choose a medicine from the catalog and enter its batch details.'
                  : editItem?.brand_name}
              </p>
            </div>
            {isAddingInventory && (
              <div className="space-y-2">
                <label htmlFor="medicine-search" className="block text-sm text-slate-700">Search medicine catalog</label>
                <input
                  id="medicine-search"
                  type="search"
                  value={medicineSearch}
                  onChange={(event) => setMedicineSearch(event.target.value)}
                  placeholder="Brand or generic name"
                  className="w-full rounded-lg border border-slate-200 px-3 py-2"
                />
                <div className="max-h-40 overflow-y-auto rounded-lg border border-slate-200">
                  {catalogMedicines.length ? catalogMedicines.map((medicine) => (
                    <button
                      type="button"
                      key={medicine.medicine_id}
                      onClick={() => setSelectedMedicine(medicine)}
                      className={`block w-full border-b border-slate-100 px-3 py-2 text-left text-sm last:border-b-0 hover:bg-slate-50 ${
                        selectedMedicine?.medicine_id === medicine.medicine_id ? 'bg-brand-50' : ''
                      }`}
                    >
                      <span className="block font-medium text-slate-900">{medicine.brand_name}</span>
                      <span className="text-xs text-slate-500">
                        {medicine.generic_name}
                        {medicine.formulation_strength ? ` · ${medicine.formulation_strength}` : ''}
                      </span>
                    </button>
                  )) : (
                    <p className="px-3 py-2 text-sm text-slate-500">No matching medicines found.</p>
                  )}
                </div>
                {selectedMedicine && (
                  <p className="text-sm font-medium text-brand-800">
                    Selected: {selectedMedicine.brand_name}
                    {selectedMedicine.formulation_strength ? ` · ${selectedMedicine.formulation_strength}` : ''}
                  </p>
                )}
              </div>
            )}
            <label className="block text-sm text-slate-700">
              Stock quantity
              <input type="number" min="0" required value={formStock} onChange={(event) => setFormStock(Number(event.target.value))} className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2" />
            </label>
            <label className="block text-sm text-slate-700">
              Batch number
              <input type="text" required maxLength={50} value={formBatch} onChange={(event) => setFormBatch(event.target.value)} className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2" />
            </label>
            <div className="grid grid-cols-2 gap-3">
              <label className="block text-sm text-slate-700">
                Unit price
                <input type="number" min="0" step="0.01" required value={formPrice} onChange={(event) => setFormPrice(Number(event.target.value))} className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2" />
              </label>
              <label className="block text-sm text-slate-700">
                Expiry date
                <input type="date" value={formExpiry} onChange={(event) => setFormExpiry(event.target.value)} className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2" />
              </label>
            </div>
            <label className="block text-sm text-slate-700">
              Low-stock alert threshold
              <input
                type="number"
                min="0"
                required
                value={formReorderThreshold}
                onChange={(event) => setFormReorderThreshold(Number(event.target.value))}
                className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2"
              />
            </label>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => { setEditItem(null); setIsAddingInventory(false); }} className="rounded-lg border border-slate-200 px-4 py-2 text-sm text-slate-700">Cancel</button>
              <button type="submit" disabled={loading || (isAddingInventory && !selectedMedicine)} className="rounded-lg bg-brand-700 px-4 py-2 text-sm font-medium text-white disabled:opacity-60">
                {loading ? 'Saving…' : isAddingInventory ? 'Add inventory' : 'Save changes'}
              </button>
            </div>
          </form>
        </div>
      )}

      {pendingImport && (
        <div className="fixed inset-0 z-[60] flex items-center justify-center bg-slate-900/40 p-4">
          <section
            role="alertdialog"
            aria-modal="true"
            aria-labelledby="inventory-import-confirm-title"
            className="w-full max-w-2xl space-y-4 rounded-2xl bg-white p-6 shadow-xl"
          >
            <div>
              <h2 id="inventory-import-confirm-title" className="text-lg font-semibold text-slate-900">
                Review new medicines
              </h2>
              <p className="mt-1 text-sm text-slate-600">
                These {pendingImport.medicines.length} medicines are missing from the shared catalog. Approving adds them to the catalog and imports the file. You can edit their stock, price, batch, and expiry later.
              </p>
            </div>
            {errorMessage && (
              <div role="alert" className="rounded-xl border border-brand-200 bg-brand-50 px-4 py-3 text-sm text-brand-900">
                {errorMessage}
              </div>
            )}
            <div className="max-h-72 overflow-y-auto rounded-xl border border-slate-200">
              {pendingImport.medicines.map((medicine) => (
                <div
                  key={`${medicine.brand_name}-${medicine.generic_name}-${medicine.formulation_strength ?? ''}`}
                  className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-3 last:border-b-0"
                >
                  <div>
                    <p className="font-medium text-slate-900">
                      {medicine.brand_name}
                      {medicine.formulation_strength ? ` · ${medicine.formulation_strength}` : ''}
                    </p>
                    <p className="text-xs text-slate-500">
                      {medicine.generic_name} · {medicine.category}
                    </p>
                  </div>
                  {medicine.is_scheduled_drug && (
                    <span className="rounded-full bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-800">
                      Prescription required
                    </span>
                  )}
                </div>
              ))}
            </div>
            <p className="text-sm text-slate-600">
              Declining cancels the entire import; no existing stock rows will be changed.
            </p>
            <div className="flex flex-col-reverse justify-end gap-2 sm:flex-row">
              <button
                type="button"
                onClick={declinePendingImport}
                disabled={loading}
                className="rounded-lg border border-slate-200 px-4 py-2 text-sm text-slate-700 disabled:opacity-60"
              >
                Decline and cancel
              </button>
              <button
                type="button"
                onClick={confirmPendingImport}
                disabled={loading}
                className="rounded-lg bg-brand-700 px-4 py-2 text-sm font-medium text-white disabled:opacity-60"
              >
                {loading ? 'Importing…' : 'Approve and import'}
              </button>
            </div>
          </section>
        </div>
      )}
    </div>
  );
};
