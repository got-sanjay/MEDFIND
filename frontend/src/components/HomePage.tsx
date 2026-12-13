import React, { useState } from 'react';
import {
  ArrowRight,
  BadgeCheck,
  Building2,
  ClipboardPlus,
  HeartPulse,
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

export const HomePage: React.FC<HomePageProps> = ({ onSearch, onSignIn }) => {
  const [query, setQuery] = useState('');
  const search = (event?: React.FormEvent) => {
    event?.preventDefault();
    onSearch(query.trim());
  };

  return (
  <div className="home-page">
    <section className="home-hero">
      <div className="home-hero-copy">
        <span className="home-eyebrow"><span className="home-eyebrow-dot" /> HEALTHCARE, MADE CLOSER</span>
        <h1>Find your medicine.<br /><span>Feel better, sooner.</span></h1>
        <p>Find nearby pharmacy stock, manage prescriptions, and connect with trusted care — all in one place.</p>
        <form className="home-search" role="search" onSubmit={search}>
          <Search size={20} aria-hidden="true" />
          <input
            aria-label="Search medicines"
            placeholder="Search medicines, brands or generic names"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
          <button className="home-search-submit" type="submit" aria-label="Search nearby medicines">
            <ArrowRight size={19} />
          </button>
        </form>
        <div className="home-location"><MapPin size={15} /> Serving Coimbatore and nearby communities</div>
        <div className="home-hero-actions">
          <button className="home-primary-button" type="button" onClick={() => search()}>Explore medicines <ArrowRight size={16} /></button>
          <button className="home-text-button" type="button" onClick={onSignIn}>Upload prescription <ClipboardPlus size={16} /></button>
        </div>
      </div>

      <div className="home-hero-art" aria-label="Medicine locator preview">
        <div className="hero-orbit hero-orbit-one" />
        <div className="hero-orbit hero-orbit-two" />
        <div className="hero-cross">+</div>
        <div className="hero-map-card">
          <div className="hero-map-road road-one" />
          <div className="hero-map-road road-two" />
          <div className="hero-map-road road-three" />
          <span className="map-pin pin-one"><MapPin size={18} fill="currentColor" /></span>
          <span className="map-pin pin-two"><MapPin size={18} fill="currentColor" /></span>
          <span className="map-pin pin-three"><MapPin size={18} fill="currentColor" /></span>
          <div className="hero-map-label"><span className="live-dot" /> Nearby care</div>
        </div>
        <div className="hero-stock-card">
          <span className="stock-card-icon"><Pill size={20} /></span>
          <span><strong>Care within reach</strong><small>Search local medicine stock</small></span>
          <ArrowRight size={16} />
        </div>
        <div className="hero-verified-card"><ShieldCheck size={17} /> Trusted care network</div>
        <div className="hero-illustration-pill"><Pill size={36} /></div>
      </div>
      <div className="home-hero-decor decor-circle" />
      <div className="home-hero-decor decor-square" />
    </section>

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
