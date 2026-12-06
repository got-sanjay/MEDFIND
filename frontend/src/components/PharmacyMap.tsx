import React, { useEffect, useRef } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { MapPin } from 'lucide-react';
import { MedicineResult } from '../types';

interface PharmacyMapProps {
  medicines: MedicineResult[];
  latitude: number;
  longitude: number;
  selectedPharmacyId?: number | null;
  focusView?: boolean;
  onSelectPharmacy?: (pharmacyId: number) => void;
  onReserveMedicine?: (medicine: MedicineResult) => void;
}

export const PharmacyMap: React.FC<PharmacyMapProps> = ({
  medicines,
  latitude,
  longitude,
  selectedPharmacyId = null,
  focusView = false,
  onSelectPharmacy,
  onReserveMedicine,
}) => {
  const mapElement = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map | null>(null);
  const markers = useRef<L.LayerGroup | null>(null);
  const reserveMedicine = useRef(onReserveMedicine);
  reserveMedicine.current = onReserveMedicine;

  useEffect(() => {
    if (!mapElement.current) return;

    const instance = L.map(mapElement.current, { scrollWheelZoom: false }).setView(
      [latitude, longitude],
      13,
    );
    const streetLayer = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      maxZoom: 19,
    });
    const satelliteLayer = L.tileLayer(
      'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
      {
        attribution: 'Tiles &copy; Esri, Maxar, Earthstar Geographics, and the GIS User Community',
        maxZoom: 19,
      },
    ).addTo(instance);
    L.control.layers({ Satellite: satelliteLayer, Streets: streetLayer }, undefined, { position: 'topright' })
      .addTo(instance);
    map.current = instance;
    markers.current = L.layerGroup().addTo(instance);

    return () => {
      instance.remove();
      map.current = null;
      markers.current = null;
    };
  }, []);

  useEffect(() => {
    const instance = map.current;
    const markerLayer = markers.current;
    if (!instance || !markerLayer) return;

    markerLayer.clearLayers();
    const center = L.latLng(latitude, longitude);
    const bounds = L.latLngBounds([center]);

    L.circleMarker(center, {
      radius: 8,
      color: '#ffffff',
      weight: 3,
      fillColor: '#2476e8',
      fillOpacity: 1,
    })
      .bindTooltip('Your search location')
      .addTo(markerLayer);

    const pharmacies = new Map<number, MedicineResult>();
    for (const medicine of medicines) {
      if (
        Number.isFinite(medicine.pharmacy_latitude) &&
        Number.isFinite(medicine.pharmacy_longitude) &&
        Math.abs(medicine.pharmacy_latitude) <= 90 &&
        Math.abs(medicine.pharmacy_longitude) <= 180
      ) {
        if (!pharmacies.has(medicine.pharmacy_id)) {
          pharmacies.set(medicine.pharmacy_id, medicine);
        }
      }
    }

    let markerNumber = 0;
    let selectedMarker: L.Marker | null = null;
    for (const pharmacy of pharmacies.values()) {
      markerNumber += 1;
      const location = L.latLng(pharmacy.pharmacy_latitude, pharmacy.pharmacy_longitude);
      bounds.extend(location);
      const markerLabel = document.createElement('span');
      markerLabel.textContent = focusView ? pharmacy.pharmacy_name : String(markerNumber);
      if (!focusView) {
        const markerNumberLabel = document.createElement('b');
        markerNumberLabel.textContent = String(markerNumber);
        markerLabel.replaceChildren(markerNumberLabel);
      }
      const isSelected = pharmacy.pharmacy_id === selectedPharmacyId;
      const icon = L.divIcon({
        className: `pharmacy-map-marker${focusView ? ' pharmacy-map-marker-label' : ''}${isSelected ? ' is-selected' : ''}`,
        html: markerLabel,
        iconSize: focusView ? [190, 38] : [32, 38],
        iconAnchor: focusView ? [95, 36] : [16, 36],
      });
      const marker = L.marker(location, { icon }).addTo(markerLayer);
      marker.on('click', () => onSelectPharmacy?.(pharmacy.pharmacy_id));
      if (isSelected) selectedMarker = marker;

      if (focusView) {
        const popup = document.createElement('div');
        popup.className = 'pharmacy-map-detail';

        const badges = document.createElement('div');
        badges.className = 'pharmacy-map-detail-badges';
        const distance = document.createElement('span');
        distance.textContent = `${pharmacy.haversine_distance_km.toFixed(2)} km away`;
        badges.append(distance);
        const status = document.createElement('span');
        status.className = pharmacy.is_scheduled_drug ? 'scheduled' : 'general';
        status.textContent = pharmacy.is_scheduled_drug ? 'Scheduled drug' : 'General';
        badges.append(status);

        const medicineName = document.createElement('strong');
        medicineName.className = 'pharmacy-map-detail-name';
        medicineName.textContent = pharmacy.brand_name;
        const generic = document.createElement('p');
        generic.className = 'pharmacy-map-detail-generic';
        generic.textContent = `${pharmacy.generic_name} · ${pharmacy.strength}`;

        const pharmacyDetails = document.createElement('div');
        pharmacyDetails.className = 'pharmacy-map-detail-pharmacy';
        const pharmacyName = document.createElement('strong');
        pharmacyName.textContent = pharmacy.pharmacy_name;
        const address = document.createElement('span');
        address.textContent = pharmacy.pharmacy_address;
        pharmacyDetails.append(pharmacyName, address);

        const priceStock = document.createElement('div');
        priceStock.className = 'pharmacy-map-detail-price-stock';
        const price = document.createElement('div');
        const priceLabel = document.createElement('span');
        priceLabel.textContent = 'Price per unit';
        const priceValue = document.createElement('strong');
        priceValue.textContent = `₹${pharmacy.unit_price.toFixed(2)}`;
        price.append(priceLabel, priceValue);
        const stock = document.createElement('div');
        const stockLabel = document.createElement('span');
        stockLabel.textContent = 'Live stock';
        const stockValue = document.createElement('strong');
        stockValue.textContent = `${pharmacy.stock_quantity} units available`;
        stock.append(stockLabel, stockValue);
        priceStock.append(price, stock);

        const reserve = document.createElement('button');
        reserve.type = 'button';
        reserve.className = 'pharmacy-map-detail-reserve';
        reserve.textContent = 'Reserve for Pickup';
        reserve.addEventListener('click', (event) => {
          event.stopPropagation();
          reserveMedicine.current?.(pharmacy);
        });

        popup.append(badges, medicineName, generic, pharmacyDetails, priceStock, reserve);
        L.DomEvent.disableClickPropagation(popup);
        marker.bindPopup(popup, { className: 'pharmacy-map-detail-popup', closeButton: false, offset: [0, -22] });
      } else {
        const popup = document.createElement('div');
        const name = document.createElement('strong');
        name.textContent = pharmacy.pharmacy_name;
        const stock = document.createElement('p');
        stock.textContent = `${pharmacy.brand_name} · ${pharmacy.stock_quantity} units · ₹${pharmacy.unit_price.toFixed(2)}`;
        const directions = document.createElement('a');
        directions.href = `https://www.google.com/maps/dir/?api=1&destination=${pharmacy.pharmacy_latitude},${pharmacy.pharmacy_longitude}`;
        directions.target = '_blank';
        directions.rel = 'noreferrer';
        directions.textContent = 'Get directions';
        popup.append(name, stock, directions);
        marker.bindPopup(popup);
      }
    }

    if (pharmacies.size > 0) {
      instance.fitBounds(bounds, { padding: [32, 32], maxZoom: 15 });
    } else {
      instance.setView(center, 13);
    }
    selectedMarker?.openPopup();
    instance.invalidateSize();
  }, [medicines, latitude, longitude, selectedPharmacyId, focusView, onSelectPharmacy]);

  return (
    <section className={`pharmacy-map-panel${focusView ? ' pharmacy-map-focus' : ''}`} aria-label="Nearby pharmacy map">
      <div className="pharmacy-map-heading">
        <div>
          <strong>Nearby medicine availability</strong>
          <span>Map pins show pharmacies with matching stock</span>
        </div>
        <span className="pharmacy-map-provider"><MapPin size={14} /> Satellite map</span>
      </div>
      <div className="pharmacy-map-canvas" ref={mapElement} />
      <p className="pharmacy-map-attribution">
        Pharmacy locations and stock are provided by MEDFINDER. Use the map control to switch between satellite and street views.
      </p>
    </section>
  );
};
