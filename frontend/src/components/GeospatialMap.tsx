import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Map,
  NavigationControl,
  Marker,
  setWorkerUrl,
  type StyleSpecification,
  type GeoJSONSource
} from 'maplibre-gl';
import maplibreWorkerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url';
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
  AlertTriangle,
  LocateFixed,
} from 'lucide-react';
import { CopyableCoords } from './CopyButton';

setWorkerUrl(maplibreWorkerUrl);

const EMPTY_TARGETS: LiveTelemetryFrame['targets'] = [];
const DEFAULT_CENTER: [number, number] = [78.4645, 17.4200];

interface Props {
  currentFrame: LiveTelemetryFrame | null;
}

export const GeospatialMap: React.FC<Props> = ({ currentFrame }) => {
  const mapContainerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<Map | null>(null);
  const droneMarkerRef = useRef<Marker | null>(null);
  const staticMarkersRef = useRef<Marker[]>([]);
  const lastMapUpdateRef = useRef<number>(0);
  const trailingTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const latestFrameRef = useRef<LiveTelemetryFrame | null>(currentFrame);
  const [mapLoaded, setMapLoaded] = useState(false);
  const [mapError, setMapError] = useState<string | null>(null);

  const drone = currentFrame?.drone ?? null;
  const fov = currentFrame?.fov_polygon ?? null;
  const targets = useMemo(() => currentFrame?.targets ?? EMPTY_TARGETS, [currentFrame?.targets]);
  const crowd = currentFrame?.crowd;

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
            'line-opacity': 0.55,
          },
        },
        {
          id: 'hussain-sagar-fill',
          type: 'fill',
          source: 'hussain-sagar-water',
          paint: {
            'fill-color': '#0f2238',
            'fill-opacity': 0.96,
          },
        },
        {
          id: 'hussain-sagar-outline',
          type: 'line',
          source: 'hussain-sagar-water',
          paint: {
            'line-color': '#2563eb',
            'line-width': 1.75,
            'line-opacity': 0.75,
          },
        },
        {
          id: 'hyderabad-arterial-roads-casing',
          type: 'line',
          source: 'hyderabad-roads',
          layout: {
            'line-cap': 'round',
            'line-join': 'round',
          },
          paint: {
            'line-color': '#1e293b',
            'line-width': 4.5,
            'line-opacity': 0.9,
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
            'line-color': '#64748b',
            'line-width': 2.25,
            'line-opacity': 0.95,
          },
        },
      ],
    };

    const initialFrame = latestFrameRef.current;
    const initCenter: [number, number] = initialFrame?.drone
      ? [initialFrame.drone.lon, initialFrame.drone.lat]
      : DEFAULT_CENTER;

    let map: Map;
    try {
      map = new Map({
        container: mapContainerRef.current,
        style: offlineTacticalStyle,
        center: initCenter,
        zoom: 13.2,
        pitch: 28,
        bearing: 0,
        attributionControl: false,
      });
    } catch (err: unknown) {
      const msg = err instanceof Error && err.message
        ? err.message
        : 'WebGL context could not be initialized for offline vector map.';
      queueMicrotask(() => setMapError(msg));
      return;
    }

    mapRef.current = map;
    map.addControl(new NavigationControl({ showCompass: true, showZoom: true }), 'top-right');

    map.on('error', (evt) => {
      const msg = evt?.error?.message;
      if (msg) {
        setMapError(msg);
      }
    });

    map.on('load', () => {
      const frame = latestFrameRef.current;
      const initFov = frame?.fov_polygon ?? null;
      const initTargets = frame?.targets ?? EMPTY_TARGETS;
      const initDrone = frame?.drone ?? null;

      // 1. Cyan FOV Polygon Layer
      map.addSource('fov-source', {
        type: 'geojson',
        data: {
          type: 'FeatureCollection',
          features: initFov ? [initFov] : []
        }
      });

      map.addLayer({
        id: 'fov-fill',
        type: 'fill',
        source: 'fov-source',
        paint: {
          'fill-color': '#06b6d4',
          'fill-opacity': 0.2
        }
      });

      map.addLayer({
        id: 'fov-outline',
        type: 'line',
        source: 'fov-source',
        paint: {
          'line-color': '#22d3ee',
          'line-width': 2.5,
          'line-dasharray': [3, 2]
        }
      });

      // 2. Responding Unit Dispatch Route Layer (Amber/Crimson Halo + Dashed Line)
      map.addSource('dispatch-route-source', {
        type: 'geojson',
        data: {
          type: 'FeatureCollection',
          features: frame?.dispatch_route?.route_feature ? [frame.dispatch_route.route_feature] : []
        }
      });

      map.addLayer({
        id: 'dispatch-route-casing',
        type: 'line',
        source: 'dispatch-route-source',
        layout: {
          'line-cap': 'round',
          'line-join': 'round'
        },
        paint: {
          'line-color': '#f59e0b',
          'line-width': 6,
          'line-opacity': 0.45
        }
      });

      map.addLayer({
        id: 'dispatch-route-line',
        type: 'line',
        source: 'dispatch-route-source',
        layout: {
          'line-cap': 'round',
          'line-join': 'round'
        },
        paint: {
          'line-color': '#ef4444',
          'line-width': 3,
          'line-dasharray': [2.5, 1.5]
        }
      });

      // 3. Targets Source & Layer (rendered above FOV and route lines)
      map.addSource('targets-source', {
        type: 'geojson',
        data: {
          type: 'FeatureCollection',
          features: initTargets
        }
      });

      map.addLayer({
        id: 'targets-circles',
        type: 'circle',
        source: 'targets-source',
        paint: {
          'circle-radius': 6.5,
          'circle-color': '#f97316',
          'circle-stroke-width': 2,
          'circle-stroke-color': '#ffffff'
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
        const lmMarker = new Marker({ element: lmEl, anchor: lm.role === 'hub' ? 'left' : 'center' })
          .setLngLat(lm.coordinates)
          .addTo(map);
        staticMarkersRef.current.push(lmMarker);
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
        const uMarker = new Marker({ element: uEl, anchor: 'center' })
          .setLngLat(unit.coordinates)
          .addTo(map);
        staticMarkersRef.current.push(uMarker);
      });

      // 6. Custom UAV Marker Element (shown once live drone coordinates arrive)
      const el = document.createElement('div');
      el.className = 'drone-marker flex items-center justify-center';
      el.style.width = '36px';
      el.style.height = '36px';
      el.style.display = initDrone ? 'flex' : 'none';
      el.innerHTML = `
        <div style="background: #2563eb; width: 32px; height: 32px; border-radius: 50%; border: 3px solid white; box-shadow: 0 2px 8px rgba(0,0,0,0.45); display: flex; align-items: center; justify-content: center; position: relative;">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" style="transform: rotate(0deg); transition: transform 0.2s;">
            <polygon points="12 2 19 21 12 17 5 21 12 2"></polygon>
          </svg>
        </div>
      `;

      const marker = new Marker({ element: el })
        .setLngLat(initCenter)
        .addTo(map);

      droneMarkerRef.current = marker;
      setMapLoaded(true);
    });

    return () => {
      if (trailingTimerRef.current) {
        clearTimeout(trailingTimerRef.current);
        trailingTimerRef.current = null;
      }
      staticMarkersRef.current.forEach((m) => m.remove());
      staticMarkersRef.current = [];
      droneMarkerRef.current?.remove();
      droneMarkerRef.current = null;
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // 2. Dynamically update layers when telemetry updates (throttled with trailing flush)
  useEffect(() => {
    latestFrameRef.current = currentFrame;
    const map = mapRef.current;
    if (!map || !mapLoaded) return;

    const applyLayerSources = () => {
      const latest = latestFrameRef.current;
      if (!map.isStyleLoaded()) return;

      const latestFov = latest?.fov_polygon ?? null;
      const latestTargets = latest?.targets ?? EMPTY_TARGETS;
      const fovSource = map.getSource('fov-source') as GeoJSONSource | undefined;
      if (fovSource) {
        fovSource.setData({
          type: 'FeatureCollection',
          features: latestFov ? [latestFov] : []
        });
      }

      const targetSource = map.getSource('targets-source') as GeoJSONSource | undefined;
      if (targetSource) {
        targetSource.setData({
          type: 'FeatureCollection',
          features: latestTargets
        });
      }

      const routeSource = map.getSource('dispatch-route-source') as GeoJSONSource | undefined;
      if (routeSource) {
        routeSource.setData({
          type: 'FeatureCollection',
          features: latest?.dispatch_route?.route_feature ? [latest.dispatch_route.route_feature] : []
        });
      }
    };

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

    const now = Date.now();
    const elapsed = now - lastMapUpdateRef.current;
    if (elapsed >= 250) {
      if (trailingTimerRef.current) {
        clearTimeout(trailingTimerRef.current);
        trailingTimerRef.current = null;
      }
      lastMapUpdateRef.current = now;
      applyLayerSources();
    } else if (!trailingTimerRef.current) {
      trailingTimerRef.current = setTimeout(() => {
        trailingTimerRef.current = null;
        lastMapUpdateRef.current = Date.now();
        applyLayerSources();
      }, 250 - elapsed);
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
        center: DEFAULT_CENTER,
        zoom: 13.2,
        bearing: 0,
        speed: 1.2
      });
    }
  };

  const handleCenterTgiccc = () => {
    if (!mapRef.current) return;
    mapRef.current.flyTo({
      center: DEFAULT_CENTER,
      zoom: 13.2,
      bearing: 0,
      speed: 1.2
    });
  };

  return (
    <div className="rounded-lg bg-white border border-slate-700/60 shadow-xs overflow-hidden flex flex-col h-full min-h-[420px]">
      {/* Aligned Pane Header (matches LiveAerialFeed h-11 px-4 border-b border-slate-700/60) */}
      <div
        className={`h-11 px-4 border-b border-slate-700/60 flex items-center justify-between gap-2 text-xs bg-white select-none whitespace-nowrap shrink-0 transition-shadow ${
          currentFrame?.telemetry_status === 'GPS_ANOMALY_HOLD' ? 'urgency-ring-crimson' : ''
        }`}
      >
        <div className="flex items-center gap-1.5 min-w-0">
          <Navigation className="w-4 h-4 text-blue-600 shrink-0" />
          <span className="font-semibold text-slate-800 truncate">MapLibre GL Tactical GIS</span>
          <span className="hidden xl:inline-block px-2 py-0.5 rounded text-[10px] font-medium bg-slate-100 text-slate-700 border border-slate-200">
            Offline Vector · WGS84 Homography
          </span>
          <span className="xl:hidden px-1.5 py-0.5 rounded text-[10px] font-medium bg-slate-100 text-slate-700 border border-slate-200">
            Offline WGS84
          </span>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <CopyableCoords
            lat={drone?.lat}
            lon={drone?.lon}
            className="text-[11px] text-slate-600 justify-end min-w-[172px]"
          />
          <button
            onClick={handleCenterUav}
            className="flex items-center gap-1 px-2 py-1 rounded bg-slate-100 hover:bg-slate-200 text-slate-700 font-medium text-xs border border-slate-200 transition-colors shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
            title={drone ? 'Recenter Map on Active UAV' : 'Recenter Map on TGICCC Sector'}
          >
            <Crosshair className="w-3.5 h-3.5 text-blue-600" />
            <span>{drone ? 'Center UAV' : 'TGICCC'}</span>
          </button>
        </div>
      </div>

      {/* MapLibre Canvas Container — Always rendered offline */}
      <div className="relative flex-1 w-full min-h-[360px] bg-[#0b1220]">
        <div ref={mapContainerRef} className="absolute inset-0 w-full h-full" />

        {mapError && (
          <div className="absolute inset-0 z-20 flex flex-col items-center justify-center bg-slate-900/95 text-slate-200 p-4 text-center gap-2">
            <AlertTriangle className="w-6 h-6 text-amber-400" />
            <div className="text-xs font-semibold">Offline Vector Renderer Fallback</div>
            <div className="text-[11px] text-slate-400 max-w-sm">{mapError}</div>
          </div>
        )}

        {/* Top-left non-blocking GPS status & active dispatch route pills */}
        {(!drone || currentFrame?.dispatch_route) && !mapError && (
          <div className="absolute top-2.5 left-2.5 z-10 flex flex-col items-start gap-1.5 pointer-events-none select-none">
            {!drone && (
              <div className="px-2.5 py-1 rounded-md bg-slate-950/80 border border-sky-500/40 text-sky-200 text-[11px] font-medium shadow-md backdrop-blur-sm">
                Awaiting UAV GPS Sync — Click Handover or Send Telemetry
              </div>
            )}

            {currentFrame?.dispatch_route && (
              <div className="px-2.5 py-1 rounded-md bg-slate-950/80 border border-amber-500/40 text-slate-100 text-[11px] shadow-md backdrop-blur-sm font-mono tabular-nums">
                Dispatch <strong>{currentFrame.dispatch_route.assigned_unit}</strong> ·{' '}
                <span className="inline-block min-w-[52px] text-right font-mono tabular-nums text-emerald-300">
                  {currentFrame.dispatch_route.distance_m.toFixed(1)}m
                </span>{' '}
                · ETA{' '}
                <span className="inline-block min-w-[38px] text-right font-mono tabular-nums text-sky-300">
                  {currentFrame.dispatch_route.eta_sec.toFixed(1)}s
                </span>
              </div>
            )}
          </div>
        )}

        {/* Bottom-Left Compact Recenter Controls & Tiny Map Legend */}
        <div className="absolute bottom-2.5 left-2.5 z-10 flex flex-col items-start gap-1.5 w-[228px] max-w-[calc(100%-20px)]">
          <div className="flex items-center gap-1 flex-wrap">
            <button
              type="button"
              onClick={handleCenterUav}
              aria-label="Recenter on TGICCC / Active UAV"
              title={drone ? 'Recenter on Active UAV (or TGICCC hub when idle)' : 'Recenter on TGICCC Banjara Hills & Sector'}
              className="flex items-center gap-1.5 px-2 py-1 rounded-md bg-slate-950/85 hover:bg-slate-900 backdrop-blur-sm border border-cyan-500/40 text-slate-100 text-[10px] font-medium shadow-md transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
            >
              <LocateFixed className="w-3 h-3 text-cyan-400 shrink-0" />
              <span>{drone ? 'Recenter: Active UAV' : 'Recenter: TGICCC'}</span>
            </button>
            {drone && (
              <button
                type="button"
                onClick={handleCenterTgiccc}
                aria-label="Recenter on TGICCC Hub"
                title="Recenter map overview on TGICCC Banjara Hills"
                className="px-2 py-1 rounded-md bg-slate-950/80 hover:bg-slate-900 backdrop-blur-sm border border-slate-700/80 text-slate-300 hover:text-white text-[10px] font-medium shadow-md transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
              >
                TGICCC
              </button>
            )}
          </div>

          <div className="w-full bg-slate-950/80 backdrop-blur-sm px-2.5 py-2 rounded-md border border-slate-700/70 shadow-md text-[10px] select-none text-slate-200">
            <div className="font-semibold uppercase tracking-wider text-slate-400 text-[9px] mb-1.5 flex items-center justify-between">
              <span>Map Legend</span>
              <span className="font-mono tabular-nums text-slate-500">
                Alt {drone?.alt_m?.toFixed(0) ?? '—'}m
              </span>
            </div>
            <div className="space-y-1 text-[10px] text-slate-200">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5 min-w-0">
                  <span className="w-3 h-2.5 rounded-[2px] border border-dashed border-cyan-400 bg-cyan-500/25 shrink-0" />
                  <span className="truncate">UAV FOV</span>
                </div>
                <span className="font-mono tabular-nums text-cyan-300 min-w-[46px] text-right">
                  {fov?.properties?.ground_area_m2 ?? '—'}m²
                </span>
              </div>
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5 min-w-0">
                  <span className="w-2.5 h-2.5 rounded-full bg-orange-500 border border-white shrink-0" />
                  <span className="truncate">Tracked Targets</span>
                </div>
                <span className="font-mono tabular-nums text-orange-300 min-w-[24px] text-right">
                  {targets.length}
                </span>
              </div>
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5 min-w-0">
                  <span className="inline-flex items-center gap-0.5 shrink-0">
                    <span className="w-2 h-2 rounded-[2px] bg-emerald-500 border border-emerald-300" />
                    <span className="w-2 h-2 rounded-[2px] bg-amber-400 border border-amber-200" />
                  </span>
                  <span className="truncate">Dial-112 FRV/2W Units</span>
                </div>
                <span className="font-mono tabular-nums text-emerald-300 min-w-[24px] text-right">
                  {CALIBRATED_RESPONDER_UNITS.length}
                </span>
              </div>
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5 min-w-0">
                  <span className="w-3.5 h-0.5 rounded-full bg-red-500 ring-2 ring-amber-500/50 shrink-0" />
                  <span className="truncate">Dispatch Route</span>
                </div>
                <span className={`font-mono tabular-nums min-w-[42px] text-right ${
                  currentFrame?.dispatch_route ? 'text-amber-300' : 'text-slate-500'
                }`}>
                  {currentFrame?.dispatch_route ? `${currentFrame.dispatch_route.distance_m.toFixed(0)}m` : 'Idle'}
                </span>
              </div>
            </div>
          </div>
        </div>

      </div>
    </div>
  );
};
