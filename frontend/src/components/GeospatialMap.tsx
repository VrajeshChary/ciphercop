import React, { useEffect, useRef, useState } from 'react';
import {
  Map,
  NavigationControl,
  Marker,
  setWorkerUrl,
  type StyleSpecification,
  type GeoJSONSource
} from 'maplibre-gl';
import maplibreWorkerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url';
import 'maplibre-gl/dist/maplibre-gl.css';

setWorkerUrl(maplibreWorkerUrl);
import type { LiveTelemetryFrame } from '../types';
import {
  CALIBRATED_RESPONDER_UNITS,
  HUSSAIN_SAGAR_WATER,
  HYDERABAD_ARTERIAL_ROADS,
  HYDERABAD_LANDMARKS,
  TACTICAL_GRATICULE,
} from '../data/hyderabad_offline_basemap';
import {
  Navigation,
  Crosshair,
} from 'lucide-react';

interface Props {
  currentFrame: LiveTelemetryFrame | null;
}

export const GeospatialMap: React.FC<Props> = ({ currentFrame }) => {
  const mapContainerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<Map | null>(null);
  const droneMarkerRef = useRef<Marker | null>(null);
  const lastMapUpdateRef = useRef<number>(0);
  const [mapLoaded, setMapLoaded] = useState(false);

  const drone = currentFrame?.drone ?? null;
  const fov = currentFrame?.fov_polygon ?? null;
  const targets = currentFrame?.targets || [];
  const crowd = currentFrame?.crowd;

  const defaultCenter: [number, number] = [
    drone?.lon ?? 78.4710,
    drone?.lat ?? 17.4215
  ];

  // 1. Initialize 100% Offline MapLibre GL Vector Map (Zero external tile/glyph requests)
  useEffect(() => {
    if (!mapContainerRef.current || mapRef.current) return;

    const offlineTacticalStyle: StyleSpecification = {
      version: 8,
      sources: {
        'tactical-graticule': {
          type: 'geojson',
          data: TACTICAL_GRATICULE,
        },
        'hussain-sagar-water': {
          type: 'geojson',
          data: HUSSAIN_SAGAR_WATER,
        },
        'hyderabad-roads': {
          type: 'geojson',
          data: HYDERABAD_ARTERIAL_ROADS,
        },
      },
      layers: [
        {
          id: 'offline-tactical-bg',
          type: 'background',
          paint: {
            'background-color': '#0b1220',
          },
        },
        {
          id: 'tactical-graticule-lines',
          type: 'line',
          source: 'tactical-graticule',
          paint: {
            'line-color': '#1e293b',
            'line-width': 0.8,
            'line-opacity': 0.65,
          },
        },
        {
          id: 'hussain-sagar-fill',
          type: 'fill',
          source: 'hussain-sagar-water',
          paint: {
            'fill-color': '#0f2238',
            'fill-opacity': 0.95,
          },
        },
        {
          id: 'hussain-sagar-outline',
          type: 'line',
          source: 'hussain-sagar-water',
          paint: {
            'line-color': '#1e40af',
            'line-width': 1.5,
            'line-opacity': 0.7,
          },
        },
        {
          id: 'hyderabad-arterial-roads',
          type: 'line',
          source: 'hyderabad-roads',
          layout: {
            'line-cap': 'round',
            'line-join': 'round',
          },
          paint: {
            'line-color': '#334155',
            'line-width': 2.5,
            'line-opacity': 0.95,
          },
        },
      ],
    };

    const map = new Map({
      container: mapContainerRef.current,
      style: offlineTacticalStyle,
      center: defaultCenter,
      zoom: 14.1,
      pitch: 28,
      bearing: 0,
      attributionControl: false,
    });

    map.addControl(new NavigationControl({ showCompass: true, showZoom: true }), 'top-right');

    map.on('load', () => {
      // 1. FOV Polygon Layer
      map.addSource('fov-source', {
        type: 'geojson',
        data: {
          type: 'FeatureCollection',
          features: fov ? [fov] : []
        }
      });

      map.addLayer({
        id: 'fov-fill',
        type: 'fill',
        source: 'fov-source',
        paint: {
          'fill-color': '#3b82f6',
          'fill-opacity': 0.22
        }
      });

      map.addLayer({
        id: 'fov-outline',
        type: 'line',
        source: 'fov-source',
        paint: {
          'line-color': '#60a5fa',
          'line-width': 2.5,
          'line-dasharray': [3, 2]
        }
      });

      // 2. Targets Source & Layer
      map.addSource('targets-source', {
        type: 'geojson',
        data: {
          type: 'FeatureCollection',
          features: targets
        }
      });

      map.addLayer({
        id: 'targets-circles',
        type: 'circle',
        source: 'targets-source',
        paint: {
          'circle-radius': 7,
          'circle-color': '#f97316',
          'circle-stroke-width': 2,
          'circle-stroke-color': '#ffffff'
        }
      });

      // 3. Responding Unit Dispatch Route Layer
      map.addSource('dispatch-route-source', {
        type: 'geojson',
        data: {
          type: 'FeatureCollection',
          features: currentFrame?.dispatch_route?.route_feature ? [currentFrame.dispatch_route.route_feature] : []
        }
      });

      map.addLayer({
        id: 'dispatch-route-line',
        type: 'line',
        source: 'dispatch-route-source',
        paint: {
          'line-color': '#ef4444',
          'line-width': 3,
          'line-dasharray': [2, 1.5]
        }
      });

      // 4. Offline Hyderabad Landmarks & TGICCC Command Hub Markers
      HYDERABAD_LANDMARKS.forEach((lm) => {
        const lmEl = document.createElement('div');
        lmEl.className = 'pointer-events-none select-none';
        if (lm.role === 'hub') {
          lmEl.innerHTML = `
            <div style="display:flex;align-items:center;gap:4px;background:rgba(15,23,42,0.9);border:1px solid #38bdf8;color:#e0f2fe;padding:2px 6px;border-radius:4px;font-size:10px;font-weight:700;white-space:nowrap;box-shadow:0 2px 6px rgba(0,0,0,0.5);">
              <span style="width:7px;height:7px;border-radius:50%;background:#38bdf8;display:inline-block;"></span>
              ${lm.name}
            </div>
          `;
        } else {
          lmEl.innerHTML = `
            <div style="display:flex;align-items:center;gap:4px;background:rgba(15,23,42,0.75);border:1px solid #334155;color:#94a3b8;padding:1px 5px;border-radius:3px;font-size:9px;font-weight:500;white-space:nowrap;">
              <span style="width:5px;height:5px;border-radius:50%;background:#64748b;display:inline-block;"></span>
              ${lm.name}
            </div>
          `;
        }
        new Marker({ element: lmEl, anchor: 'center' })
          .setLngLat(lm.coordinates)
          .addTo(map);
      });

      // 5. Calibrated Dial-112 Responder Units (Always visible on startup)
      CALIBRATED_RESPONDER_UNITS.forEach((unit) => {
        const uEl = document.createElement('div');
        uEl.className = 'pointer-events-none select-none';
        const isFrv = unit.unit_type === 'FRV';
        const badgeColor = isFrv ? '#10b981' : '#eab308';
        uEl.innerHTML = `
          <div style="display:flex;align-items:center;gap:4px;background:rgba(11,18,32,0.92);border:1px solid ${badgeColor};color:#f8fafc;padding:2px 6px;border-radius:4px;font-size:10px;font-weight:600;white-space:nowrap;box-shadow:0 2px 6px rgba(0,0,0,0.45);">
            <span style="width:7px;height:7px;border-radius:2px;background:${badgeColor};display:inline-block;"></span>
            ${unit.unit_id}
          </div>
        `;
        new Marker({ element: uEl, anchor: 'center' })
          .setLngLat(unit.coordinates)
          .addTo(map);
      });

      // 6. Custom UAV Marker Element (shown once live drone coordinates arrive)
      const el = document.createElement('div');
      el.className = 'drone-marker flex items-center justify-center';
      el.style.width = '36px';
      el.style.height = '36px';
      el.style.display = drone ? 'flex' : 'none';
      el.innerHTML = `
        <div style="background: #2563eb; width: 32px; height: 32px; border-radius: 50%; border: 3px solid white; box-shadow: 0 2px 8px rgba(0,0,0,0.45); display: flex; align-items: center; justify-content: center; position: relative;">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" style="transform: rotate(0deg); transition: transform 0.2s;">
            <polygon points="12 2 19 21 12 17 5 21 12 2"></polygon>
          </svg>
        </div>
      `;

      const marker = new Marker({ element: el })
        .setLngLat(defaultCenter)
        .addTo(map);

      droneMarkerRef.current = marker;
      mapRef.current = map;
      setMapLoaded(true);
    });

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // 2. Dynamically update layers when telemetry updates
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoaded) return;

    // Smoothly update UAV marker position, visibility, and heading at full frame rate
    if (droneMarkerRef.current) {
      const markerEl = droneMarkerRef.current.getElement();
      if (drone && typeof drone.lon === 'number' && typeof drone.lat === 'number') {
        markerEl.style.display = 'flex';
        droneMarkerRef.current.setLngLat([drone.lon, drone.lat]);
        const svg = markerEl.querySelector('svg');
        if (svg) {
          svg.style.transform = `rotate(${drone.yaw_deg || 0}deg)`;
        }
      } else {
        markerEl.style.display = 'none';
      }
    }

    if (!map.isStyleLoaded()) return;

    // Throttle WebGL polygon source re-tessellation to ~4 Hz to eliminate polygon flickering
    const now = Date.now();
    if (now - lastMapUpdateRef.current < 250) {
      return;
    }
    lastMapUpdateRef.current = now;

    // Update FOV polygon
    const fovSource = map.getSource('fov-source') as GeoJSONSource;
    if (fovSource) {
      fovSource.setData({
        type: 'FeatureCollection',
        features: fov ? [fov] : []
      });
    }

    // Update Targets points
    const targetSource = map.getSource('targets-source') as GeoJSONSource;
    if (targetSource) {
      targetSource.setData({
        type: 'FeatureCollection',
        features: targets
      });
    }

    // Update Responding Unit Dispatch Route
    const routeSource = map.getSource('dispatch-route-source') as GeoJSONSource;
    if (routeSource) {
      routeSource.setData({
        type: 'FeatureCollection',
        features: currentFrame?.dispatch_route?.route_feature ? [currentFrame.dispatch_route.route_feature] : []
      });
    }

  }, [currentFrame, mapLoaded, fov, targets, drone, crowd]);

  const handleCenterUav = () => {
    if (!mapRef.current) return;
    if (drone) {
      mapRef.current.flyTo({
        center: [drone.lon, drone.lat],
        zoom: 16.0,
        bearing: drone.yaw_deg ?? 0,
        speed: 1.2
      });
    } else {
      mapRef.current.flyTo({
        center: [78.4710, 17.4215],
        zoom: 14.1,
        bearing: 0,
        speed: 1.2
      });
    }
  };

  return (
    <div className="card-panel overflow-hidden flex flex-col h-full min-h-[400px]">
      {/* Top Map Header */}
      <div className="px-4 py-2.5 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3 text-xs bg-white select-none">
        <div className="flex items-center gap-2">
          <Navigation className="w-4 h-4 text-blue-600" />
          <span className="font-semibold text-slate-800">MapLibre GL Tactical GIS Radar</span>
          <span className="px-2 py-0.5 rounded text-[11px] font-medium bg-slate-100 text-slate-700 border border-slate-200">
            Offline Vector · WGS84 Homography
          </span>
        </div>

        <div className="flex items-center gap-3">
          <div className="text-[11px] text-slate-600 measured">
            {drone?.lat?.toFixed(5) ?? '—'}° N, {drone?.lon?.toFixed(5) ?? '—'}° E
          </div>
          <button
            onClick={handleCenterUav}
            className="flex items-center gap-1 px-2.5 py-1 rounded bg-slate-100 hover:bg-slate-200 text-slate-700 font-medium text-xs border border-slate-200 transition-colors"
            title="Recenter Map on UAV"
          >
            <Crosshair className="w-3.5 h-3.5 text-blue-600" />
            <span>Center UAV</span>
          </button>
        </div>
      </div>

      {/* MapLibre Canvas Container — Always rendered offline */}
      <div className="relative flex-1 w-full min-h-[340px] bg-[#0b1220]">
        <div ref={mapContainerRef} className="absolute inset-0 w-full h-full" />

        {/* Non-blocking corner badge when UAV GPS telemetry has not arrived yet */}
        {!drone && (
          <div className="absolute top-3 left-3 z-10 px-3 py-1.5 rounded-md bg-slate-900/90 border border-sky-500/40 text-sky-200 text-[11px] font-medium shadow-md backdrop-blur-xs select-none">
            Awaiting UAV GPS Sync — Click Handover or Send Telemetry
          </div>
        )}

        {/* Tactical Legend Floating Card */}
        <div className="absolute bottom-4 left-4 z-10 bg-slate-900/90 backdrop-blur-xs p-3 rounded-lg border border-slate-700 shadow-sm text-xs select-none max-w-xs text-slate-200">
          <div className="font-semibold text-white mb-2 flex items-center justify-between">
            <span>Tactical Map Legend</span>
          </div>
          <div className="space-y-1.5 text-[11px] text-slate-300">
            <div className="flex items-center gap-2">
              <span className="w-3 h-3 rounded-xs border-2 border-blue-400 bg-blue-500/30" />
              <span>Camera FOV Homography ({fov?.properties?.ground_area_m2 ?? '—'} m²)</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="w-3 h-3 rounded-full bg-blue-600 border border-white" />
              <span>Airborne UAV Apex (Alt: {drone?.alt_m?.toFixed(1) ?? '—'}m)</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="w-3 h-3 rounded-xs bg-emerald-500 border border-emerald-300" />
              <span>Dial-112 FRV / BlueColt Units (3 Ready)</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="w-3 h-3 rounded-full bg-orange-500 border border-white" />
              <span>Projected markers</span>
            </div>
          </div>
        </div>

      </div>
    </div>
  );
};
