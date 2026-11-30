import type { FeatureCollection, Point } from 'geojson';

export interface OfflineLandmark {
  name: string;
  role: 'hub' | 'landmark';
  coordinates: [number, number];
}

export const HYDERABAD_LANDMARKS: OfflineLandmark[] = [
  { name: 'TGICCC Banjara Hills', role: 'hub', coordinates: [78.4426, 17.4126] },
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
  { unit_id: 'FRV-HYD-112-04', unit_type: 'FRV', coordinates: [78.4858, 17.4239] },
  { unit_id: '2W-BLUECOLT-19', unit_type: 'Two-Wheeler', coordinates: [78.4633, 17.4266] },
  { unit_id: '2W-BLUECOLT-27', unit_type: 'Two-Wheeler', coordinates: [78.4718, 17.4112] },
];

export const HYDERABAD_LANDMARKS_GEOJSON: FeatureCollection<Point> = {
  type: 'FeatureCollection',
  features: HYDERABAD_LANDMARKS.map((lm) => ({
    type: 'Feature',
    properties: { name: lm.name, role: lm.role },
    geometry: { type: 'Point', coordinates: lm.coordinates },
  })),
};
