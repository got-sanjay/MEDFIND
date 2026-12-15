import React, { lazy, Suspense, useEffect, useState } from 'react';
import { AdminRoute } from './admin/AdminRoute';
import { useHash } from './admin/hooks/useHash';
import { ADMIN_HASH_PREFIX } from './admin/navigation';
import { AuthModal } from './components/AuthModal';
import { CartModal } from './components/CartModal';
import { DoctorReviewQueue } from './components/DoctorReviewQueue';
import { HomePage } from './components/HomePage';
import { Logo } from './components/Logo';
import { MedicineDiscovery } from './components/MedicineDiscovery';
import { PatientOrders } from './components/PatientOrders';
import { SESSION_EXPIRED_EVENT } from './services/api';
import { PharmacyInventoryDesk } from './components/PharmacyInventoryDesk';
import { PrescriptionUpload } from './components/PrescriptionUpload';
import { useAuth } from './context/AuthContext';
import { UserRole } from './types';
import { ArrowLeft, Search, ShoppingBag, UserRound } from 'lucide-react';

// Loaded on demand so patients, pharmacies and doctors do not download the admin UI.
const AdminApp = lazy(() => import('./admin/AdminApp').then((module) => ({ default: module.AdminApp })));

type Page = 'LOCATOR' | 'PRESCRIPTIONS' | 'ORDERS' | 'INVENTORY' | 'SALES' | 'VERIFY' | 'HISTORY';

const rolePages: Record<UserRole, { id: Page; label: string }[]> = {
  PATIENT: [
    { id: 'LOCATOR', label: 'Medicine locator' },
    { id: 'PRESCRIPTIONS', label: 'Prescription OCR & status' },
    { id: 'ORDERS', label: 'Order status' },
  ],
  PHARMACY: [
    { id: 'INVENTORY', label: 'Pharmacy desk' },
    { id: 'SALES', label: 'Sales history' },
  ],
  DOCTOR: [
    { id: 'VERIFY', label: 'Prescription verification' },
    { id: 'HISTORY', label: 'Prescription history' },
  ],
  ADMIN: [],
};

const defaultPage: Record<UserRole, Page> = {
  PATIENT: 'LOCATOR',
  PHARMACY: 'INVENTORY',
  DOCTOR: 'VERIFY',
  ADMIN: 'LOCATOR',
};

