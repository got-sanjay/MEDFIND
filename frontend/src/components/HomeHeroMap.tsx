import { useEffect, useRef } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { COIMBATORE_COORDINATES } from '../services/mockData';

export const HomeHeroMap = () => {
  const mapElement = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!mapElement.current) return;

    const map = L.map(mapElement.current, {
      attributionControl: true,
      boxZoom: false,
      dragging: false,
      doubleClickZoom: false,
      keyboard: false,
      scrollWheelZoom: false,
      touchZoom: false,
      zoomControl: false,
    }).setView(
      [COIMBATORE_COORDINATES.latitude, COIMBATORE_COORDINATES.longitude],
      14,
    );

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      keepBuffer: 1,
      maxZoom: 19,
      updateWhenIdle: true,
    }).addTo(map);

    map.whenReady(() => map.invalidateSize());

    return () => {
      map.remove();
    };
  }, []);

  return (
    <div className="home-hero-map" role="region" aria-label="Street map centered on Coimbatore">
      <div className="home-hero-map-canvas" ref={mapElement} />
    </div>
  );
};
