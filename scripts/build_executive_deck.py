"""Build the 12-slide Light-Blueprint executive pitch deck for GarudaSense (CipherCop 2026 Track 1)."""

from pathlib import Path
from typing import List, Tuple

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
CHARTS = ROOT / "deliverables" / "charts"
SCREENSHOT = ROOT / "deliverables" / "TGICCC_FINALE_KIT" / "screenshots" / "01_tgiccc_console_live.png"
OUT_PPTX = ROOT / "deliverables" / "GarudaSense_CipherCop2026_Hacksmiths_United.pptx"

# Light Blueprint / Modern Cobalt-Slate Palette (projector-safe contrast)
BG = RGBColor(0xF8, 0xFA, 0xFC)
PANEL_TINT = RGBColor(0xF1, 0xF5, 0xF9)
CARD = RGBColor(0xFF, 0xFF, 0xFF)
BORDER = RGBColor(0xCB, 0xD5, 0xE1)
INK = RGBColor(0x0F, 0x17, 0x2A)
MUTED = RGBColor(0x47, 0x55, 0x69)
COBALT = RGBColor(0x25, 0x63, 0xEB)
COBALT_DARK = RGBColor(0x1E, 0x40, 0xAF)
COBALT_SOFT = RGBColor(0xEF, 0xF6, 0xFF)
SKY = RGBColor(0x02, 0x84, 0xC7)
EMERALD = RGBColor(0x05, 0x96, 0x69)
EMERALD_SOFT = RGBColor(0xEC, 0xFD, 0xF5)
AMBER = RGBColor(0xD9, 0x77, 0x06)
AMBER_SOFT = RGBColor(0xFF, 0xFB, 0xEB)
CRIMSON = RGBColor(0xDC, 0x26, 0x26)
CRIMSON_SOFT = RGBColor(0xFE, 0xF2, 0xF2)

FONT_HEAD = "Segoe UI"
FONT_BODY = "Segoe UI"
TOTAL_SLIDES = 12


def _set_bg(slide) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = BG
    # Subtle technical geometric frame corner accents (matches Blue & Grey Geometric aesthetic)
    frame = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.28), Inches(0.22), Inches(12.773), Inches(7.06))
    frame.fill.background()
    frame.line.color.rgb = RGBColor(0xE2, 0xE8, 0xF0)
    frame.line.width = Pt(1.0)


def _add_rect(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    fill_color: RGBColor = CARD,
    border_color: RGBColor = BORDER,
    radius: bool = True,
    line_pt: float = 1.1,
):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(shape_type, Inches(left), Inches(top), Inches(width), Inches(height))
    if radius:
        try:
            shp.adjustments[0] = 0.04
        except (IndexError, TypeError):
            pass
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill_color
    if border_color is not None:
        shp.line.color.rgb = border_color
        shp.line.width = Pt(line_pt)
    else:
        shp.line.fill.background()
    return shp


def _add_text(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    text: str,
    size: int = 16,
    bold: bool = False,
    color: RGBColor = INK,
    align=PP_ALIGN.LEFT,
    font_name: str = FONT_BODY,
):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.05)
    tf.margin_right = Inches(0.05)
    tf.margin_top = Inches(0.03)
    tf.margin_bottom = Inches(0.03)
    p = tf.paragraphs[0]
    p.text = text
    p.alignment = align
    p.font.name = font_name
    p.font.size = Pt(size)
    p.font.bold = bold
    p.font.color.rgb = color
    return tb


def _add_bullets(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    items: List[Tuple[str, str]],
    size: int = 14,
    accent: RGBColor = COBALT,
    space_after: int = 10,
):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.06)
    tf.margin_right = Inches(0.06)
    tf.margin_top = Inches(0.04)
    tf.margin_bottom = Inches(0.04)
    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        r1 = p.add_run()
        r1.text = f"{lead} — " if body else lead
        r1.font.name = FONT_BODY
        r1.font.size = Pt(size)
        r1.font.bold = True
        r1.font.color.rgb = accent
        if body:
            r2 = p.add_run()
            r2.text = body
            r2.font.name = FONT_BODY
            r2.font.size = Pt(size)
            r2.font.bold = False
            r2.font.color.rgb = INK


