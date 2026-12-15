import React, { useEffect } from 'react';
import { useAuth } from '../context/AuthContext';
import { useAdminOverview } from './hooks/useAdminOverview';
import { useHash } from './hooks/useHash';
import { AdminLayout } from './layout/AdminLayout';
import { ADMIN_SECTIONS, sectionHref } from './navigation';
import { OverviewPage } from './pages/OverviewPage';
import { PlaceholderPage } from './pages/PlaceholderPage';
import {
  AnalyticsPage,
  DoctorsPage,
  OrdersPage,
  PharmaciesPage,
  PrescriptionsPage,
  SettingsPage,
  UsersPage,
} from './pages/ManagementPages';

export const AdminApp: React.FC = () => {
  const { logout, userName, userEmail } = useAuth();
  const hash = useHash();
  const overview = useAdminOverview();
  const isGlobalAdmin = overview.data?.admin.is_global_admin !== false;
  const sections = isGlobalAdmin
    ? ADMIN_SECTIONS
    : ADMIN_SECTIONS.filter((item) => ['overview', 'pharmacies', 'doctors'].includes(item.id));
  const requestedSection = ADMIN_SECTIONS.find((item) => sectionHref(item.id) === hash);
  const section = requestedSection && sections.includes(requestedSection)
    ? requestedSection
    : ADMIN_SECTIONS[0];

  // Normalise "/", "#services" and unknown admin links to a real admin URL.
  useEffect(() => {
    if (hash !== sectionHref(section.id)) window.location.replace(sectionHref(section.id));
  }, [hash, section.id]);

  useEffect(() => {
    document.title = `${section.label} | MedBlitz Admin`;
    window.scrollTo(0, 0);
    return () => {
      document.title = 'MedBlitz | Healthcare management';
    };
  }, [section]);

  const signOut = () => {
    window.history.replaceState(null, '', window.location.pathname);
    logout();
  };

  return (
    <AdminLayout
      section={section}
      sections={sections}
      overview={overview.data}
      admin={{
        name: overview.data?.admin.name ?? userName,
        email: overview.data?.admin.email ?? userEmail,
      }}
      onLogout={signOut}
    >
      {section.id === 'overview' ? (
        <OverviewPage {...overview} />
      ) : section.id === 'users' ? (
        <UsersPage />
      ) : section.id === 'pharmacies' ? (
        <PharmaciesPage isGlobalAdmin={isGlobalAdmin} />
      ) : section.id === 'doctors' ? (
        <DoctorsPage isGlobalAdmin={isGlobalAdmin} />
      ) : section.id === 'prescriptions' ? (
        <PrescriptionsPage />
      ) : section.id === 'orders' ? (
        <OrdersPage />
      ) : section.id === 'analytics' ? (
        <AnalyticsPage />
      ) : section.id === 'settings' ? (
        <SettingsPage />
      ) : (
        <PlaceholderPage section={section} />
      )}
    </AdminLayout>
  );
};
