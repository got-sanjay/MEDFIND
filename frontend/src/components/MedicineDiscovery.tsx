import React, { useState, useEffect, useRef } from 'react';
import { api } from '../services/api';
import { MedicineResult } from '../types';
import { useAuth } from '../context/AuthContext';
import { COIMBATORE_COORDINATES } from '../services/mockData';
import { insecureGeolocationMessage } from '../services/geolocation';
import { PharmacyMap } from './PharmacyMap';
import {
  ArrowLeft,
  Crosshair,
  Search,
  MapPin,
  Navigation,
  SlidersHorizontal,
  ShieldCheck,
  ShoppingBag,
  Check,
  ChevronLeft,
  ChevronRight,
  Info,
} from 'lucide-react';
import { Logo } from './Logo';

const DISCOVERY_PAGE_SIZE = 8;

interface MedicineDiscoveryProps {
  initialQuery?: string;
  focusSearchRequest?: number;
  onRequireAuth?: () => void;
  onOpenCart?: () => void;
}

export const MedicineDiscovery: React.FC<MedicineDiscoveryProps> = ({
  initialQuery = '',
  focusSearchRequest = 0,
  onRequireAuth,
  onOpenCart,
}) => {
  const { addToCart, isAuthenticated } = useAuth();
  const [query, setQuery] = useState(initialQuery);
  const [searchRevision, setSearchRevision] = useState(0);
  const [latitude, setLatitude] = useState(COIMBATORE_COORDINATES.latitude);
  const [longitude, setLongitude] = useState(COIMBATORE_COORDINATES.longitude);
  const [locationName, setLocationName] = useState(COIMBATORE_COORDINATES.locationName);
  const [radiusKm, setRadiusKm] = useState(15);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [detectingGps, setDetectingGps] = useState(false);
  const [locationMessage, setLocationMessage] = useState<string | null>(null);
  const [medicines, setMedicines] = useState<MedicineResult[]>([]);
  const [selectedPharmacyId, setSelectedPharmacyId] = useState<number | null>(null);
  const searchController = useRef<AbortController | null>(null);
  const searchInput = useRef<HTMLInputElement>(null);

  const fetchMedicines = async () => {
    searchController.current?.abort();
    const controller = new AbortController();
    searchController.current = controller;
    setLoading(true);
    setLoadError(null);
    try {
      const res = await api.searchMedicines({
        query,
        latitude,
        longitude,
        radius_km: radiusKm,
        page: 1,
        limit: 100,
        signal: controller.signal,
      });
      if (controller.signal.aborted) return;
      setMedicines(res.items);
    } catch (e) {
      if (controller.signal.aborted) return;
      setLoadError(e instanceof Error ? e.message : 'Could not load medicines.');
      setMedicines([]);
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  };

  useEffect(() => {
    const timer = setTimeout(() => {
      void fetchMedicines();
    }, 250);
    return () => {
      clearTimeout(timer);
      searchController.current?.abort();
    };
  }, [query, latitude, longitude, radiusKm, searchRevision]);

  useEffect(() => {
    if (focusSearchRequest === 0) return;
    searchInput.current?.focus();
    searchInput.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    void fetchMedicines();
  }, [focusSearchRequest]);

  const detectLocation = (automatic = false) => {
    if (!window.isSecureContext) {
      setLocationMessage(insecureGeolocationMessage);
      setLocationName('Coimbatore default (location unavailable)');
      return;
    }

    if (!navigator.geolocation) {
      setLocationName('Coimbatore default (location unavailable)');
      setLocationMessage('Geolocation is not supported by this browser.');
      if (!automatic) alert('Geolocation is not supported by your browser. Using Coimbatore defaults.');
      return;
    }
    setDetectingGps(true);
    setLocationMessage(null);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLatitude(pos.coords.latitude);
        setLongitude(pos.coords.longitude);
        setLocationName(`Current GPS Fix (${pos.coords.latitude.toFixed(4)}, ${pos.coords.longitude.toFixed(4)})`);
        setLocationMessage(null);
        setPage(1);
        setDetectingGps(false);
      },
      (error) => {
        setLatitude(COIMBATORE_COORDINATES.latitude);
        setLongitude(COIMBATORE_COORDINATES.longitude);
        setLocationMessage(!window.isSecureContext
          ? insecureGeolocationMessage
          : error.code === error.PERMISSION_DENIED
            ? 'Location permission was denied. Allow access in your browser settings.'
            : 'Could not get your location. Please try again.');
        setLocationName(error.code === error.PERMISSION_DENIED
          ? 'Coimbatore default (location permission denied)'
          : 'Coimbatore default (location unavailable)');
        setDetectingGps(false);
      },
      { enableHighAccuracy: false, maximumAge: 60_000, timeout: 10_000 }
    );
  };

  useEffect(() => {
    detectLocation(true);
    return () => searchController.current?.abort();
  }, []);

  const handleAddToCart = (item: MedicineResult) => {
    const pharmacyOptions = Array.from(
      new Map(
        medicines
          .filter((medicine) => medicine.medicine_id === item.medicine_id)
          .map((medicine) => [
            medicine.pharmacy_id,
            {
              pharmacy_id: medicine.pharmacy_id,
              pharmacy_name: medicine.pharmacy_name,
              pharmacy_address: medicine.pharmacy_address,
              unit_price: medicine.unit_price,
              stock_quantity: medicine.stock_quantity,
              distance_km: medicine.haversine_distance_km,
            },
          ]),
      ).values(),
    );

    addToCart({
      medicine_id: item.medicine_id,
      brand_name: item.brand_name,
      generic_name: item.generic_name,
      dosage_form: item.dosage_form,
      strength: item.strength,
      unit_price: item.unit_price,
      stock_quantity: item.stock_quantity,
      pharmacy_id: item.pharmacy_id,
      pharmacy_name: item.pharmacy_name,
      pharmacy_address: item.pharmacy_address,
      is_scheduled_drug: item.is_scheduled_drug,
      pharmacy_options: pharmacyOptions,
    });
    if (isAuthenticated) onOpenCart?.();
    else onRequireAuth?.();
  };

  const pharmacyInventory = medicines.reduce((inventory, medicine) => {
    const stock = inventory.get(medicine.pharmacy_id) ?? [];
    stock.push(medicine);
    inventory.set(medicine.pharmacy_id, stock);
    return inventory;
  }, new Map<number, MedicineResult[]>());
  const mapPharmacies = Array.from(pharmacyInventory.values(), (stock) => stock[0]);
  const visiblePharmacies = mapPharmacies.slice((page - 1) * DISCOVERY_PAGE_SIZE, page * DISCOVERY_PAGE_SIZE);
  const totalPages = Math.ceil(mapPharmacies.length / DISCOVERY_PAGE_SIZE) || 1;
  const selectedPharmacy = mapPharmacies.find((pharmacy) => pharmacy.pharmacy_id === selectedPharmacyId);
  const selectedMedicines = selectedPharmacyId === null ? [] : pharmacyInventory.get(selectedPharmacyId) ?? [];

  if (selectedPharmacyId !== null) {
    return (
      <section className="pharmacy-map-experience" aria-label="Pharmacy map locator">
        <header className="pharmacy-map-topbar">
          <a href="/" className="pharmacy-map-brand" aria-label="MedBlitz home">
            <Logo size="sm" showSubtitle={false} inverse />
          </a>
          <nav aria-label="Locator navigation">
            <span className="active">Medicine Locator</span>
            {/* <span>Nearby pharmacies</span> */}
          </nav>
          <button type="button" className="pharmacy-map-back" onClick={() => setSelectedPharmacyId(null)}>
            <ArrowLeft size={15} /> Back to results
          </button>
        </header>

        <div className="pharmacy-map-workspace">
          <aside className="pharmacy-map-sidebar">
            <label htmlFor="pharmacy-map-search">Search medicines</label>
            <div className="pharmacy-map-search">
              <Search size={15} />
              <input
                id="pharmacy-map-search"
                ref={searchInput}
                type="search"
                placeholder="Medicine name or brand"
                value={query}
                onChange={(event) => {
                  setQuery(event.target.value);
                  setPage(1);
                }}
              />
            </div>
            <p className="pharmacy-map-status">
              <MapPin size={13} /> Finding nearby in {locationName} ({radiusKm} km radius)
            </p>
            <div className="pharmacy-map-selected">
              <h2>{selectedPharmacy?.pharmacy_name ?? 'Selected pharmacy'}</h2>
              <span>{selectedPharmacy?.pharmacy_address}</span>
              {selectedPharmacy && (
                <small>
                  {selectedPharmacy.haversine_distance_km.toFixed(1)} km away
                  {selectedPharmacy.verified_partner ? ' · Verified partner' : ' · Not verified'}
                </small>
              )}
            </div>

            <section className="pharmacy-map-inventory" aria-label="Available medicines at this pharmacy">
              <h2>Available medicines</h2>
              {selectedMedicines.map((item) => (
                <article className="pharmacy-map-inventory-item" key={`${item.medicine_id}-${item.batch_number}`}>
                  <div className="pharmacy-map-inventory-title">
                    <strong>{item.brand_name}</strong>
                    <span>{item.generic_name}</span>
                    {item.dosage_form && item.dosage_form !== 'Not specified' && (
                      <small>{item.dosage_form}</small>
                    )}
                    <small>{item.strength}</small>
                    <small>{item.is_scheduled_drug ? 'Scheduled medicine' : 'General medicine'}</small>
                  </div>
                  <div className="pharmacy-map-inventory-stock">
                    <span>₹{item.unit_price.toFixed(2)} per unit</span>
                    <span>{item.stock_quantity} in stock</span>
                  </div>
                  <button
                    type="button"
                    className="pharmacy-map-inventory-buy"
                    aria-label={`Add ${item.brand_name} to cart`}
                    onClick={() => handleAddToCart(item)}
                  >
                    <ShoppingBag size={14} /> Add to cart
                  </button>
                </article>
              ))}
              {selectedMedicines.length === 0 && (
                <p className="pharmacy-map-empty">No matching medicines at this pharmacy. Search another medicine.</p>
              )}
            </section>

            <div className="pharmacy-map-list" aria-label="Nearby pharmacies">
              <strong className="pharmacy-map-list-heading">Nearby pharmacies</strong>
              {mapPharmacies.map((pharmacy) => (
                <button
                  type="button"
                  className={`pharmacy-map-list-item${pharmacy.pharmacy_id === selectedPharmacyId ? ' selected' : ''}`}
                  key={pharmacy.pharmacy_id}
                  onClick={() => setSelectedPharmacyId(pharmacy.pharmacy_id)}
                >
                  <span>{pharmacy.pharmacy_name}</span>
                  <small>
                    {pharmacy.haversine_distance_km.toFixed(1)} km away ·{' '}
                    <em className={pharmacy.stock_quantity > 10 ? 'in-stock' : 'low-stock'}>
                      {pharmacy.stock_quantity > 10 ? 'In stock' : 'Low stock'}
                    </em>
                  </small>
                </button>
              ))}
              {loading && <p className="pharmacy-map-empty">Updating nearby pharmacies…</p>}
              {!loading && mapPharmacies.length === 0 && (
                <p className="pharmacy-map-empty">No pharmacies with matching stock. Try another medicine.</p>
              )}
            </div>

            <button
              type="button"
              className="pharmacy-map-route"
              disabled={!selectedPharmacy}
              onClick={() => {
                if (!selectedPharmacy) return;
                const directionsUrl = `https://www.google.com/maps/dir/?api=1&destination=${selectedPharmacy.pharmacy_latitude},${selectedPharmacy.pharmacy_longitude}`;
                window.open(directionsUrl, '_blank', 'noopener,noreferrer');
              }}
            >
              <Navigation size={15} /> Locate &amp; Route
            </button>
            <div className="pharmacy-map-sidebar-footer">
              <span className="connected-dot" /> {locationName} connected
            </div>
          </aside>

          <main className="pharmacy-map-canvas-area">
            <PharmacyMap
              medicines={medicines}
              latitude={latitude}
              longitude={longitude}
              selectedPharmacyId={selectedPharmacyId}
              focusView
              onSelectPharmacy={setSelectedPharmacyId}
            />
          </main>
        </div>
      </section>
    );
  }

  return (
    <div className="medicine-discovery">
      <section className="discovery-hero" aria-labelledby="discovery-title">
        <div className="discovery-hero-top">
          <div className="discovery-intro">
            <span className="discovery-eyebrow">Proximity discovery engine</span>
            <h1 id="discovery-title">Search medicines. Feel better, sooner.</h1>
            <p>Search medicine availability and pharmacy stock around your current location.</p>
          </div>
          <div className="discovery-highlights" aria-label="Discovery features">
            <span><ShieldCheck size={13} /> Verified care partners</span>
            <span><MapPin size={13} /> Local pharmacy discovery</span>
            <span><Navigation size={13} /> Real-time nearby stock</span>
            <span><Check size={13} /> Trusted care network</span>
          </div>
        </div>

        <div className="discovery-controls">
          <form
            className="discovery-search"
            role="search"
            onSubmit={(event) => {
              event.preventDefault();
              setPage(1);
              void fetchMedicines();
            }}
          >
            <Search className="discovery-search-icon" size={17} aria-hidden="true" />
            <input
              ref={searchInput}
              type="search"
              aria-label="Search medicines"
              placeholder="Search medicines, brands or generic names"
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                setPage(1);
              }}
            />
            {query && (
              <button type="button" onClick={() => setQuery('')} className="discovery-clear">
                Clear
              </button>
            )}
            <button
              type="submit"
              aria-label="Search nearby medicines"
              className="discovery-search-submit"
            >
              <Search size={16} />
            </button>
          </form>

          <div className="discovery-radius">
            <SlidersHorizontal size={15} aria-hidden="true" />
            <div className="discovery-radius-content">
              <div className="discovery-radius-label">
                <span>Haversine radius</span>
                <strong>{radiusKm} km</strong>
              </div>
              <input
                type="range"
                min="1"
                max="25"
                step="1"
                aria-label="Search radius in kilometers"
                value={radiusKm}
                onChange={(e) => {
                  setRadiusKm(Number(e.target.value));
                  setPage(1);
                }}
              />
            </div>
          </div>
        </div>

        <div className="discovery-popular">
          <span>Popular:</span>
          {['Dolo 650', 'Augmentin 625', 'Azithral', 'Paracetamol', 'Pantocid', 'Montair LC'].map((pill) => (
            <button
              key={pill}
              type="button"
              aria-pressed={query === pill}
              onClick={() => {
                setQuery(pill);
                setPage(1);
                setSearchRevision((revision) => revision + 1);
              }}
            >
              {pill}
            </button>
          ))}
          <button
            type="button"
            className="discovery-location"
            onClick={() => detectLocation()}
            disabled={detectingGps}
            title={locationName}
          >
            <Navigation size={13} className={detectingGps ? 'animate-spin' : ''} />
            {detectingGps ? 'Locating...' : 'Use my location'}
          </button>
        </div>
        <p className="mt-3 flex items-center gap-1.5 text-xs text-slate-500" aria-live="polite">
          <MapPin size={13} />
          {detectingGps ? 'Detecting your location…' : `Searching near ${locationName}`}
        </p>
        {locationMessage && (
          <p className="mt-1 text-xs text-amber-700" role="status">{locationMessage}</p>
        )}
      </section>

      <div className="discovery-results-meta">
        <span>
          Showing <strong>{visiblePharmacies.length}</strong> of <strong>{mapPharmacies.length}</strong> nearby pharmacies with matching stock
        </span>
        <span>Page {page} of {totalPages}</span>
      </div>

      {!loadError && (
        <PharmacyMap
          medicines={medicines}
          latitude={latitude}
          longitude={longitude}
          onSelectPharmacy={setSelectedPharmacyId}
        />
      )}

      {/* Nearby pharmacy results */}
      {loading ? (
        <div className="py-20 flex flex-col items-center justify-center text-slate-400 gap-3">
          <div className="w-8 h-8 border-3 border-brand-500 border-t-transparent rounded-full animate-spin" />
          <p className="text-xs font-mono">Computing Haversine distances across network nodes...</p>
        </div>
      ) : loadError ? (
        <div className="p-8 text-center bg-white border border-slate-200 rounded-2xl">
          <Info className="w-8 h-8 text-slate-400 mx-auto mb-2" />
          <h3 className="text-base font-semibold text-slate-800">Medicine search is unavailable</h3>
          <p className="text-xs text-slate-500 mt-1">{loadError}</p>
        </div>
      ) : medicines.length === 0 ? (
        <div className="discovery-empty">
          <Info className="w-8 h-8 text-slate-400 mx-auto mb-2" />
          <h3 className="text-base font-semibold text-slate-800">No matching stocks found</h3>
          <p className="text-xs text-slate-500 max-w-sm mx-auto mt-1">
            Try expanding the radius slider or searching for the generic drug active compound.
          </p>
          <button
            onClick={() => {
              setQuery('');
              setRadiusKm(25);
            }}
            className="mt-4 px-4 py-2 text-xs font-semibold text-brand-700 bg-brand-50 border border-brand-200 rounded-lg hover:bg-brand-100"
          >
            Reset Filters
          </button>
        </div>
      ) : (
        <div className="discovery-card-grid">
          {visiblePharmacies.map((item) => {
            const pharmacyMedicines = pharmacyInventory.get(item.pharmacy_id) ?? [];
            const medicineCount = new Set(pharmacyMedicines.map((medicine) => medicine.medicine_id)).size;
            return (
              <div
                key={item.pharmacy_id}
                className="discovery-card"
              >
                <div>
                  <div className="discovery-card-top">
                    <span className="discovery-distance">
                      <MapPin size={12} />
                      {item.haversine_distance_km.toFixed(2)} km away
                    </span>
                    <span className="discovery-pharmacy-count">
                      {medicineCount} medicine{medicineCount === 1 ? '' : 's'}
                    </span>
                  </div>

                  <h2>{item.pharmacy_name}</h2>
                  <p className="discovery-card-generic">Open this pharmacy to choose a medicine</p>

                  <div className="discovery-pharmacy">
                    <div>
                      <strong>{item.verified_partner ? 'Verified pharmacy' : 'Verification not completed'}</strong>
                      {item.verified_partner && <Check size={13} aria-label="Verified partner" />}
                    </div>
                    <p>{item.pharmacy_address}</p>
                  </div>
                </div>

                <div className="discovery-card-bottom">
                  <button
                    type="button"
                    onClick={() => setSelectedPharmacyId(item.pharmacy_id)}
                    className="discovery-reserve"
                    aria-label={`Enter ${item.pharmacy_name} to view available medicines`}
                  >
                    <span>View pharmacy &amp; stock</span>
                    <Navigation size={13} />
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Pagination Controls */}
      {totalPages > 1 && (
        <div className="discovery-pagination">
          <button
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            disabled={page === 1}
            className="p-2 border border-slate-200 rounded-lg hover:bg-slate-50 text-slate-600 disabled:opacity-40"
          >
            <ChevronLeft className="w-4 h-4" />
          </button>
          <span className="text-xs font-mono text-slate-600 px-3">
            {page} / {totalPages}
          </span>
          <button
            onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            disabled={page === totalPages}
            className="p-2 border border-slate-200 rounded-lg hover:bg-slate-50 text-slate-600 disabled:opacity-40"
          >
            <ChevronRight className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* <footer className="discovery-footer">
        <strong>Med<span>Blitz</span></strong>
        <span>Copyright © {new Date().getFullYear()} MedBlitz. All rights reserved.</span>
      </footer> */}
    </div>
  );
};
