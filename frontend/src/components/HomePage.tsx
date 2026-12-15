import React, { useEffect, useRef, useState } from 'react';
import {
  ArrowRight,
  BadgeCheck,
  Building2,
  ChevronDown,
  ClipboardPlus,
  HeartPulse,
  LoaderCircle,
  MapPin,
  MapPinned,
  Pill,
  ScanLine,
  Search,
  ShieldCheck,
  Stethoscope,
  Store,
  Truck,
} from 'lucide-react';
import { Logo } from './Logo';
import { HomeHeroMap } from './HomeHeroMap';
import { api } from '../services/api';
import { COIMBATORE_COORDINATES } from '../services/mockData';
import { searchLocations } from '../services/locationSearch';
import type { LocationBounds, LocationSearchResult } from '../services/locationSearch';
import type { MedicineSuggestion } from '../types';

interface HomePageProps {
  onSearch: (query: string) => void;
  onSignIn: () => void;
}

const categories = [
  { label: 'Upload a prescription', icon: ClipboardPlus, color: 'mint', action: 'signin' },
  { label: 'Find pharmacies', icon: Store, color: 'peach', action: 'search' },
  { label: 'Specialists & doctors', icon: Stethoscope, color: 'blue', action: 'partners' },
  { label: 'Everyday wellness', icon: HeartPulse, color: 'pink', action: 'search' },
  { label: 'Nearby medicine stock', icon: Pill, color: 'yellow', action: 'search' },
  { label: 'Prescription scan', icon: ScanLine, color: 'lavender', action: 'signin' },
];

const highlights = [
  { title: 'Find care, close by', detail: 'Discover pharmacies and medicine availability around you.', icon: MapPinned },
  { title: 'Prescription, simplified', detail: 'Upload a prescription and follow its verification status.', icon: ScanLine },
  { title: 'Verified care network', detail: 'Connect with participating pharmacies and clinicians.', icon: BadgeCheck },
];

const pharmacies = [
  { name: 'Apollo Pharmacy', area: 'Gandhipuram', initials: 'A', color: 'green' },
  { name: 'MedPlus', area: 'RS Puram', initials: 'M', color: 'blue' },
  { name: 'KMCH In-house Pharmacy', area: 'Avinashi Road', initials: 'K', color: 'orange' },
  { name: 'PSG Hospitals Pharmacy', area: 'Peelamedu', initials: 'P', color: 'purple' },
];

const popularMedicineSearches = ['Paracetamol', 'Dolo 650', 'Augmentin', 'Azithromycin'];

interface HeroLocation {
  name: string;
  latitude: number;
  longitude: number;
  bounds: LocationBounds | null;
}

