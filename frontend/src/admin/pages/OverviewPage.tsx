import React from 'react';
import { AlertCircle, ClipboardList, RefreshCw, ShoppingBag, Stethoscope, Store, UserCheck, UserX, Users } from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import type { AdminOverview } from '../../types/admin';
import { ActivityList } from '../components/ActivityList';
import { MonthlyBarChart } from '../components/MonthlyBarChart';
import { PendingVerifications } from '../components/PendingVerifications';
import { StatCard } from '../components/StatCard';
import { sectionHref } from '../navigation';

interface OverviewPageProps {
  data: AdminOverview | null;
  error: string | null;
  loading: boolean;
  reload: () => void;
}

export const OverviewPage: React.FC<OverviewPageProps> = ({ data, error, loading, reload }) => {
  const isGlobalAdmin = data?.admin.is_global_admin !== false;
  const stats = isGlobalAdmin
    ? [
        { label: 'Total users', value: data?.totals.users ?? undefined, icon: Users, href: sectionHref('users') },
        { label: 'Total pharmacies', value: data?.totals.pharmacies, icon: Store, href: sectionHref('pharmacies') },
        { label: 'Total doctors', value: data?.totals.doctors, icon: Stethoscope, href: sectionHref('doctors') },
        { label: 'Total prescriptions', value: data?.totals.prescriptions ?? undefined, icon: ClipboardList, href: sectionHref('prescriptions') },
        { label: 'Total orders', value: data?.totals.orders ?? undefined, icon: ShoppingBag, href: sectionHref('orders') },
        { label: 'Active accounts', value: data?.active_accounts, icon: UserCheck, href: sectionHref('users') },
        { label: 'Inactive accounts', value: data?.inactive_accounts, icon: UserX, href: sectionHref('users') },
      ]
    : [
        { label: 'Pharmacies in region', value: data?.totals.pharmacies, icon: Store, href: sectionHref('pharmacies') },
        { label: 'Doctors in region', value: data?.totals.doctors, icon: Stethoscope, href: sectionHref('doctors') },
      ];
  const firstLoad = loading && !data;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-600">
          {isGlobalAdmin
            ? 'Platform activity across patients, pharmacies and doctors.'
            : `Pharmacy and doctor administration for ${data?.admin.region_city}, ${data?.admin.region_state}.`}
        </p>
        <Button variant="secondary" onClick={reload} disabled={loading}>
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} /> Refresh
        </Button>
      </div>

      {error && (
        <div role="alert" className="flex flex-wrap items-center gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
          <AlertCircle className="h-5 w-5 shrink-0" />
          <span className="min-w-0 flex-1">{error}</span>
          <Button variant="secondary" onClick={reload}>Try again</Button>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {stats.map((stat) => (
          <StatCard key={stat.label} {...stat} loading={firstLoad} />
        ))}
      </div>

      {firstLoad ? (
        <p role="status" className="py-12 text-center text-sm text-slate-500">Loading dashboard…</p>
      ) : (
        <>
          {isGlobalAdmin && <div className="grid gap-5 xl:grid-cols-2">
            <Card title="Registrations" description="New accounts per month">
              <MonthlyBarChart data={data?.registrations_by_month} unit="registrations" />
            </Card>
            <Card title="Pharmacy registrations" description="New pharmacy accounts per month">
              <MonthlyBarChart data={data?.pharmacy_registrations_by_month} unit="pharmacies" />
            </Card>
            <Card title="Doctor registrations" description="New doctor accounts per month">
              <MonthlyBarChart data={data?.doctor_registrations_by_month} unit="doctors" />
            </Card>
            <Card title="Prescription activity" description="Prescriptions uploaded per month">
              <MonthlyBarChart data={data?.prescriptions_by_month} unit="prescriptions" />
            </Card>
            <Card title="Orders" description="Orders placed per month">
              <MonthlyBarChart data={data?.orders_by_month} unit="orders" barClass="bg-navy-800" />
            </Card>
          </div>}
          <div className={`grid items-start gap-5 ${isGlobalAdmin ? 'xl:grid-cols-3' : ''}`}>
            {isGlobalAdmin && (
              <Card title="Recent activity" className="xl:col-span-2">
                <ActivityList items={data?.recent_activity} />
              </Card>
            )}
            <Card title="Pending verifications">
              <PendingVerifications overview={data} isGlobalAdmin={isGlobalAdmin} />
            </Card>
          </div>
        </>
      )}
    </div>
  );
};
