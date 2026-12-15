import { useEffect, useRef } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import type { LocationBounds } from '../services/locationSearch';

interface HomeHeroMapProps {
  latitude: number;
  longitude: number;
  locationName: string;
  bounds: LocationBounds | null;
}

export const HomeHeroMap = ({ latitude, longitude, locationName, bounds }: HomeHeroMapProps) => {
  const mapElement = useRef<HTMLDivElement>(null);
  const mapInstance = useRef<L.Map | null>(null);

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
      [latitude, longitude],
      14,
    );
    mapInstance.current = map;

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      keepBuffer: 1,
      maxZoom: 19,
      updateWhenIdle: true,
    }).addTo(map);

    map.whenReady(() => map.invalidateSize());

    return () => {
      map.remove();
      mapInstance.current = null;
    };
  }, []);

  useEffect(() => {
    if (!mapInstance.current) return;

    if (bounds) {
      mapInstance.current.fitBounds(
        [
          [bounds.south, bounds.west],
          [bounds.north, bounds.east],
        ],
        { maxZoom: 15, padding: [48, 48] },
      );
      return;
    }

    mapInstance.current.flyTo([latitude, longitude], 14, { duration: 0.8 });
  }, [bounds, latitude, longitude]);

  return (
    <div className="home-hero-map" role="region" aria-label={`Street map centered on ${locationName}`}>
      <div className="home-hero-map-canvas" ref={mapElement} />
    </div>
  );
};
