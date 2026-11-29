import type { FeatureCollection, LineString, Point, Polygon } from 'geojson';

export const HUSSAIN_SAGAR_WATER: FeatureCollection<Polygon> = {
  type: 'FeatureCollection',
  features: [
    {
      type: 'Feature',
      properties: { name: 'Hussain Sagar Lake' },
      geometry: {
        type: 'Polygon',
        coordinates: [
          [
            [78.4640, 17.4310],
            [78.4705, 17.4322],
            [78.4775, 17.4318],
            [78.4795, 17.4255],
            [78.4790, 17.4195],
            [78.4765, 17.4148],
            [78.4725, 17.4135],
            [78.4675, 17.4145],
            [78.4630, 17.4178],
            [78.4612, 17.4235],
            [78.4622, 17.4280],
            [78.4640, 17.4310],
          ],
        ],
      },
    },
  ],
};

export const HYDERABAD_ARTERIAL_ROADS: FeatureCollection<LineString> = {
  type: 'FeatureCollection',
  features: [
    {
      type: 'Feature',
      properties: { name: 'Tank Bund Road' },
      geometry: {
        type: 'LineString',
        coordinates: [
          [78.4775, 17.4345],
          [78.4798, 17.4260],
          [78.4792, 17.4192],
          [78.4765, 17.4138],
          [78.4750, 17.4102],
        ],
      },
    },
    {
      type: 'Feature',
      properties: { name: 'Necklace Road' },
      geometry: {
        type: 'LineString',
        coordinates: [
          [78.4670, 17.4142],
          [78.4625, 17.4175],
          [78.4606, 17.4235],
          [78.4620, 17.4295],
          [78.4675, 17.4332],
          [78.4768, 17.4328],
        ],
      },
    },
    {
      type: 'Feature',
      properties: { name: 'NTR Marg' },
      geometry: {
        type: 'LineString',
        coordinates: [
          [78.4625, 17.4150],
          [78.4685, 17.4130],
          [78.4745, 17.4130],
          [78.4775, 17.4140],
        ],
      },
    },
    {
      type: 'Feature',
      properties: { name: 'Banjara Hills Rd No. 12' },
      geometry: {
        type: 'LineString',
        coordinates: [
          [78.4625, 17.4150],
          [78.4585, 17.4168],
          [78.4545, 17.4182],
          [78.4502, 17.4195],
        ],
      },
    },
  ],
};

export interface OfflineLandmark {
  name: string;
  role: 'hub' | 'landmark';
  coordinates: [number, number];
}

export const HYDERABAD_LANDMARKS: OfflineLandmark[] = [
  { name: 'TGICCC Banjara Hills', role: 'hub', coordinates: [78.4502, 17.4195] },
  { name: 'Buddha Statue Jetty', role: 'landmark', coordinates: [78.4750, 17.4156] },
  { name: 'NTR Gardens', role: 'landmark', coordinates: [78.4672, 17.4134] },
  { name: 'Secretariat', role: 'landmark', coordinates: [78.4712, 17.4108] },
  { name: 'Lumbini Park', role: 'landmark', coordinates: [78.4738, 17.4126] },
];

export interface CalibratedResponderUnit {
  unit_id: string;
  unit_type: 'FRV' | 'Two-Wheeler';
  coordinates: [number, number];
}

export const CALIBRATED_RESPONDER_UNITS: CalibratedResponderUnit[] = [
  { unit_id: 'FRV-HYD-112-04', unit_type: 'FRV', coordinates: [78.4775, 17.4215] },
  { unit_id: '2W-BLUECOLT-19', unit_type: 'Two-Wheeler', coordinates: [78.4702, 17.4258] },
  { unit_id: '2W-BLUECOLT-27', unit_type: 'Two-Wheeler', coordinates: [78.4648, 17.4162] },
];

export const HYDERABAD_LANDMARKS_GEOJSON: FeatureCollection<Point> = {
  type: 'FeatureCollection',
  features: HYDERABAD_LANDMARKS.map((lm) => ({
    type: 'Feature',
    properties: { name: lm.name, role: lm.role },
    geometry: { type: 'Point', coordinates: lm.coordinates },
  })),
};

function buildTacticalGraticule(): FeatureCollection<LineString> {
  const features: FeatureCollection<LineString>['features'] = [];
  const minLat = 17.405;
  const maxLat = 17.445;
  const minLon = 78.445;
  const maxLon = 78.500;
  const step = 0.005;

  for (let lat = minLat; lat <= maxLat + 1e-9; lat += step) {
    features.push({
      type: 'Feature',
      properties: { kind: 'lat' },
      geometry: {
        type: 'LineString',
        coordinates: [
          [minLon, Number(lat.toFixed(4))],
          [maxLon, Number(lat.toFixed(4))],
        ],
      },
    });
  }

  for (let lon = minLon; lon <= maxLon + 1e-9; lon += step) {
    features.push({
      type: 'Feature',
      properties: { kind: 'lon' },
      geometry: {
        type: 'LineString',
        coordinates: [
          [Number(lon.toFixed(4)), minLat],
          [Number(lon.toFixed(4)), maxLat],
        ],
      },
    });
  }

  return { type: 'FeatureCollection', features };
}

export const TACTICAL_GRATICULE: FeatureCollection<LineString> = buildTacticalGraticule();