export const App: React.FC = () => {
  const { role, isAuthenticated, logout, cart } = useAuth();
  const [activePage, setActivePage] = useState<Page>('LOCATOR');
  const [guestPage, setGuestPage] = useState<'HOME' | 'LOCATOR'>('HOME');
  const [guestQuery, setGuestQuery] = useState('');
  const [searchFocusRequest, setSearchFocusRequest] = useState(0);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [sessionExpired, setSessionExpired] = useState(false);
  const [cartModalOpen, setCartModalOpen] = useState(false);
  const hash = useHash();

  useEffect(() => {
    if (role) setActivePage(defaultPage[role]);
  }, [role]);

  useEffect(() => {
    if (role === 'PATIENT' && cart.length > 0) setCartModalOpen(true);
  }, [role, cart.length]);

  useEffect(() => {
    const handleSessionExpired = () => {
      if (window.location.hash.startsWith(ADMIN_HASH_PREFIX)) return;
      setSessionExpired(true);
      setAuthModalOpen(true);
    };
    window.addEventListener(SESSION_EXPIRED_EVENT, handleSessionExpired);
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, handleSessionExpired);
  }, []);

  const pages = role ? rolePages[role] : [];
  const searchAsGuest = (query: string) => {
    setGuestQuery(query);
    setGuestPage('LOCATOR');
  };
  const isGuestLocator = !isAuthenticated && guestPage === 'LOCATOR';
  const isGuestHome = !isAuthenticated && guestPage === 'HOME';

  // Administrators get their own shell. Admin URLs are guarded for everyone else.
  if (role === 'ADMIN' || hash.startsWith(ADMIN_HASH_PREFIX)) {
    return (
      <AdminRoute>
        <Suspense fallback={<p className="p-8 text-center text-sm text-slate-500">Loading admin workspace…</p>}>
          <AdminApp />
        </Suspense>
      </AdminRoute>
    );
  }

  return (
    <div className={`min-h-screen bg-slate-50 text-slate-900${isGuestLocator ? ' medicine-discovery-page' : ''}${isGuestHome ? ' home-landing-shell' : ''}`}>
      <header className={`sticky top-0 z-40 border-b border-slate-200 bg-white/95 backdrop-blur${isGuestLocator ? ' medicine-discovery-header' : ''}${isGuestHome ? ' home-landing-header' : ''}`}>
        <div className="mx-auto flex h-[68px] max-w-7xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
          <a href="/" className="shrink-0" aria-label="MedBlitz home">
            <Logo size="sm" showSubtitle={false} />
          </a>

          {!isAuthenticated && (
            <nav className="hidden items-center gap-7 md:flex" aria-label="Main navigation">
              <a className="home-header-link" href="#services">Services</a>
              <a className="home-header-link" href="#partners">Our partners</a>
              <a className="home-header-link" href="#about">About</a>
            </nav>
          )}

          <div className="flex items-center gap-2">
            {role === 'PATIENT' && (
              <button
                type="button"
                onClick={() => {
                  setActivePage('LOCATOR');
                  setSearchFocusRequest((request) => request + 1);
                }}
                className="inline-flex items-center gap-2 rounded-xl border border-slate-200 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                <Search className="h-4 w-4" />
                <span className="hidden sm:inline">Search</span>
              </button>
            )}
            {isAuthenticated ? (
              <button
                type="button"
                onClick={logout}
                className="inline-flex items-center gap-2 rounded-xl bg-brand-800 px-3.5 py-2 text-sm font-medium text-white hover:bg-brand-900"
              >
                <UserRound className="h-4 w-4" />
                Sign out
              </button>
            ) : (
              <button
                type="button"
                onClick={() => setAuthModalOpen(true)}
                className="inline-flex items-center gap-2 rounded-xl bg-brand-800 px-3.5 py-2 text-sm font-medium text-white hover:bg-brand-900"
              >
                <UserRound className="h-4 w-4" />
                Sign in
              </button>
            )}
          </div>
        </div>
      </header>

      <main className={`mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8${isGuestLocator ? ' medicine-discovery-main' : ''}${isGuestHome ? ' home-landing-main' : ''}`}>
        {!isAuthenticated || !role ? (
          guestPage === 'HOME' ? (
            <HomePage onSearch={searchAsGuest} onSignIn={() => setAuthModalOpen(true)} />
          ) : (
            <section className="guest-locator">
              <button
                type="button"
                onClick={() => setGuestPage('HOME')}
                className="guest-home-button"
              >
                <ArrowLeft size={16} /> Back to home
              </button>
              <MedicineDiscovery
                key={guestQuery}
                initialQuery={guestQuery}
                onRequireAuth={() => setAuthModalOpen(true)}
              />
            </section>
          )
        ) : (
          <>
            <div className="mb-6 flex flex-col gap-3 border-b border-slate-200 sm:flex-row sm:items-center sm:justify-between">
              <nav className="flex gap-5 overflow-x-auto" aria-label={`${role.toLowerCase()} pages`}>
                {pages.map((page) => (
                  <button
                    key={page.id}
                    type="button"
                    onClick={() => setActivePage(page.id)}
                    className={`whitespace-nowrap border-b-2 px-1 pb-3 text-sm font-medium transition-colors ${
                      activePage === page.id
                        ? 'border-brand-700 text-brand-800'
                        : 'border-transparent text-slate-500 hover:text-slate-800'
                    }`}
                  >
                    {page.label}
                  </button>
                ))}
              </nav>
              {role === 'PATIENT' && (
                <button
                  type="button"
                  onClick={() => setCartModalOpen(true)}
                  className="mb-2 inline-flex items-center justify-center gap-2 self-start rounded-xl border border-slate-200 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-white sm:self-auto"
                >
                  <ShoppingBag className="h-4 w-4" />
                  Cart{cart.length ? ` (${cart.length})` : ''}
                </button>
              )}
            </div>

            {activePage === 'LOCATOR' && role === 'PATIENT' && (
              <MedicineDiscovery
                focusSearchRequest={searchFocusRequest}
                onRequireAuth={() => setAuthModalOpen(true)}
                onOpenCart={() => setCartModalOpen(true)}
              />
            )}
            {activePage === 'PRESCRIPTIONS' && role === 'PATIENT' && <PrescriptionUpload />}
            {activePage === 'ORDERS' && role === 'PATIENT' && <PatientOrders />}
            {(activePage === 'INVENTORY' || activePage === 'SALES') && role === 'PHARMACY' && (
              <PharmacyInventoryDesk view={activePage} />
            )}
            {(activePage === 'VERIFY' || activePage === 'HISTORY') && role === 'DOCTOR' && (
              <DoctorReviewQueue view={activePage} />
            )}
          </>
        )}
      </main>

      {(isAuthenticated && role) && (
        <footer className="mx-auto max-w-7xl px-4 pb-6 text-center text-xs text-slate-500 sm:px-6 lg:px-8">
          MedBlitz · A connected workspace for patients, pharmacies and clinicians
        </footer>
      )}

      <AuthModal
        isOpen={authModalOpen}
        notice={sessionExpired ? 'Your session expired or is no longer valid. Please sign in again.' : null}
        onClose={() => {
          setAuthModalOpen(false);
          setSessionExpired(false);
        }}
      />
      {role === 'PATIENT' && <CartModal isOpen={cartModalOpen} onClose={() => setCartModalOpen(false)} />}
    </div>
  );
};

export default App;