export const HomePage: React.FC<HomePageProps> = ({ onSearch, onSignIn }) => {
  const [query, setQuery] = useState('');
  const [medicineSearchOpen, setMedicineSearchOpen] = useState(false);
  const [medicineSuggestions, setMedicineSuggestions] = useState<MedicineSuggestion[]>([]);
  const [medicineSearchLoading, setMedicineSearchLoading] = useState(false);
  const [medicineSearchError, setMedicineSearchError] = useState('');
  const [medicineSearchCompleted, setMedicineSearchCompleted] = useState(false);
  const medicineSearchRef = useRef<HTMLDivElement>(null);
  const medicineInputRef = useRef<HTMLInputElement>(null);
  const [location, setLocation] = useState<HeroLocation>({
    name: 'Coimbatore',
    latitude: COIMBATORE_COORDINATES.latitude,
    longitude: COIMBATORE_COORDINATES.longitude,
    bounds: null,
  });
  const [locationPickerOpen, setLocationPickerOpen] = useState(false);
  const [locationQuery, setLocationQuery] = useState('');
  const [locationResults, setLocationResults] = useState<LocationSearchResult[]>([]);
  const [locationSearchLoading, setLocationSearchLoading] = useState(false);
  const [locationSearchError, setLocationSearchError] = useState('');
  const [locationSearchCompleted, setLocationSearchCompleted] = useState(false);

  useEffect(() => {
    if (!medicineSearchOpen) return;

    const closeOnOutsideClick = (event: PointerEvent) => {
      if (!medicineSearchRef.current?.contains(event.target as Node)) {
        setMedicineSearchOpen(false);
      }
    };
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setMedicineSearchOpen(false);
    };

    document.addEventListener('pointerdown', closeOnOutsideClick);
    document.addEventListener('keydown', closeOnEscape);
    return () => {
      document.removeEventListener('pointerdown', closeOnOutsideClick);
      document.removeEventListener('keydown', closeOnEscape);
    };
  }, [medicineSearchOpen]);

  useEffect(() => {
    if (medicineSearchOpen) medicineInputRef.current?.focus();
  }, [medicineSearchOpen]);

  useEffect(() => {
    const searchTerm = query.trim();
    if (!medicineSearchOpen || searchTerm.length < 2) {
      setMedicineSuggestions([]);
      setMedicineSearchLoading(false);
      setMedicineSearchError('');
      setMedicineSearchCompleted(false);
      return;
    }

    setMedicineSearchLoading(true);
    setMedicineSearchError('');
    setMedicineSearchCompleted(false);
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      try {
        const suggestions = await api.searchMedicineSuggestions(searchTerm, controller.signal);
        if (controller.signal.aborted) return;
        setMedicineSuggestions(suggestions);
        setMedicineSearchCompleted(true);
      } catch (error) {
        if (controller.signal.aborted) return;
        setMedicineSearchError(error instanceof Error
          ? error.message
          : 'Medicine suggestions could not be loaded. Try searching all medicines.');
      } finally {
        if (!controller.signal.aborted) setMedicineSearchLoading(false);
      }
    }, 220);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [medicineSearchOpen, query]);

  const search = (event?: React.FormEvent) => {
    event?.preventDefault();
    const searchTerm = query.trim();
    if (!searchTerm) {
      setMedicineSearchOpen(true);
      return;
    }
    setMedicineSearchOpen(false);
    onSearch(searchTerm);
  };

  const searchForMedicine = (searchTerm: string) => {
    setQuery(searchTerm);
    setMedicineSearchOpen(false);
    onSearch(searchTerm);
  };

  const searchForLocation = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const searchTerm = locationQuery.trim();
    if (!searchTerm) {
      setLocationSearchError('Enter a city, area or landmark to search.');
      setLocationSearchCompleted(false);
      setLocationResults([]);
      return;
    }

    setLocationSearchLoading(true);
    setLocationSearchError('');
    setLocationSearchCompleted(false);
    setLocationResults([]);
    try {
      const results = await searchLocations(searchTerm);
      setLocationResults(results);
      setLocationSearchCompleted(true);
    } catch (error) {
      setLocationSearchError(error instanceof Error
        ? error.message
        : 'Place search failed unexpectedly. Please try again.');
    } finally {
      setLocationSearchLoading(false);
    }
  };

  const chooseLocation = (place: LocationSearchResult) => {
    setLocation({
      name: place.name,
      latitude: place.latitude,
      longitude: place.longitude,
      bounds: place.bounds,
    });
    setLocationPickerOpen(false);
    setLocationQuery('');
    setLocationResults([]);
    setLocationSearchError('');
    setLocationSearchCompleted(false);
  };

  return (
  <div className="home-page">
    <section className="home-hero">
      <HomeHeroMap
        latitude={location.latitude}
        longitude={location.longitude}
        locationName={location.name}
        bounds={location.bounds}
      />
      <div className="home-hero-map-fade" aria-hidden="true" />
      <div className="home-hero-copy">
        <span className="home-eyebrow"><span className="home-eyebrow-dot" /> HEALTHCARE, MADE CLOSER</span>
        <h1>Find your medicine.<br /><span>Feel better, sooner.</span></h1>
        <p>Find nearby pharmacy stock, manage prescriptions, and connect with trusted care — all in one place.</p>
        <div className="home-search-wrap" ref={medicineSearchRef}>
          <form className="home-search" role="search" onSubmit={search}>
            <Search size={20} aria-hidden="true" />
            <input
              ref={medicineInputRef}
              aria-label="Search medicines"
              aria-controls="home-medicine-suggestions"
              aria-expanded={medicineSearchOpen}
              placeholder="Search medicines, brands or generic names"
              value={query}
              onFocus={() => setMedicineSearchOpen(true)}
              onChange={(event) => {
                setQuery(event.target.value);
                setMedicineSearchOpen(true);
                setMedicineSuggestions([]);
                setMedicineSearchLoading(event.target.value.trim().length >= 2);
                setMedicineSearchError('');
                setMedicineSearchCompleted(false);
              }}
            />
            <button className="home-search-submit" type="submit" aria-label="Search nearby medicines">
              <ArrowRight size={19} />
            </button>
          </form>
          {medicineSearchOpen && (
            <div
              id="home-medicine-suggestions"
              className="home-search-panel"
              role="region"
              aria-label="Medicine search suggestions"
              aria-busy={medicineSearchLoading}
            >
              {query.trim().length === 0 ? (
                <>
                  <p className="home-search-panel-title">Popular searches</p>
                  <div className="home-search-popular">
                    {popularMedicineSearches.map((medicine) => (
                      <button key={medicine} type="button" onClick={() => searchForMedicine(medicine)}>
                        <Pill size={14} aria-hidden="true" />
                        {medicine}
                      </button>
                    ))}
                  </div>
                </>
              ) : query.trim().length < 2 ? (
                <p className="home-search-message" role="status">Type at least 2 characters to see medicine matches.</p>
              ) : medicineSearchLoading ? (
                <p className="home-search-message" role="status">
                  <LoaderCircle size={16} className="animate-spin" aria-hidden="true" />
                  Searching medicine matches…
                </p>
              ) : medicineSearchError ? (
                <div className="home-search-empty">
                  <p className="home-search-message home-search-error" role="alert">{medicineSearchError}</p>
                  <button type="button" onClick={() => search()}>
                    Continue to medicine search <ArrowRight size={15} aria-hidden="true" />
                  </button>
                </div>
              ) : medicineSuggestions.length > 0 ? (
                <>
                  <p className="home-search-panel-title">Medicine matches</p>
                  <ul className="home-search-results">
                    {medicineSuggestions.map((medicine) => (
                      <li key={medicine.medicine_id}>
                        <button
                          type="button"
                          onClick={() => searchForMedicine(medicine.brand_name || medicine.generic_name)}
                        >
                          <span className="home-search-result-icon"><Pill size={16} aria-hidden="true" /></span>
                          <span className="home-search-result-copy">
                            <strong>{medicine.brand_name || medicine.generic_name}</strong>
                            <small>
                              {medicine.generic_name}
                              {medicine.formulation_strength ? ` · ${medicine.formulation_strength}` : ''}
                            </small>
                          </span>
                          <ArrowRight size={16} aria-hidden="true" />
                        </button>
                      </li>
                    ))}
                  </ul>
                  <button className="home-search-all" type="button" onClick={() => search()}>
                    Search all results for “{query.trim()}” <ArrowRight size={15} aria-hidden="true" />
                  </button>
                </>
              ) : medicineSearchCompleted ? (
                <div className="home-search-empty">
                  <p>No medicine names found for “{query.trim()}”.</p>
                  <button type="button" onClick={() => search()}>
                    Search for “{query.trim()}” anyway <ArrowRight size={15} aria-hidden="true" />
                  </button>
                </div>
              ) : null}
            </div>
          )}
        </div>
        <div className="home-location-wrap">
          <button
            type="button"
            className="home-location home-location-trigger"
            aria-controls="home-location-picker"
            aria-expanded={locationPickerOpen}
            onClick={() => {
              const nextOpen = !locationPickerOpen;
              setLocationPickerOpen(nextOpen);
              setLocationSearchError('');
              setLocationResults([]);
              setLocationSearchCompleted(false);
              if (!nextOpen) setLocationQuery('');
            }}
          >
            <MapPin size={15} aria-hidden="true" />
            <span className="home-location-label">Serving {location.name} and nearby communities</span>
            <span className="home-location-change">Change</span>
            <ChevronDown size={14} aria-hidden="true" />
          </button>
          {locationPickerOpen && (
            <div
              id="home-location-picker"
              className="home-location-panel"
              role="region"
              aria-label="Change map location"
              aria-busy={locationSearchLoading}
              onKeyDown={(event) => {
                if (event.key === 'Escape') setLocationPickerOpen(false);
              }}
            >
              <form className="home-location-form" role="search" aria-label="Search map locations" onSubmit={searchForLocation}>
                <label htmlFor="home-location-query">Search by city, area or landmark</label>
                <div className="home-location-input-row">
                  <input
                    id="home-location-query"
                    type="search"
                    autoComplete="off"
                    placeholder="e.g. Coimbatore, Tamil Nadu"
                    value={locationQuery}
                    onChange={(event) => setLocationQuery(event.target.value)}
                  />
                  <button type="submit" aria-label="Search places" disabled={locationSearchLoading}>
                    {locationSearchLoading
                      ? <LoaderCircle size={17} className="animate-spin" aria-hidden="true" />
                      : <Search size={17} aria-hidden="true" />}
                  </button>
                </div>
              </form>

              {locationSearchLoading && <p className="home-location-status" role="status">Searching places…</p>}
              {locationSearchError && <p className="home-location-error" role="alert">{locationSearchError}</p>}
              {locationSearchCompleted && locationResults.length === 0 && (
                <p className="home-location-status" role="status">No matching places found. Try a nearby area or city.</p>
              )}
              {locationResults.length > 0 && (
                <ul className="home-location-results" aria-label="Matching places">
                  {locationResults.map((place) => (
                    <li key={place.id}>
                      <button type="button" onClick={() => chooseLocation(place)}>
                        <strong>{place.name}</strong>
                        <span>{place.displayName}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
              <p className="home-location-attribution">
                Place search by <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a>
              </p>
            </div>
          )}
        </div>
        <div className="home-hero-actions">
          <button
            className="home-primary-button"
            type="button"
            aria-controls="home-medicine-suggestions"
            aria-expanded={medicineSearchOpen}
            onClick={() => setMedicineSearchOpen(true)}
          >
            Explore medicines <ArrowRight size={16} />
          </button>
          <button className="home-text-button" type="button" onClick={onSignIn}>Upload prescription <ClipboardPlus size={16} /></button>
        </div>
      </div>

      {/* <div className="home-hero-art" aria-hidden="true">
        <div className="hero-stock-card">
          <span className="stock-card-icon"><Pill size={20} /></span>
          <span><strong>Care within reach</strong><small>Search local medicine stock</small></span>
          <ArrowRight size={16} />
        </div>
        <div className="hero-verified-card"><ShieldCheck size={17} /> Trusted care network</div>
      </div> */}

      <section className="home-promise-strip" aria-label="MedBlitz services">
        <button type="button" onClick={() => document.getElementById('partners')?.scrollIntoView({ behavior: 'smooth' })}>
          <ShieldCheck size={16} /> Verified care partners
        </button>
        <button type="button" onClick={() => onSearch('')}>
          <MapPin size={16} /> Local pharmacy discovery
        </button>
        <button type="button" onClick={onSignIn}>
          <ScanLine size={16} /> Prescription tracking
        </button>
        <button type="button" onClick={onSignIn}>
          <Truck size={16} /> Convenient order updates
        </button>
      </section>
    </section>

    <section className="home-section home-categories" id="services">
      <div className="home-section-heading">
        <div><span className="home-section-kicker">HOW CAN WE HELP?</span><h2>Care that fits your day</h2></div>
        <a className="home-inline-link" href="#services">Explore all services <ArrowRight size={16} /></a>
      </div>
      <div className="home-category-grid">
        {categories.map(({ label, icon: Icon, color, action }) => (
          <button
            className="home-category-card"
            type="button"
            onClick={() => {
              if (action === 'signin') onSignIn();
              else if (action === 'partners') document.getElementById('partners')?.scrollIntoView({ behavior: 'smooth' });
              else onSearch('');
            }}
            key={label}
          >
            <span className={`category-icon ${color}`}><Icon size={23} strokeWidth={1.8} /></span>
            <span>{label}</span>
            <ArrowRight className="category-arrow" size={16} />
          </button>
        ))}
      </div>
    </section>

    <section className="home-promo-row" aria-label="MedBlitz benefits">
      <article className="home-promo-card promo-mint">
        <span className="promo-icon"><ScanLine size={22} /></span>
        <div><span className="promo-label">SMARTER PRESCRIPTIONS</span><h3>Scan. Verify. Stay informed.</h3><p>Keep prescription details and status in one easy-to-find place.</p></div>
        <button onClick={onSignIn} type="button" aria-label="Explore prescription tools"><ArrowRight size={18} /></button>
      </article>
      <article className="home-promo-card promo-peach">
        <span className="promo-icon"><MapPinned size={22} /></span>
        <div><span className="promo-label">LOCAL PHARMACY FINDER</span><h3>Your neighbourhood, at a glance.</h3><p>Explore nearby pharmacies and available medicine listings.</p></div>
        <button onClick={() => onSearch('')} type="button" aria-label="Find a pharmacy"><ArrowRight size={18} /></button>
      </article>
      <article className="home-promo-card promo-blue">
        <span className="promo-icon"><HeartPulse size={22} /></span>
        <div><span className="promo-label">CARE, CONNECTED</span><h3>All your care, together.</h3><p>Patients, pharmacies and clinicians work from one platform.</p></div>
        <a href="#about" aria-label="Discover connected care"><ArrowRight size={18} /></a>
      </article>
    </section>

    <section className="home-section home-partners" id="partners">
      <div className="home-section-heading">
        <div><span className="home-section-kicker">CARE IN YOUR COMMUNITY</span><h2>Pharmacy partners around Coimbatore</h2></div>
        <span className="home-area-pill"><MapPin size={14} /> Coimbatore, Tamil Nadu</span>
      </div>
      <div className="home-pharmacy-grid">
        {pharmacies.map((pharmacy) => (
          <button className="home-pharmacy-card" key={pharmacy.name} type="button" onClick={() => onSearch('')}>
            <span className={`pharmacy-avatar ${pharmacy.color}`}>{pharmacy.initials}</span>
            <span className="pharmacy-info"><strong>{pharmacy.name}</strong><small><MapPin size={12} /> {pharmacy.area}</small></span>
            <BadgeCheck className="pharmacy-badge" size={18} />
          </button>
        ))}
      </div>
      <p className="home-note">Partner names are shown for discovery; availability and services may vary by location.</p>
    </section>

    <section className="home-trust-banner">
      <div className="trust-banner-icon"><ShieldCheck size={30} /></div>
      <div><span>CONFIDENCE IN EVERY STEP</span><h2>Designed around your care and privacy.</h2><p>Prescription and account information stays within your secure MedBlitz workspace.</p></div>
      <button onClick={onSignIn} type="button">Sign in <ArrowRight size={16} /></button>
      <div className="trust-banner-shape" />
    </section>

    <section className="home-section home-why" id="about">
      <div className="home-section-heading">
        <div><span className="home-section-kicker">WHY MEDBLITZ?</span><h2>Less searching. More peace of mind.</h2></div>
      </div>
      <div className="home-benefit-grid">
        {highlights.map(({ title, detail, icon: Icon }, index) => (
          <article className="home-benefit" key={title}>
            <span className={`benefit-icon benefit-${index}`}><Icon size={21} /></span>
            <h3>{title}</h3><p>{detail}</p>
          </article>
        ))}
      </div>
    </section>

    <section className="home-city-card">
      <div className="city-copy"><span className="home-section-kicker">LOCAL CARE, CONNECTED</span><h2>Building a healthier<br />Coimbatore, together.</h2><p>MedBlitz brings patients, healthcare professionals and local pharmacies closer through one simple digital experience.</p><button className="home-primary-button" onClick={() => onSearch('')} type="button">Find nearby medicines <ArrowRight size={16} /></button></div>
      <div className="city-graphic" aria-hidden="true">
        <div className="city-sun" /><div className="city-hill hill-back" /><div className="city-hill hill-front" />
        <div className="city-building building-one"><span /><span /><span /></div>
        <div className="city-building building-two"><span /><span /><span /><span /></div>
        <div className="city-building building-three"><span /><span /><span /></div>
        <div className="city-cross">+</div>
      </div>
    </section>

    <footer className="home-footer">
      <div className="footer-brand"><div className="footer-logo"><Logo size="sm" showSubtitle={false} inverse /></div><p>Care, connected. Find local medicine listings and manage your healthcare journey in one place.</p></div>
      <div className="footer-links"><strong>Explore</strong><a href="#services">Services</a><a href="#partners">Pharmacy partners</a><a href="#about">About MedBlitz</a></div>
      <div className="footer-links"><strong>Get started</strong><button onClick={onSearch.bind(null, '')} type="button">Search medicines</button><button onClick={onSignIn} type="button">Account sign in</button></div>
      <div className="footer-contact"><span><Building2 size={16} /> Built for connected care</span><span><MapPin size={16} /> Coimbatore, Tamil Nadu</span></div>
      <div className="footer-bottom"><span>© {new Date().getFullYear()} MedBlitz</span><span>Supporting informed, connected care.</span></div>
    </footer>
  </div>
  );
};
