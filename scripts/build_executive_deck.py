"""Rebuild deliverables/GarudaSense_CipherCop2026_Hacksmiths_United.pptx with 300 DPI tactical visuals."""

from pathlib import Path
from typing import List, Tuple

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
CHARTS = ROOT / "deliverables" / "charts"
OUT_PPTX = ROOT / "deliverables" / "GarudaSense_CipherCop2026_Hacksmiths_United.pptx"

BG = RGBColor(0x0B, 0x12, 0x20)
CARD = RGBColor(0x11, 0x1C, 0x33)
CARD_ALT = RGBColor(0x16, 0x24, 0x40)
BORDER = RGBColor(0x1E, 0x29, 0x3B)
TEXT = RGBColor(0xF8, 0xFA, 0xFC)
MUTED = RGBColor(0x94, 0xA3, 0xB8)
CYAN = RGBColor(0x38, 0xBD, 0xF8)
TEAL = RGBColor(0x2D, 0xD4, 0xBF)
AMBER = RGBColor(0xFB, 0xBF, 0x24)
CRIMSON = RGBColor(0xF8, 0x71, 0x71)


def _set_bg(slide) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = BG


def _add_rect(slide, left: float, top: float, width: float, height: float, fill_color: RGBColor = CARD, border_color: RGBColor = BORDER, radius: bool = True):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(shape_type, Inches(left), Inches(top), Inches(width), Inches(height))
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill_color
    shp.line.color.rgb = border_color
    shp.line.width = Pt(1.2)
    return shp


def _add_text(slide, left: float, top: float, width: float, height: float, text: str, size: int = 14, bold: bool = False, color: RGBColor = TEXT, align=PP_ALIGN.LEFT):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.06)
    tf.margin_right = Inches(0.06)
    tf.margin_top = Inches(0.04)
    tf.margin_bottom = Inches(0.04)
    p = tf.paragraphs[0]
    p.text = text
    p.alignment = align
    p.font.name = "Segoe UI"
    p.font.size = Pt(size)
    p.font.bold = bold
    p.font.color.rgb = color
    return tb


def _add_bullets(slide, left: float, top: float, width: float, height: float, items: List[Tuple[str, str]], size: int = 13, accent: RGBColor = CYAN):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.08)
    tf.margin_right = Inches(0.08)
    tf.margin_top = Inches(0.04)
    tf.margin_bottom = Inches(0.04)
    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(8)
        r1 = p.add_run()
        r1.text = f"▸ {lead}: "
        r1.font.name = "Segoe UI"
        r1.font.size = Pt(size)
        r1.font.bold = True
        r1.font.color.rgb = accent

        r2 = p.add_run()
        r2.text = body
        r2.font.name = "Segoe UI"
        r2.font.size = Pt(size)
        r2.font.bold = False
        r2.font.color.rgb = TEXT


def _add_header(slide, kicker: str, title: str, slide_num: int) -> None:
    _set_bg(slide)
    _add_rect(slide, 0.5, 0.32, 0.08, 0.72, fill_color=CYAN, border_color=CYAN, radius=False)
    _add_text(slide, 0.70, 0.28, 9.5, 0.28, kicker.upper(), size=10, bold=True, color=CYAN)
    _add_text(slide, 0.70, 0.54, 11.4, 0.48, title, size=23, bold=True, color=TEXT)
    _add_text(slide, 11.8, 0.34, 1.0, 0.3, f"{slide_num:02d} / 10", size=10, bold=True, color=MUTED, align=PP_ALIGN.RIGHT)
    _add_rect(slide, 0.5, 1.12, 12.33, 0.02, fill_color=BORDER, border_color=BORDER, radius=False)
    _add_text(slide, 0.5, 7.12, 12.33, 0.26, "GarudaSense · CipherCop 2026 Track 1 (TGICCC / Hyderabad City Police) · Team Hacksmiths United · 100% Offline-Safe", size=9, color=MUTED)


def _add_kpi_card(slide, left: float, top: float, width: float, height: float, value: str, label: str, accent: RGBColor):
    _add_rect(slide, left, top, width, height, fill_color=CARD, border_color=accent)
    _add_text(slide, left + 0.14, top + 0.14, width - 0.28, 0.48, value, size=24, bold=True, color=accent)
    _add_text(slide, left + 0.14, top + 0.68, width - 0.28, 0.42, label, size=11, bold=False, color=MUTED)


