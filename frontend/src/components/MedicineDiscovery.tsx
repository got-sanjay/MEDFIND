import React, { useState, useEffect } from 'react';
import { api } from '../services/api';
import { MedicineResult } from '../types';
import { useAuth } from '../context/AuthContext';
import { COIMBATORE_COORDINATES } from '../services/mockData';
import { PharmacyMap } from './PharmacyMap';
import {
  ArrowLeft,
  Crosshair,
  Search,
  MapPin,
  Navigation,
  SlidersHorizontal,
  ShieldCheck,
  AlertTriangle,
  ShoppingBag,
  Check,
  ChevronLeft,
  ChevronRight,
  Info,
} from 'lucide-react';

const DISCOVERY_PAGE_SIZE = 8;

interface MedicineDiscoveryProps {
  initialQuery?: string;
  onRequireAuth?: () => void;
  onOpenCart?: () => void;
}

export const MedicineDiscovery: React.FC<MedicineDiscoveryProps> = ({
  initialQuery = '',
  onRequireAuth,
  onOpenCart,
}) => {
  const { addToCart, isAuthenticated } = useAuth();
  const [query, setQuery] = useState(initialQuery);
  const [latitude, setLatitude] = useState(COIMBATORE_COORDINATES.latitude);
  const [longitude, setLongitude] = useState(COIMBATORE_COORDINATES.longitude);
  const [locationName, setLocationName] = useState(COIMBATORE_COORDINATES.locationName);
  const [radiusKm, setRadiusKm] = useState(15);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [detectingGps, setDetectingGps] = useState(false);
  const [medicines, setMedicines] = useState<MedicineResult[]>([]);
  const [selectedPharmacyId, setSelectedPharmacyId] = useState<number | null>(null);
  const [totalPages, setTotalPages] = useState(1);
  const [totalItems, setTotalItems] = useState(0);
  const [addedAnimation, setAddedAnimation] = useState<number | null>(null);

  const fetchMedicines = async () => {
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
      });
      setMedicines(res.items);
      setTotalPages(Math.ceil(res.total / DISCOVERY_PAGE_SIZE) || 1);
      setTotalItems(res.total);
    } catch (e) {
      setLoadError(e instanceof Error ? e.message : 'Could not load medicines.');
      setMedicines([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const timer = setTimeout(() => {
      fetchMedicines();
    }, 250);
    return () => clearTimeout(timer);
  }, [query, latitude, longitude, radiusKm]);

  const visibleMedicines = medicines.slice((page - 1) * DISCOVERY_PAGE_SIZE, page * DISCOVERY_PAGE_SIZE);

  const detectLocation = () => {
    if (!navigator.geolocation) {
      alert('Geolocation is not supported by your browser. Using Coimbatore GPS defaults.');
      return;
    }
    setDetectingGps(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLatitude(pos.coords.latitude);
        setLongitude(pos.coords.longitude);
        setLocationName(`Current GPS Fix (${pos.coords.latitude.toFixed(4)}, ${pos.coords.longitude.toFixed(4)})`);
        setDetectingGps(false);
      },
      () => {
        setLatitude(COIMBATORE_COORDINATES.latitude);
        setLongitude(COIMBATORE_COORDINATES.longitude);
        setLocationName('Coimbatore Center (GPS Fallback Active)');
        setDetectingGps(false);
      },
      { timeout: 7000 }
    );
  };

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
    setAddedAnimation(item.medicine_id);
    setTimeout(() => setAddedAnimation(null), 1200);
    if (isAuthenticated) onOpenCart?.();
    else onRequireAuth?.();
  };

  const mapPharmacies = Array.from(
    visibleMedicines.reduce((pharmacyMap, medicine) => {
      if (!pharmacyMap.has(medicine.pharmacy_id)) {
        pharmacyMap.set(medicine.pharmacy_id, medicine);
      }
      return pharmacyMap;
    }, new Map<number, MedicineResult>()).values(),
  );
  const selectedPharmacy = mapPharmacies.find((pharmacy) => pharmacy.pharmacy_id === selectedPharmacyId);

  if (selectedPharmacyId !== null) {
    return (
      <section className="pharmacy-map-experience" aria-label="Pharmacy map locator">
        <header className="pharmacy-map-topbar">
          <a href="/" className="pharmacy-map-brand" aria-label="MEDFINDER home">
            {/* <Crosshair size={25} /> */}
            <span>MED<span>FINDER</span></span>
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
            <p className="pharmacy-map-connected"><span /> Connected to live pharmacy stock</p>

            <div className="pharmacy-map-list" aria-label="Nearby pharmacies">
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
              medicines={visibleMedicines}
              latitude={latitude}
              longitude={longitude}
              selectedPharmacyId={selectedPharmacyId}
              focusView
              onSelectPharmacy={setSelectedPharmacyId}
              onReserveMedicine={handleAddToCart}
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
            <p>Map search for available medicines and nearby stock — all in Coimbatore.</p>
          </div>
          <div className="discovery-highlights" aria-label="Discovery features">
            <span><ShieldCheck size={13} /> Verified care partners</span>
            <span><MapPin size={13} /> Local pharmacy discovery</span>
            <span><Navigation size={13} /> Real-time nearby stock</span>
            <span><Check size={13} /> Trusted care network</span>
          </div>
        </div>

        <div className="discovery-controls">
          <div className="discovery-search">
            <Search className="discovery-search-icon" size={17} aria-hidden="true" />
            <input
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
              type="button"
              aria-label="Search nearby medicines"
              className="discovery-search-submit"
              onClick={() => {
                setPage(1);
                fetchMedicines();
              }}
            >
              <Search size={16} />
            </button>
          </div>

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
              }}
            >
              {pill}
            </button>
          ))}
          <button
            type="button"
            className="discovery-location"
            onClick={detectLocation}
            disabled={detectingGps}
            title={locationName}
          >
            <Navigation size={13} className={detectingGps ? 'animate-spin' : ''} />
            {detectingGps ? 'Locating...' : 'Use my location'}
          </button>
        </div>
      </section>

      <div className="discovery-results-meta">
        <span>
          Showing <strong>{visibleMedicines.length}</strong> of <strong>{totalItems}</strong> matching pharmacy stock records
        </span>
        <span>Page {page} of {totalPages || 1}</span>
      </div>

      {!loadError && (
        <PharmacyMap
          medicines={visibleMedicines}
          latitude={latitude}
          longitude={longitude}
          onSelectPharmacy={setSelectedPharmacyId}
        />
      )}

      {/* Grid of Medicine Cards */}
      {loading ? (
        <div className="py-20 flex flex-col items-center justify-center text-slate-400 gap-3">
          <div className="w-8 h-8 border-3 border-emerald-500 border-t-transparent rounded-full animate-spin" />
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
            className="mt-4 px-4 py-2 text-xs font-semibold text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-lg hover:bg-emerald-100"
          >
            Reset Filters
          </button>
        </div>
      ) : (
        <div className="discovery-card-grid">
          {visibleMedicines.map((item) => (
            <div
              key={`${item.medicine_id}-${item.pharmacy_id}`}
              className="discovery-card"
            >
              <div>
                <div className="discovery-card-top">
                  <span className="discovery-distance">
                    <MapPin size={12} />
                    {item.haversine_distance_km.toFixed(2)} km away
                  </span>

                  {item.is_scheduled_drug ? (
                    <span className="discovery-drug-status scheduled">
                      <AlertTriangle size={12} />
                      SCHEDULED DRUG
                    </span>
                  ) : (
                    <span className="discovery-drug-status general">
                      <ShieldCheck size={12} />
                      GENERAL
                    </span>
                  )}
                </div>

                <h2>{item.brand_name}</h2>
                <p className="discovery-card-generic">
                  {item.generic_name} • {item.strength}
                </p>

                <div className="discovery-pharmacy">
                  <div>
                    <strong>{item.pharmacy_name}</strong>
                    {item.verified_partner && <Check size={13} aria-label="Verified partner" />}
                  </div>
                  <p>{item.pharmacy_address}</p>
                </div>
              </div>

              <div className="discovery-card-bottom">
                <div className="discovery-price-stock">
                  <div>
                    <span>Price per unit</span>
                    <strong>₹{item.unit_price.toFixed(2)}</strong>
                  </div>
                  <div className="discovery-stock">
                    <span>Live stock</span>
                    <strong>{item.stock_quantity} units available</strong>
                  </div>
                </div>

                <button
                  onClick={() => handleAddToCart(item)}
                  className="discovery-reserve"
                >
                  {addedAnimation === item.medicine_id ? (
                    <>
                      <Check size={14} />
                      <span>Added to cart</span>
                    </>
                  ) : (
                    <>
                      <ShoppingBag size={14} />
                      <span>Reserve for Pickup</span>
                      <Navigation size={13} />
                    </>
                  )}
                </button>
              </div>
            </div>
          ))}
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
        <strong>MED<span>FINDER</span></strong>
        <span>Copyright © {new Date().getFullYear()} MEDFINDER. All rights reserved.</span>
      </footer> */}
    </div>
  );
};
