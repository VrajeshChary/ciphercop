# GarudaSense — Tactical UI Design System

**Theme:** Cobalt Light Console (`color-scheme: light`)  
**Target Viewports:** `1280×720` (Patrol Laptop) & `1920×1080` (TGICCC Command Wall)  
**Offline Guarantee:** Zero external font/CDN/tile dependencies; system font stack + bundled `lucide-react` & `maplibre-gl` CSS.

---

## 1. Design Tokens (`frontend/src/index.css`)

| Token | Value | Usage |
|---|---|---|
| `--color-paper` | `#ffffff` | Primary card and header surfaces |
| `--color-paper-2` | `#f8fafc` | Application canvas background |
| `--color-paper-3` | `#f1f5f9` | Secondary inset panels & empty-state cards |
| `--color-ink` | `#0f172a` | Primary headings and metric values |
| `--color-muted` | `#64748b` | Secondary labels and metadata |
| `--color-rule` | `#e2e8f0` | Standard `1px` hairline borders |
| `--color-accent` | `#2563eb` | Primary tactical actions (`Seal`, active tabs) |
| `--color-ok` / `--color-emerald` | `#059669` (`#ecfdf5` bg) | Normal crowd state, `OFFICER_CONFIRMED`, `VERIFIED_INTACT` |
| `--color-amber` | `#d97706` (`#fffbeb` bg) | `AMBER_CONGESTION`, `Low-Light`, `4G Low-BW`, `Seen Nx` |
| `--color-bad` / `--color-crimson` | `#dc2626` (`#fef2f2` bg) | `RED_CRUSH_WARNING`, `GPS_ANOMALY_HOLD`, `TAMPERING_DETECTED`, DPDP Purge |

### Typography & Numeric Stability
- **UI Body:** `var(--font-display)` (`-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`)
- **Tabular Telemetry (`.measured`):** `font-variant-numeric: tabular-nums slashed-zero` — applied to all live `FPS`, `kB/s`, `RAM frames/450`, GPS coordinates, SHA-256 digests, and crowd density readouts so numbers never jitter horizontally.

---

## 2. 3-Zone TGICCC Command Layout (`App.tsx`)

1. **Zone 1 — Slim 3-Cluster Top Command Bar (`TopCommandBar.tsx`)**:
   - **Left (Mission & Source):** GarudaSense badge, mission ID, video selector, `Upload MP4`, and conditional `GPS_ANOMALY_HOLD` warning pill.
   - **Center (Live Tactical Toggles):** `Flow (F)`, `Geofence (G)`, `4G Low-BW (L)`, and `Vision Mode (V)` (`RGB` / `CLAHE` / `Thermal`).
   - **Right (Telemetry & Ops):** Monospace `FPS | kB/s | RAM` strip, `Metrics (M)`, `Reset (R)`, `?` shortcut popover, and `Seal`.
2. **Zone 2 — Balanced 50/50 Main Viewport (`grid-cols-1 lg:grid-cols-2 gap-3`)**:
   - **Left (`LiveAerialFeed.tsx`):** Processed `854×480` video viewport, flight telemetry strip, and unified **Explainable AI Strip** (Quality Gate `Pitch` / `Face px` / `Modality`, Predictive Crush ETA badge, Recharts density sparkline, and 3-column crowd metrics).
   - **Right (`GeospatialMap.tsx`):** Offline MapLibre GL radar (`min-h-[400px]`) rendering UAV marker, FOV homography polygon, projected targets, and Dial-112 `dispatch-route-line`.
3. **Zone 3 — Structured Tabbed Command Dock (`ForensicsDrawer.tsx`)**:
   - **HITL Alerts (`count`)**, **Watchlist & Handover (`count`)**, and **BSA-2023 Vault & DPDP (`count`)**, each with accessible icon+text status badges and clean empty-state cards after `Reset Demo`.

---

## 3. Accessibility & Colorblind-Safe Rules
- Every status badge pairs color with an explicit icon (`CheckCircle2`, `AlertTriangle`, `ShieldAlert`, `XCircle`) and text label.
- Every icon-only button (`?`, modal close `X`) provides both `aria-label` and `title`.
- Keyboard shortcuts (`F`, `G`, `L`, `V`, `R`, `M`) automatically ignore events when focus is inside `<input>`, `<textarea>`, `<select>`, or `contentEditable` elements.