def _add_header(slide, kicker: str, title: str, slide_num: int) -> None:
    _set_bg(slide)
    _add_rect(slide, 0.55, 0.38, 0.08, 0.78, fill_color=COBALT, border_color=None, radius=False)
    _add_text(slide, 0.76, 0.34, 9.8, 0.30, kicker.upper(), size=11, bold=True, color=COBALT)
    _add_text(slide, 0.76, 0.62, 11.2, 0.56, title, size=26, bold=True, color=INK, font_name=FONT_HEAD)
    pill = _add_rect(slide, 11.75, 0.42, 1.02, 0.34, fill_color=COBALT_SOFT, border_color=BORDER, radius=True)
    pill.adjustments[0] = 0.45
    _add_text(slide, 11.75, 0.44, 1.02, 0.30, f"{slide_num:02d} / {TOTAL_SLIDES}", size=11, bold=True, color=COBALT_DARK, align=PP_ALIGN.CENTER)
    _add_rect(slide, 0.55, 1.26, 12.22, 0.02, fill_color=BORDER, border_color=None, radius=False)
    _add_text(
        slide,
        0.55,
        6.92,
        12.22,
        0.28,
        "GarudaSense  ·  CipherCop 2026 Track 1 (TGICCC / Hyderabad City Police)  ·  Team Hacksmiths United",
        size=10,
        color=MUTED,
    )


def _add_kpi_card(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    value: str,
    title: str,
    subtitle: str,
    accent: RGBColor,
    soft_bg: RGBColor,
):
    _add_rect(slide, left, top, width, height, fill_color=CARD, border_color=BORDER)
    _add_rect(slide, left, top, width, 0.08, fill_color=accent, border_color=None, radius=False)
    _add_text(slide, left + 0.18, top + 0.20, width - 0.36, 0.50, value, size=27, bold=True, color=accent)
    _add_text(slide, left + 0.18, top + 0.80, width - 0.36, 0.32, title, size=13, bold=True, color=INK)
    _add_text(slide, left + 0.18, top + 1.10, width - 0.36, 0.36, subtitle, size=11, color=MUTED)


def _cell_style(cell, text: str, *, fill: RGBColor, color: RGBColor, bold: bool = False, size: int = 13, align=PP_ALIGN.LEFT):
    cell.fill.solid()
    cell.fill.fore_color.rgb = fill
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    cell.margin_left = Inches(0.14)
    cell.margin_right = Inches(0.10)
    cell.margin_top = Inches(0.06)
    cell.margin_bottom = Inches(0.06)
    tf = cell.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = text
    p.alignment = align
    p.font.name = FONT_BODY
    p.font.size = Pt(size)
    p.font.bold = bold
    p.font.color.rgb = color


