export interface LocationBounds {
  south: number;
  north: number;
  west: number;
  east: number;
}

export interface LocationSearchResult {
  id: string;
  name: string;
  displayName: string;
  latitude: number;
  longitude: number;
  bounds: LocationBounds | null;
}

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null && !Array.isArray(value);

const toNumber = (value: unknown): number | null => {
  if (typeof value !== 'string' && typeof value !== 'number') return null;
  if (typeof value === 'string' && value.trim() === '') return null;

  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
};

const getAddressName = (value: unknown): string | null => {
  if (!isRecord(value)) return null;

  for (const key of ['neighbourhood', 'suburb', 'city_district', 'city', 'town', 'village', 'municipality', 'county']) {
    const name = value[key];
    if (typeof name === 'string' && name.trim()) return name.trim();
  }

  return null;
};

const parseBounds = (value: unknown): LocationBounds | null => {
  if (!Array.isArray(value) || value.length < 4) return null;

  const [south, north, west, east] = value.map(toNumber);
  if (
    south === null ||
    north === null ||
    west === null ||
    east === null ||
    south > north ||
    west > east ||
    south < -90 ||
    north > 90 ||
    west < -180 ||
    east > 180
  ) {
    return null;
  }

  return { south, north, west, east };
};

const parsePlace = (value: unknown): LocationSearchResult | null => {
  if (!isRecord(value)) return null;

  const latitude = toNumber(value.lat);
  const longitude = toNumber(value.lon);
  const displayName = typeof value.display_name === 'string' ? value.display_name.trim() : '';
  if (
    latitude === null ||
    longitude === null ||
    Math.abs(latitude) > 90 ||
    Math.abs(longitude) > 180 ||
    !displayName
  ) {
    return null;
  }

  const name = typeof value.name === 'string' && value.name.trim()
    ? value.name.trim()
    : getAddressName(value.address) ?? displayName.split(',')[0].trim();
  const id = typeof value.place_id === 'string' || typeof value.place_id === 'number'
    ? String(value.place_id)
    : `${latitude},${longitude}`;

  return {
    id,
    name,
    displayName,
    latitude,
    longitude,
    bounds: parseBounds(value.boundingbox),
  };
};

export const searchLocations = async (query: string): Promise<LocationSearchResult[]> => {
  const params = new URLSearchParams({
    q: query.trim(),
    format: 'jsonv2',
    addressdetails: '1',
    limit: '5',
  });

  let response: Response;
  try {
    response = await fetch(`https://nominatim.openstreetmap.org/search?${params.toString()}`, {
      headers: { Accept: 'application/json' },
    });
  } catch (error) {
    if (error instanceof TypeError) {
      throw new Error('Place search is unavailable. Check your connection and try again.');
    }
    throw error;
  }

  if (!response.ok) {
    if (response.status === 429) {
      throw new Error('Place search is busy. Wait a moment and try again.');
    }
    throw new Error(`Place search failed (HTTP ${response.status}). Please try again.`);
  }

  let payload: unknown;
  try {
    payload = await response.json();
  } catch (error) {
    if (error instanceof SyntaxError) {
      throw new Error('Place search returned invalid data. Please try again.');
    }
    throw error;
  }

  if (!Array.isArray(payload)) {
    throw new Error('Place search returned an unexpected response. Please try again.');
  }

  return payload
    .map(parsePlace)
    .filter((place): place is LocationSearchResult => place !== null);
};