def build_deck() -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # SLIDE 1: Title
    s1 = prs.slides.add_slide(blank)
    _set_bg(s1)
    _add_rect(s1, 0.65, 0.65, 3.8, 0.36, fill_color=CARD_ALT, border_color=CYAN)
    _add_text(s1, 0.75, 0.68, 3.6, 0.30, "CIPHERCOP 2026 · TRACK 1 (TGICCC)", size=11, bold=True, color=CYAN, align=PP_ALIGN.CENTER)
    _add_text(s1, 0.65, 1.35, 12.0, 1.1, "GarudaSense", size=50, bold=True, color=TEXT)
    _add_text(s1, 0.65, 2.38, 11.8, 0.75, "Edge-Native Aerial Intelligence, Crowd Fluid Dynamics & BSA-2023 Forensic Command Gateway", size=21, bold=False, color=CYAN)
    _add_text(s1, 0.65, 3.25, 11.8, 0.45, "Team Hacksmiths United  |  Built for Hyderabad City Police & Telangana Integrated Command & Control Centre", size=14, color=MUTED)

    kpis = [
        ("17.92 FPS", "CPU Throughput w/ Optical Flow (uav0000086)", CYAN),
        ("< 6 kB/s", "4G Low-BW Mode (4.16–6.00 kB/s, -99.5%)", TEAL),
        ("51 / 51", "Pytest + 10/10 Full-Stack + 4/4 Video Replays", AMBER),
        ("100% Offline", "Zero External APIs · BSA-2023 Sec 63(4) Ready", CRIMSON),
    ]
    for i, (val, lbl, col) in enumerate(kpis):
        _add_kpi_card(s1, 0.65 + i * 3.05, 4.35, 2.88, 1.35, val, lbl, col)
    _add_text(s1, 0.65, 6.75, 12.0, 0.35, "BPR&D · IIIT Hyderabad · ISB Defense & Public Safety Showcase", size=11, color=MUTED)

    # SLIDE 2: Problem & Operational Gap
    s2 = prs.slides.add_slide(blank)
    _add_header(s2, "01 · Problem Statement", "Why Standard Drone Feeds Fail Police Command Centers", 2)
    cards2 = [
        ("Biometric Hallucination", CRIMSON, [
            ("Sub-40px Aerial Crops", "90.99% of high-altitude VisDrone crops (uav0000339) are <40×40 px — running FRT on them creates false positives."),
            ("Steep Gimbal & Blur", "Nadir pitch >45° or motion blur destroys facial geometry; operators need an honest Quality Gate + HSV Re-ID fallback."),
        ]),
        ("Reactive Crowd Monitoring", AMBER, [
            ("No Crush Physics", "Raw bounding boxes miss directional turbulence and rising density gradients before stampedes occur."),
            ("Unverified Telemetry", "GPS spoofing or telemetry jumps (>45 m/s) can corrupt command maps without kinematic validation."),
        ]),
        ("4G Congestion & Court Risk", CYAN, [
            ("1.3 MB/s Video Bottleneck", "Full HD aerial streams collapse on congested 4G event networks; TGICCC needs <10 kB/s telemetry survival."),
            ("Inadmissible Clips", "Unsealed MP4s without SHA-256 Merkle roots and BSA-2023 Sec 63(4) certificates fail judicial scrutiny."),
        ]),
    ]
    for idx, (title, col, bullets) in enumerate(cards2):
        left = 0.55 + idx * 4.15
        _add_rect(s2, left, 1.45, 3.95, 5.25, fill_color=CARD, border_color=col)
        _add_text(s2, left + 0.18, 1.65, 3.6, 0.42, title, size=16, bold=True, color=col)
        _add_bullets(s2, left + 0.14, 2.22, 3.66, 4.3, bullets, size=13, accent=col)

    # SLIDE 3: Architecture Diagram
    s3 = prs.slides.add_slide(blank)
    _add_header(s3, "02 · System Architecture", "Modular 4-Tier Edge-to-TGICCC Command Architecture", 3)
    s3.shapes.add_picture(str(CHARTS / "diagram_architecture.png"), Inches(0.55), Inches(1.30), width=Inches(12.23))
    _add_rect(s3, 0.55, 6.32, 12.23, 0.62, fill_color=CARD, border_color=CYAN)
    _add_text(s3, 0.72, 6.42, 11.9, 0.42, "Key Hardening: Modular FastAPI routers (auth, missions, forensics, media) · SQLite persistence (garudasense.db) · Magic-byte upload validation · Live Webcam/RTSP 3s timeout fallback", size=12, bold=True, color=CYAN)

    # SLIDE 4: Core AI - Quality-Gated Re-ID & Vision Modes
    s4 = prs.slides.add_slide(blank)
    _add_header(s4, "03 · Core AI Pipeline", "Quality-Gated Aerial Re-ID, Cross-Drone Handover & Night Vision", 4)
    _add_rect(s4, 0.55, 1.40, 6.0, 5.4, fill_color=CARD, border_color=CYAN)
    _add_text(s4, 0.75, 1.60, 5.6, 0.4, "Honest Quality Gate + HSV Appearance Re-ID", size=16, bold=True, color=CYAN)
    _add_bullets(s4, 0.72, 2.15, 5.65, 4.4, [
        ("3-Point Biometric Gate", "Blocks FRT when crop <40×40 px, Laplacian blur <65.0, or gimbal pitch >45°."),
        ("Measured Suppression", "Suppresses 63.48% (uav0000086) to 90.99% (uav0000339) of unviable crops from FRT."),
        ("HSV Torso Re-ID (CPU)", "Deterministic 16×8 upper/lower HSV torso matching runs at 14–18 FPS on CPU without facial hallucination."),
        ("Cross-Drone Handover", "1-click Handover to UAV-02 transfers target appearance signature across camera sectors."),
    ], size=13, accent=CYAN)

    _add_rect(s4, 6.78, 1.40, 6.0, 5.4, fill_color=CARD, border_color=TEAL)
    _add_text(s4, 6.98, 1.60, 5.6, 0.4, "Night Operations & Privacy-By-Design", size=16, bold=True, color=TEAL)
    _add_bullets(s4, 6.95, 2.15, 5.65, 4.4, [
        ("Auto Low-Light Detection", "Computes mean frame luma (<75) and surfaces a live Low-Light tactical badge."),
        ("Night CLAHE & Thermal LUT", "1-click (or V hotkey) cycles RGB -> Night CLAHE enhancement -> Inferno Thermal LUT."),
        ("By-Default Bystander Blur", "Non-watchlist pedestrians are Gaussian-blurred in RAM before leaving the edge node."),
        ("DPDP Data Minimization", "1-click Purge Unsealed PII wipes volatile frames & unconfirmed alerts while keeping court seals."),
    ], size=13, accent=TEAL)

    # SLIDE 5: Crowd Physics, Geofence & Spoof Guard
    s5 = prs.slides.add_slide(blank)
    _add_header(s5, "04 · Tactical Physics & Resilience", "Predictive Crowd-Crush ETA, Geofence Dwell & GPS Spoof Guard", 5)
    cards5 = [
        ("Farneback Crowd Fluid Dynamics", CYAN, [
            ("3rd-Frame Flow Caching", "Computes dense optical-flow vectors on 320×180 luma every 3rd frame to keep CPU >=14 FPS."),
            ("Predictive Crush ETA", "Tracks d(density)/dt over a 30-frame window to forecast time-to-critical-threshold (4.0 p/m²)."),
            ("10s Alert Deduplication", "Merges repeated crowd/geofence triggers within 10s to eliminate operator alert fatigue."),
        ]),
        ("Geofence & Spoof Protection", AMBER, [
            ("Restricted-Zone Geofence", "Monitors trajectory trails inside polygon zones and triggers dwell-time breach alerts."),
            ("GPS Spoofing Kinematic Guard", "Detects physically impossible UAV jumps (>45 m/s) and locks map state in GPS_ANOMALY_HOLD."),
            ("Live Camera / RTSP Ready", "Supports webcam:0 and rtsp:// streams with a 3-second timeout and automatic clip fallback."),
        ]),
    ]
    for idx, (title, col, bullets) in enumerate(cards5):
        left = 0.55 + idx * 6.23
        _add_rect(s5, left, 1.40, 6.0, 5.4, fill_color=CARD, border_color=col)
        _add_text(s5, left + 0.2, 1.60, 5.6, 0.4, title, size=16, bold=True, color=col)
        _add_bullets(s5, left + 0.16, 2.18, 5.65, 4.4, bullets, size=13, accent=col)

    # SLIDE 6: FPS & Bandwidth Benchmarks (2 Embedded Charts)
    s6 = prs.slides.add_slide(blank)
    _add_header(s6, "05 · Measured Performance", "CPU Throughput & 4G Low-Bandwidth Survival (>99% Reduction)", 6)
    s6.shapes.add_picture(str(CHARTS / "chart_fps_comparison.png"), Inches(0.50), Inches(1.35), width=Inches(6.05))
    s6.shapes.add_picture(str(CHARTS / "chart_bandwidth_savings.png"), Inches(6.78), Inches(1.35), width=Inches(6.05))
    _add_rect(s6, 0.50, 5.30, 12.33, 1.55, fill_color=CARD, border_color=TEAL)
    _add_bullets(s6, 0.70, 5.42, 11.9, 1.35, [
        ("Real-Time CPU Speed", "17.92 FPS (uav0000086) and 14.71 FPS (uav0000339) with optical-flow crowd overlay enabled — 4.5× faster than CSRNet (3.92 FPS)."),
        ("4G Congestion Mode (L)", "Drops payload from 1,164–1,344 kB/s to 4.16–6.00 kB/s (telemetry + GIS GeoJSON only), surviving severe cellular congestion."),
    ], size=12, accent=TEAL)

    # SLIDE 7: VisDrone Accuracy & Error Analysis (Embedded Chart)
    s7 = prs.slides.add_slide(blank)
    _add_header(s7, "06 · Scientific Evaluation", "VisDrone2019-MOT-val Precision/Recall & Honest Error Analysis", 7)
    s7.shapes.add_picture(str(CHARTS / "chart_visdrone_benchmarks.png"), Inches(0.50), Inches(1.38), width=Inches(7.35))
    _add_rect(s7, 8.05, 1.38, 4.78, 5.42, fill_color=CARD, border_color=AMBER)
    _add_text(s7, 8.22, 1.56, 4.45, 0.38, "Ablation & Failure-Mode Takeaways", size=15, bold=True, color=AMBER)
    _add_bullets(s7, 8.20, 2.08, 4.48, 4.55, [
        ("Court (uav0000086)", "83.73% Precision, 79.53% Recall; 63.48% crops gated out of FRT."),
        ("Crossings (339 & 137)", "67.43%/58.84% and 65.81%/79.11%; main FPs are cyclists & 2-wheelers."),
        ("Sub-12px (uav0000305)", "15.75% Precision at extreme altitude — honest GSD limit enforced by Quality Gate."),
        ("Reproducible", "Verified via scripts/run_ablation.py (150 frames/clip) & benchmarks/compare_visdrone.py."),
    ], size=12, accent=AMBER)

    # SLIDE 8: Forensics & Dial-112 CAP v1.2
    s8 = prs.slides.add_slide(blank)
    _add_header(s8, "07 · Legal & Emergency Integration", "BSA-2023 Section 63(4) Vault & NEXTGEN TGERSS (Dial 112)", 8)
    _add_rect(s8, 0.55, 1.40, 6.0, 5.4, fill_color=CARD, border_color=AMBER)
    _add_text(s8, 0.75, 1.60, 5.6, 0.4, "BSA-2023 Section 63(4) Forensic Vault", size=16, bold=True, color=AMBER)
    _add_bullets(s8, 0.72, 2.15, 5.65, 4.4, [
        ("Volatile RAM Ring Buffer", "Holds last 450 frames in RAM; unsealed frames auto-purge on DPDP cleanup."),
        ("SHA-256 Merkle Sealing", "Seals frame bundle + metadata into SQLite + disk archive with cryptographic Merkle root."),
        ("Court-Ready PDFs", "Generates BSA-2023 Sec 63(4) Certificate PDF & chronological Mission AAR PDF."),
        ("Multipart Tamper Audit", "Re-hashes uploaded candidate files byte-for-byte to prove integrity or detect tampering."),
    ], size=13, accent=AMBER)

    _add_rect(s8, 6.78, 1.40, 6.0, 5.4, fill_color=CARD, border_color=CRIMSON)
    _add_text(s8, 6.98, 1.60, 5.6, 0.4, "HITL Guard & Dial-112 OASIS CAP v1.2", size=16, bold=True, color=CRIMSON)
    _add_bullets(s8, 6.95, 2.15, 5.65, 4.4, [
        ("Zero Autonomous Dispatch", "HTTP 409 strictly blocks Dial-112 dispatch until an officer confirms the alert."),
        ("OASIS CAP v1.2 XML/JSON", "Emits standard CAP v1.2 alert payload with WGS84 FOV polygon & Merkle hash."),
        ("Nearest FRV / 2W Routing", "Haversine assignment dispatches closest patrol unit with distance & ETA on MapLibre."),
        ("AppSec Hardened", "Magic-byte upload checks, regex ID sanitization, JWT RBAC, & rate limiting."),
    ], size=13, accent=CRIMSON)

    # SLIDE 9: Console UX & Verification Matrix
    s9 = prs.slides.add_slide(blank)
    _add_header(s9, "08 · Live TGICCC Console & QA", "3-Zone Command Console & 100% Verified Engineering Readiness", 9)
    _add_rect(s9, 0.55, 1.40, 6.0, 5.4, fill_color=CARD, border_color=CYAN)
    _add_text(s9, 0.75, 1.60, 5.6, 0.4, "3-Zone TGICCC Operator Ergonomics", size=16, bold=True, color=CYAN)
    _add_bullets(s9, 0.72, 2.15, 5.65, 4.4, [
        ("Slim Top Command Bar", "3 visual clusters: Mission/Source (incl. Live Cam/RTSP), Tactical Toggles, Tabular Metrics."),
        ("50/50 Optical + GIS Split", "Live privacy-blurred aerial feed paired with MapLibre radar & FRV dispatch vectors."),
        ("Operator Hotkeys", "F (Flow), G (Geofence), L (4G Low-BW), V (Vision Mode), R (Reset), M (Metrics)."),
        ("Resilient React UI", "ErrorBoundary recovery, loading spinners, non-blocking toasts, & clean empty states."),
    ], size=13, accent=CYAN)

    _add_rect(s9, 6.78, 1.40, 6.0, 5.4, fill_color=CARD, border_color=TEAL)
    _add_text(s9, 6.98, 1.60, 5.6, 0.4, "Automated Verification Summary", size=16, bold=True, color=TEAL)
    _add_bullets(s9, 6.95, 2.15, 5.65, 4.4, [
        ("51 / 51 Pytest Suite", "Covers CV pipeline, Quality Gate, SQLite vault, CAP v1.2, spoof guard, AppSec, & RTSP 503."),
        ("10 / 10 Full-Stack Audit", "Verifies JWT auth, telemetry projection, sealing, PDF export, & byte-level tamper rejection."),
        ("4 / 4 Real Video Replays", "All bundled MP4 & VisDrone AVI clips verified end-to-end over live WebSocket."),
        ("6 / 6 Pre-Flight Ready", "scripts/preflight_tgiccc.py validates offline assets & HTTP 200 health in <9s."),
    ], size=13, accent=TEAL)

    # SLIDE 10: 4-Stage Post-Hackathon Adoption Roadmap
    s10 = prs.slides.add_slide(blank)
    _add_header(s10, "09 · CipherCop 2026 Adoption Path", "From TGICCC Prototype to National Police Adoption", 10)
    stages = [
        ("1 · EVALUATION", "ISB & IIIT-H Scaling", CYAN, [
            ("Zero Cloud GPU", "17.92 FPS CPU (uav0000086) = ₹0 cloud inference opex/hr."),
            ("<6 kB/s Low-BW", ">99% backhaul reduction; 100 drones in <5 Mbps."),
            ("Honest Benchmarks", "51/51 pytest, 4/4 video replays, 4-scene VisDrone."),
        ]),
        ("2 · FIELD TESTING", "TGICCC / CDTI (30 Days)", TEAL, [
            ("RTSP & Spoof Guard", "3s RTSP fallback + >45 m/s GPS_ANOMALY_HOLD."),
            ("25-Min Battery Swap", "Cross-Drone Handover (UAV-01 -> UAV-02) + 10s dedup."),
            ("HITL Dial-112", "HTTP 409 guard + CAP v1.2 + Night CLAHE/Thermal."),
        ]),
        ("3 · MENTORING", "v2 Partner Refinement", AMBER, [
            ("Jetson Orin TensorRT", "INT8 Orin Nano edge kits + neural OSNet/ArcFace queued for Stage-3."),
            ("DEM Ray-Casting", "Replace planar homography over flyovers & slopes."),
            ("TGICCC Calibration", "Multi-camera illumination tuning on live police feeds."),
        ]),
        ("4 · ADOPTION", "BPR&D / MHA / PTM", CRIMSON, [
            ("Zero Vendor Lock-In", "RTSP/ONVIF, RFC 7946 GeoJSON, OASIS CAP v1.2."),
            ("BSA-2023 Sec 63(4)", "SQLite SHA-256 Merkle Vault + Court & AAR PDFs."),
            ("DPDP Privacy", "By-default RAM blur + 1-click Purge Unsealed PII."),
        ]),
    ]
    for idx, (kicker, title, col, bullets) in enumerate(stages):
        left = 0.50 + idx * 3.12
        _add_rect(s10, left, 1.42, 2.98, 5.35, fill_color=CARD, border_color=col)
        _add_text(s10, left + 0.14, 1.58, 2.70, 0.26, kicker, size=10, bold=True, color=col)
        _add_text(s10, left + 0.14, 1.84, 2.70, 0.38, title, size=14, bold=True, color=TEXT)
        _add_bullets(s10, left + 0.10, 2.34, 2.78, 4.25, bullets, size=11, accent=col)

    prs.save(OUT_PPTX)
    print(f"Saved executive deck to {OUT_PPTX} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    build_deck()