def build_deck() -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # ── SLIDE 1: Cover & One-Sentence Hook ──────────────────────────────────
    s1 = prs.slides.add_slide(blank)
    _set_bg(s1)
    # Subtle geometric accent band on right
    _add_rect(s1, 0.55, 0.62, 4.95, 0.40, fill_color=COBALT_SOFT, border_color=COBALT, line_pt=1.0)
    _add_text(s1, 0.55, 0.66, 4.95, 0.32, "CIPHERCOP 2026  ·  TRACK 1 (TGICCC)  ·  NOV 30 – DEC 01", size=11, bold=True, color=COBALT_DARK, align=PP_ALIGN.CENTER)

    _add_text(s1, 0.55, 1.32, 12.2, 1.05, "GarudaSense", size=54, bold=True, color=INK, font_name=FONT_HEAD)
    _add_text(
        s1,
        0.55,
        2.36,
        11.6,
        1.05,
        "Turn any police drone feed into crowd-crush alerts, privacy-masked situational maps, and tamper-evident court bundles — 100% offline on a patrol laptop CPU.",
        size=21,
        bold=False,
        color=COBALT_DARK,
    )
    _add_text(
        s1,
        0.55,
        3.56,
        11.6,
        0.42,
        "Presented by Hacksmiths United  ·  M Vrajesh Chary · M Nithesh · Niteesh Reddy Garlapati · Sardar Jugraj Singh",
        size=14,
        bold=True,
        color=MUTED,
    )

    kpis = [
        ("41.10 FPS", "CPU Processing Speed", "24.33 ms/frame · OpenVINO INT8", COBALT, COBALT_SOFT),
        ("-99.1% BW", "4G Telemetry Survival", "9.1–12.9 kB/s live replay stream", EMERALD, EMERALD_SOFT),
        ("BSA-2023", "Sec 63(4) Forensic Vault", "Atomic SHA-256 + Merkle + AAR PDF", AMBER, AMBER_SOFT),
        ("0 Cloud", "100% Airplane-Mode Safe", "Local MapLibre GIS · Zero CDNs", CRIMSON, CRIMSON_SOFT),
    ]
    for i, (val, title, sub, col, soft) in enumerate(kpis):
        _add_kpi_card(s1, 0.55 + i * 3.12, 4.45, 2.92, 1.62, val, title, sub, col, soft)

    _add_text(s1, 0.55, 6.68, 12.2, 0.34, "Built for TGICCC · Hyderabad City Police · BPR&D · IIIT Hyderabad & ISB Showcase", size=11, color=MUTED)

    # ── SLIDE 2: Problem Statement ──────────────────────────────────────────
    s2 = prs.slides.add_slide(blank)
    _add_header(s2, "01 · Operational Problem", "Why Police Drone Feeds Fail in Live Bandobast Operations", 2)
    problems = [
        ("01", "Blind Biometric Guesses", "63% – 91%", "of VisDrone person crops fail <40px or gimbal pitch limits — running face matching creates false positives.", CRIMSON, CRIMSON_SOFT),
        ("02", "Collapsed 4G Downlinks", "1.3 MB/s", "raw video stalls over crowded festival cell towers, blinding control rooms right before crowd surges.", AMBER, AMBER_SOFT),
        ("03", "Unverified Court Clips", "Zero Chain", "ad-hoc screen captures lack BSA-2023 Sec 63(4) SHA-256 tamper proof and expose civilian bystander PII.", COBALT, COBALT_SOFT),
    ]
    for i, (num, heading, big_stat, desc, col, soft) in enumerate(problems):
        left = 0.55 + i * 4.18
        _add_rect(s2, left, 1.55, 3.88, 4.95, fill_color=CARD, border_color=BORDER)
        _add_rect(s2, left, 1.55, 3.88, 0.10, fill_color=col, border_color=None, radius=False)
        badge = _add_rect(s2, left + 0.25, 1.88, 0.62, 0.42, fill_color=soft, border_color=col)
        badge.adjustments[0] = 0.25
        _add_text(s2, left + 0.25, 1.92, 0.62, 0.34, num, size=14, bold=True, color=col, align=PP_ALIGN.CENTER)
        _add_text(s2, left + 0.25, 2.48, 3.38, 0.48, heading, size=20, bold=True, color=INK)
        _add_text(s2, left + 0.25, 3.12, 3.38, 0.72, big_stat, size=36, bold=True, color=col)
        _add_text(s2, left + 0.25, 4.02, 3.38, 2.1, desc, size=16, color=MUTED)

    # ── SLIDE 3: Why Now — The Aerial Biometric Trap ────────────────────────
    s3 = prs.slides.add_slide(blank)
    _add_header(s3, "02 · Why Existing AI Breaks", "Aerial Faces Are Too Small and Steep — Stop Guessing Identities", 3)
    _add_rect(s3, 0.55, 1.58, 7.45, 4.95, fill_color=CARD, border_color=BORDER)
    s3.shapes.add_picture(str(CHARTS / "chart_quality_gate.png"), Inches(0.62), Inches(2.05), width=Inches(7.30))

    _add_rect(s3, 8.22, 1.58, 4.55, 4.95, fill_color=CARD, border_color=BORDER)
    _add_rect(s3, 8.22, 1.58, 4.55, 0.10, fill_color=COBALT, border_color=None, radius=False)
    _add_text(s3, 8.46, 1.85, 4.1, 0.44, "3-Point Quality Gate", size=22, bold=True, color=COBALT)
    _add_bullets(s3, 8.42, 2.48, 4.18, 3.9, [
        ("Reject Bad Biometrics", "Suppresses FRT whenever crop < 40×40 px, Laplacian blur < 65, or pitch > 45°."),
        ("Honest Fallback", "Switches cleanly to Person Detection + 16×8 HSV Torso Re-ID without fabricated names."),
        ("Privacy by Default", "Gaussian-blurs non-target bystanders directly in RAM before streaming or saving."),
    ], size=15, accent=COBALT, space_after=16)

    # ── SLIDE 4: Solution — Live 3-Zone TGICCC Console ──────────────────────
    s4 = prs.slides.add_slide(blank)
    _add_header(s4, "03 · Our Solution", "One Offline Console From Drone Feed to Verified Dispatch", 4)
    _add_rect(s4, 0.53, 1.52, 8.34, 4.78, fill_color=CARD, border_color=BORDER, radius=False, line_pt=1.5)
    s4.shapes.add_picture(str(SCREENSHOT), Inches(0.58), Inches(1.57), width=Inches(8.24))

    callouts = [
        ("1 · Live Aerial Feed & Physics", "Overlay crowd turbulence grid, switch RGB / CLAHE / Thermal, and blur bystanders automatically.", COBALT),
        ("2 · Offline MapLibre GIS Radar", "Project live camera FOV polygons and nearest Dial-112 FRV/Blue Colt routes with zero map tiles.", EMERALD),
        ("3 · HITL & BSA-63 Forensic Vault", "Require officer confirmation before CAP v1.2 dispatch and seal RAM bundles with SHA-256 proof.", AMBER),
    ]
    for i, (title, body, col) in enumerate(callouts):
        top = 1.52 + i * 1.68
        _add_rect(s4, 9.08, top, 3.70, 1.46, fill_color=CARD, border_color=BORDER)
        _add_rect(s4, 9.08, top, 0.08, 1.46, fill_color=col, border_color=None, radius=False)
        _add_text(s4, 9.28, top + 0.14, 3.35, 0.36, title, size=15, bold=True, color=col)
        _add_text(s4, 9.28, top + 0.54, 3.35, 0.84, body, size=12.5, color=MUTED)

    # ── SLIDE 5: How It Works (Architecture Diagram) ────────────────────────
    s5 = prs.slides.add_slide(blank)
    _add_header(s5, "04 · System Architecture", "Four-Tier Open Architecture — Zero Cloud, Zero Vendor Lock-In", 5)
    s5.shapes.add_picture(str(CHARTS / "diagram_architecture.png"), Inches(0.55), Inches(1.45), width=Inches(12.22))
    _add_rect(s5, 0.55, 6.18, 12.22, 0.56, fill_color=COBALT_SOFT, border_color=COBALT)
    _add_text(
        s5,
        0.72,
        6.28,
        11.9,
        0.36,
        "Built on Open Standards:  RTSP / ONVIF Ingestion  ·  RFC 7946 GeoJSON  ·  OASIS CAP v1.2 XML  ·  SQLite WAL  ·  BSA-2023 Section 63(4)",
        size=13,
        bold=True,
        color=COBALT_DARK,
        align=PP_ALIGN.CENTER,
    )

    # ── SLIDE 6: Tactical Safety & Resilience ───────────────────────────────
    s6 = prs.slides.add_slide(blank)
    _add_header(s6, "05 · Tactical Safeguards", "Four Operational Guardrails Protecting Citizens and Officers", 6)
    pillars = [
        ("Crowd-Crush Countdown", "3RD-FRAME OPTICAL FLOW", "Computes directional angular turbulence and linear d(density)/dt over 30 frames to flag crush risk early.", COBALT, COBALT_SOFT),
        ("Cross-Drone Handover", "25-MIN BATTERY SWAPS", "Transfers a tracked person's 16×8 HSV appearance signature from UAV-01 to UAV-02 in a single click.", EMERALD, EMERALD_SOFT),
        ("GPS Spoofing Hold", "> 45 M/S ANOMALY GUARD", "Detects physically impossible drone telemetry jumps and freezes map coordinates cleanly under GPS_ANOMALY_HOLD.", AMBER, AMBER_SOFT),
        ("Zero Auto Dispatch", "STRICT HTTP 409 HITL GATE", "Enforces PENDING -> OFFICER_CONFIRMED -> DISPATCHED_DIAL112 state transitions in SQLite with full audit logs.", CRIMSON, CRIMSON_SOFT),
    ]
    for i, (title, tag, desc, col, soft) in enumerate(pillars):
        col_idx = i % 2
        row_idx = i // 2
        left = 0.55 + col_idx * 6.26
        top = 1.52 + row_idx * 2.66
        _add_rect(s6, left, top, 5.96, 2.40, fill_color=CARD, border_color=BORDER)
        _add_rect(s6, left, top, 0.10, 2.40, fill_color=col, border_color=None, radius=False)
        pill = _add_rect(s6, left + 0.32, top + 0.24, 2.75, 0.34, fill_color=soft, border_color=col)
        pill.adjustments[0] = 0.35
        _add_text(s6, left + 0.32, top + 0.26, 2.75, 0.28, tag, size=10, bold=True, color=col, align=PP_ALIGN.CENTER)
        _add_text(s6, left + 0.32, top + 0.70, 5.35, 0.44, title, size=22, bold=True, color=INK)
        _add_text(s6, left + 0.32, top + 1.24, 5.35, 1.00, desc, size=14.5, color=MUTED)

    # ── SLIDE 7: 99% 4G Survival & BSA-2023 Vault ───────────────────────────
    s7 = prs.slides.add_slide(blank)
    _add_header(s7, "06 · Bandwidth & Forensics", "99% 4G Bandwidth Rescue + Tamper-Evident Court Bundles", 7)
    _add_rect(s7, 0.55, 1.55, 6.65, 5.00, fill_color=CARD, border_color=BORDER)
    s7.shapes.add_picture(str(CHARTS / "chart_bandwidth_savings.png"), Inches(0.62), Inches(1.98), width=Inches(6.50))

    _add_rect(s7, 7.42, 1.55, 5.35, 5.00, fill_color=CARD, border_color=BORDER)
    _add_rect(s7, 7.42, 1.55, 5.35, 0.10, fill_color=AMBER, border_color=None, radius=False)
    _add_text(s7, 7.66, 1.82, 4.90, 0.44, "BSA-2023 Sec 63(4) & DPDP Flow", size=20, bold=True, color=INK)
    _add_bullets(s7, 7.62, 2.42, 4.95, 3.95, [
        ("1 · 450-Frame RAM Ring Buffer", "Holds volatile incident frames in memory; unsealed PII wipes in one click."),
        ("2 · Atomic fsync Sealing", "Writes bundle to temp -> fsync -> replace with SHA-256 digest & Merkle root."),
        ("3 · Court PDF + Mission AAR", "Exports integrity report PDF and chronological HITL audit log."),
        ("4 · Multipart Tamper Audit", "Re-hashes uploaded binary candidate byte-for-byte to expose 1-byte edits."),
    ], size=14, accent=AMBER, space_after=14)

    # ── SLIDE 8: Measured CPU Latency Budget & Traction ─────────────────────
    s8 = prs.slides.add_slide(blank)
    _add_header(s8, "07 · Measured Engineering Proof", "41.10 FPS CPU Profiled on 150 Real Aerial Frames", 8)
    _add_rect(s8, 0.55, 1.55, 7.70, 4.96, fill_color=CARD, border_color=BORDER)
    s8.shapes.add_picture(str(CHARTS / "chart_latency_budget.png"), Inches(0.62), Inches(1.82), width=Inches(7.56))

    stats = [
        ("72 / 72", "Pytest Suite Passed", "CV, Quality Gate, SQLite WAL & AppSec", COBALT),
        ("10 / 10", "Full-Stack API Audit", "Auth, Seal, PDF & Tamper Rejection", EMERALD),
        ("4 / 4", "WebSocket Replays", "MP4 + VisDrone AVI w/ Low-BW Toggle", AMBER),
        ("0 Errors", "Browser & Pre-Flight", "720p & 1080p Chromium + 6/6 Offline", SKY),
    ]
    for i, (num, title, sub, col) in enumerate(stats):
        top = 1.55 + i * 1.28
        _add_rect(s8, 8.48, top, 4.30, 1.12, fill_color=CARD, border_color=BORDER)
        _add_rect(s8, 8.48, top, 0.10, 1.12, fill_color=col, border_color=None, radius=False)
        _add_text(s8, 8.68, top + 0.14, 1.48, 0.80, num, size=22, bold=True, color=col)
        _add_text(s8, 10.16, top + 0.16, 2.52, 0.34, title, size=13, bold=True, color=INK)
        _add_text(s8, 10.16, top + 0.52, 2.52, 0.48, sub, size=11, color=MUTED)

    # ── SLIDE 9: Scientific Evaluation & Honest Failure Modes ───────────────
    s9 = prs.slides.add_slide(blank)
    _add_header(s9, "08 · Scientific Evaluation", "VisDrone Accuracy Across 2,887 Frames — Including Limits", 9)
    _add_rect(s9, 0.55, 1.55, 7.70, 5.00, fill_color=CARD, border_color=BORDER)
    s9.shapes.add_picture(str(CHARTS / "chart_visdrone_benchmarks.png"), Inches(0.62), Inches(1.85), width=Inches(7.56))

    _add_rect(s9, 8.48, 1.55, 4.30, 5.00, fill_color=CARD, border_color=BORDER)
    _add_rect(s9, 8.48, 1.55, 4.30, 0.10, fill_color=EMERALD, border_color=None, radius=False)
    _add_text(s9, 8.70, 1.82, 3.85, 0.42, "Honest Error Analysis", size=20, bold=True, color=INK)
    _add_bullets(s9, 8.66, 2.40, 3.92, 3.95, [
        ("Strong Court Baseline", "83.8% precision & 79.5% recall across 400 court frames (uav0000086)."),
        ("Two-Wheeler Overlap", "Oblique cyclists share person & vehicle features in busy crossings."),
        ("Occlusion Gap", "Held-out avenue drops to 13.0% recall under heavy crowd occlusion."),
        ("Target Next Step", "Calibrate detector + Stage-3 Jetson TensorRT on paired TGICCC video."),
    ], size=14, accent=EMERALD, space_after=14)

    # ── SLIDE 10: Honest Competitive Edge ───────────────────────────────────
    s10 = prs.slides.add_slide(blank)
    _add_header(s10, "09 · Competitive Edge", "Why GarudaSense Fits Indian Policing Better Than Generic Tools", 10)

    rows = [
        ("Capability", "Generic Drone VMS", "Cloud FRT Vendors", "GarudaSense (Ours)"),
        ("100% Offline Patrol Laptop CPU", "Limited (Video Only)", "No (Cloud GPU Required)", "Yes (41.1 FPS OpenVINO INT8)"),
        ("Aerial Biometric Quality Gate", "None", "Guesses on Tiny Crops", "Yes (Blocks 63%–91% Bad Crops)"),
        ("Congested 4G Telemetry Mode", "Streams Break / Buffer", "High Upload Required", "Yes (9.1–12.9 kB/s Survival)"),
        ("Dial-112 OASIS CAP v1.2 + HITL", "Manual Screen Alerts", "Not TGERSS Native", "Yes (Strict HTTP 409 Gate)"),
        ("BSA-2023 Sec 63(4) & DPDP Purge", "Raw MP4 Recording", "Retains Cloud Biometrics", "Yes (Atomic SHA-256 + RAM Blur)"),
        ("Zero Vendor SDK Lock-In", "Hardware Proprietary", "Per-Seat API Lock-In", "Yes (Open RTSP / ONVIF / MIT)"),
    ]
    tbl_shape = s10.shapes.add_table(len(rows), 4, Inches(0.55), Inches(1.52), Inches(12.22), Inches(5.05))
    tbl = tbl_shape.table
    widths = [3.72, 2.65, 2.75, 3.10]
    for idx, w in enumerate(widths):
        tbl.columns[idx].width = Inches(w)

    for r_idx, row in enumerate(rows):
        for c_idx, val in enumerate(row):
            cell = tbl.cell(r_idx, c_idx)
            if r_idx == 0:
                fill = COBALT if c_idx == 3 else INK
                _cell_style(cell, val, fill=fill, color=RGBColor(0xFF, 0xFF, 0xFF), bold=True, size=14, align=PP_ALIGN.CENTER if c_idx else PP_ALIGN.LEFT)
            else:
                base_fill = CARD if r_idx % 2 == 1 else PANEL_TINT
                if c_idx == 3:
                    _cell_style(cell, val, fill=EMERALD_SOFT, color=EMERALD, bold=True, size=13, align=PP_ALIGN.CENTER)
                elif c_idx == 0:
                    _cell_style(cell, val, fill=base_fill, color=INK, bold=True, size=13, align=PP_ALIGN.LEFT)
                else:
                    _cell_style(cell, val, fill=base_fill, color=MUTED, bold=False, size=12.5, align=PP_ALIGN.CENTER)

    # ── SLIDE 11: Grounded Market Rollout & Pilot Ask ───────────────────────
    s11 = prs.slides.add_slide(blank)
    _add_header(s11, "10 · Pilot Milestones & Ask", "Grounded Rollout: 30-Day TGICCC Sandbox -> Statewide Scale", 11)

    _add_rect(s11, 0.55, 1.52, 6.25, 5.05, fill_color=CARD, border_color=BORDER)
    _add_rect(s11, 0.55, 1.52, 6.25, 0.10, fill_color=COBALT, border_color=None, radius=False)
    _add_text(s11, 0.80, 1.78, 5.75, 0.42, "30-Day Field Sandbox (Hyderabad Police)", size=20, bold=True, color=INK)
    weeks = [
        ("WK 1", "Live RTSP + GPS Check", "Wire patrol RTSP stream & validate >45 m/s spoof hold.", COBALT),
        ("WK 2", "Evening Crowd Bandobast", "Test Night CLAHE, Thermal LUT & crush ETA accuracy.", EMERALD),
        ("WK 3", "25-Min Battery Handover", "Exercise UAV-01 -> UAV-02 appearance continuity live.", AMBER),
        ("WK 4", "Dial-112 & FSL Audit", "Test TGERSS CAP XML & BSA-63 Sec 63 Part B signing.", CRIMSON),
    ]
    for i, (wk, title, desc, col) in enumerate(weeks):
        top = 2.40 + i * 1.00
        pill = _add_rect(s11, 0.80, top + 0.04, 0.82, 0.36, fill_color=col, border_color=None)
        pill.adjustments[0] = 0.35
        _add_text(s11, 0.80, top + 0.06, 0.82, 0.30, wk, size=11, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), align=PP_ALIGN.CENTER)
        _add_text(s11, 1.76, top, 4.80, 0.32, title, size=14, bold=True, color=INK)
        _add_text(s11, 1.76, top + 0.34, 4.80, 0.42, desc, size=12, color=MUTED)

    _add_rect(s11, 7.04, 1.52, 5.73, 2.40, fill_color=CARD, border_color=BORDER)
    _add_rect(s11, 7.04, 1.52, 5.73, 0.10, fill_color=EMERALD, border_color=None, radius=False)
    _add_text(s11, 7.28, 1.76, 5.25, 0.38, "Bottom-Up Expansion Path", size=19, bold=True, color=EMERALD)
    _add_bullets(s11, 7.24, 2.24, 5.30, 1.55, [
        ("Beachhead", "TGICCC Hyderabad bandobast & festival drone teams."),
        ("State Scale", "Cyberabad, Rachakonda & Warangal DFR units + TEL-FSL."),
        ("National Kit", "Vendor-neutral BPR&D / MHA appliance container."),
    ], size=13.5, accent=EMERALD, space_after=8)

    _add_rect(s11, 7.04, 4.14, 5.73, 2.43, fill_color=COBALT_SOFT, border_color=COBALT)
    _add_text(s11, 7.28, 4.32, 5.25, 0.38, "Exact Ask From TGICCC · IIIT-H · ISB", size=19, bold=True, color=COBALT_DARK)
    _add_bullets(s11, 7.24, 4.80, 5.30, 1.65, [
        ("Paired Test Flights", "Calibrated drone video + MAVLink telemetry recordings."),
        ("Sandbox & FSL", "Dial-112 CAP test webhook & DSC Part-B legal review."),
        ("IIIT-H Mentoring", "Jetson Orin Nano TensorRT & DEM terrain ray-casting."),
    ], size=13.5, accent=COBALT_DARK, space_after=8)

    # ── SLIDE 12: Team & Ready for Live Demo ────────────────────────────────
    s12 = prs.slides.add_slide(blank)
    _add_header(s12, "11 · Team & Live Inspection", "Team Hacksmiths United — Ready for Offline Live Demo", 12)

    members = [
        ("M Vrajesh Chary", "Team Hacksmiths United · Track 1", COBALT),
        ("M Nithesh", "Team Hacksmiths United · Track 1", EMERALD),
        ("Niteesh Reddy Garlapati", "Team Hacksmiths United · Track 1", AMBER),
        ("Sardar Jugraj Singh", "Team Hacksmiths United · Track 1", CRIMSON),
    ]
    for i, (name, role, col) in enumerate(members):
        left = 0.55 + i * 3.12
        _add_rect(s12, left, 1.72, 2.92, 2.25, fill_color=CARD, border_color=BORDER)
        _add_rect(s12, left, 1.72, 2.92, 0.10, fill_color=col, border_color=None, radius=False)
        _add_text(s12, left + 0.18, 2.15, 2.56, 0.72, name, size=19, bold=True, color=INK, align=PP_ALIGN.CENTER)
        _add_text(s12, left + 0.18, 2.98, 2.56, 0.60, role, size=13, color=MUTED, align=PP_ALIGN.CENTER)

    _add_rect(s12, 0.55, 4.35, 12.22, 2.15, fill_color=COBALT_SOFT, border_color=COBALT, line_pt=1.5)
    _add_text(s12, 0.85, 4.58, 11.6, 0.52, "Thank You · Let's Launch the Live Gateway", size=28, bold=True, color=COBALT_DARK, align=PP_ALIGN.CENTER)
    _add_text(
        s12,
        0.85,
        5.22,
        11.6,
        0.44,
        "1-Click Launch: LAUNCH_TGICCC_DEMO.bat   |   Console: http://127.0.0.1:8000   |   Swagger: /docs",
        size=15,
        bold=True,
        color=INK,
        align=PP_ALIGN.CENTER,
    )
    _add_text(
        s12,
        0.85,
        5.76,
        11.6,
        0.42,
        "Verified Clean Repo:  72/72 Pytest  ·  10/10 Full-Stack Audit  ·  4/4 Video Replays  ·  6/6 Offline Pre-Flight  ·  0 Browser Errors",
        size=13,
        color=EMERALD,
        bold=True,
        align=PP_ALIGN.CENTER,
    )

    OUT_PPTX.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT_PPTX)
    print(f"Saved executive deck to {OUT_PPTX} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    build_deck()
