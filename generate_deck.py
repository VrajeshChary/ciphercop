import os
import pptx
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

def create_deck(output_path: str):
    prs = Presentation()
    # Widescreen 16:9 (13.333 x 7.5 inches)
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    # Palette
    C_BG = RGBColor(11, 18, 32)        # #0B1220
    C_CARD = RGBColor(20, 32, 54)      # #142036
    C_CARD_BORDER = RGBColor(40, 60, 95) # #283C5F
    C_CYAN = RGBColor(56, 189, 248)    # #38BDF8
    C_AMBER = RGBColor(251, 191, 36)   # #FBBF24
    C_RED = RGBColor(248, 113, 113)    # #F87171
    C_GREEN = RGBColor(52, 211, 153)   # #34D399
    C_WHITE = RGBColor(255, 255, 255)  # #FFFFFF
    C_SLATE = RGBColor(148, 163, 184)  # #94A3B8
    C_LIGHT_SLATE = RGBColor(203, 213, 225) # #CBD5E1

    blank_layout = prs.slide_layouts[6]

    def set_slide_background(slide):
        bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
        bg.fill.solid()
        bg.fill.fore_color.rgb = C_BG
        bg.line.fill.background()
        return bg

    def add_header(slide, slide_num: str, category: str, title: str, subtitle: str = ""):
        # Header container
        tb = slide.shapes.add_textbox(Inches(0.8), Inches(0.4), Inches(11.733), Inches(1.1))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_top = tf.margin_right = tf.margin_bottom = 0
        
        # Category line
        p0 = tf.paragraphs[0]
        p0.text = f"{slide_num}  •  {category.upper()}"
        p0.font.name = "Arial"
        p0.font.size = Pt(10)
        p0.font.bold = True
        p0.font.color.rgb = C_CYAN
        p0.space_after = Pt(3)

        # Title line
        p1 = tf.add_paragraph()
        p1.text = title
        p1.font.name = "Arial"
        p1.font.size = Pt(20)
        p1.font.bold = True
        p1.font.color.rgb = C_WHITE
        p1.space_after = Pt(2)

        # Subtitle
        if subtitle:
            p2 = tf.add_paragraph()
            p2.text = subtitle
            p2.font.name = "Arial"
            p2.font.size = Pt(11)
            p2.font.color.rgb = C_SLATE

    def add_card(slide, left, top, width, height, title="", title_color=C_CYAN, bg_color=C_CARD, border_color=C_CARD_BORDER):
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
        card.fill.solid()
        card.fill.fore_color.rgb = bg_color
        card.line.color.rgb = border_color
        card.line.width = Pt(1)

        if title:
            tb = slide.shapes.add_textbox(left + Inches(0.2), top + Inches(0.15), width - Inches(0.4), Inches(0.4))
            tf = tb.text_frame
            tf.word_wrap = True
            tf.margin_left = tf.margin_top = tf.margin_right = tf.margin_bottom = 0
            p = tf.paragraphs[0]
            p.text = title
            p.font.name = "Arial"
            p.font.size = Pt(12)
            p.font.bold = True
            p.font.color.rgb = title_color
        return card

    # ==========================================================
    # SLIDE 1: COVER / TITLE
    # ==========================================================
    s1 = prs.slides.add_slide(blank_layout)
    set_slide_background(s1)

    # Tactical badge
    badge = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(1.0), Inches(5.2), Inches(0.45))
    badge.fill.solid()
    badge.fill.fore_color.rgb = RGBColor(18, 38, 68)
    badge.line.color.rgb = C_CYAN
    badge.line.width = Pt(1)
    tf_b = badge.text_frame
    tf_b.vertical_anchor = MSO_ANCHOR.MIDDLE
    p_b = tf_b.paragraphs[0]
    p_b.text = "CIPHERCOP 2026  •  TRACK 1: AI FOR SMART PUBLIC SAFETY"
    p_b.font.name = "Arial"
    p_b.font.size = Pt(10)
    p_b.font.bold = True
    p_b.font.color.rgb = C_CYAN
    p_b.alignment = PP_ALIGN.CENTER

    # Project Title
    t_box = s1.shapes.add_textbox(Inches(0.8), Inches(1.65), Inches(11.733), Inches(2.2))
    tf = t_box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_top = tf.margin_right = tf.margin_bottom = 0

    p_title = tf.paragraphs[0]
    p_title.text = "GARUDASENSE"
    p_title.font.name = "Arial Black"
    p_title.font.size = Pt(46)
    p_title.font.bold = True
    p_title.font.color.rgb = C_WHITE
    p_title.space_after = Pt(6)

    p_sub = tf.add_paragraph()
    p_sub.text = "Edge-Native Aerial Vision, Crowd Fluid Dynamics & BSA-2023 Digital Evidence Vault"
    p_sub.font.name = "Arial"
    p_sub.font.size = Pt(18)
    p_sub.font.color.rgb = C_CYAN
    p_sub.space_after = Pt(10)

    p_desc = tf.add_paragraph()
    p_desc.text = "Transforming tactical drone video feeds into legally unassailable, real-time command intelligence with zero external cloud dependencies."
    p_desc.font.name = "Arial"
    p_desc.font.size = Pt(12)
    p_desc.font.color.rgb = C_SLATE

    # Team & Alignment Cards
    add_card(s1, Inches(0.8), Inches(4.3), Inches(5.6), Inches(2.4), "TEAM: HACKSMITHS UNITED", C_CYAN)
    tb_t = s1.shapes.add_textbox(Inches(1.05), Inches(4.8), Inches(5.1), Inches(1.7))
    tf_t = tb_t.text_frame
    tf_t.word_wrap = True
    members = [
        ("M Vrajesh Chary", "AI Pipeline & Geospatial Homography Lead"),
        ("M Nithesh", "Forensic Vault & BSA-2023 Compliance"),
        ("Niteesh Reddy Garlapati", "Edge Computer Vision & Quality Gate"),
        ("Sardar Jugraj Singh", "Full-Stack Command Center & Systems")
    ]
    for idx, (m, r) in enumerate(members):
        p = tf_t.paragraphs[0] if idx == 0 else tf_t.add_paragraph()
        p.text = f"• {m} — {r}"
        p.font.name = "Arial"
        p.font.size = Pt(10.5)
        p.font.color.rgb = C_LIGHT_SLATE
        p.space_after = Pt(4)

    add_card(s1, Inches(6.8), Inches(4.3), Inches(5.7), Inches(2.4), "OPERATIONAL & INSTITUTIONAL ALIGNMENT", C_AMBER)
    tb_a = s1.shapes.add_textbox(Inches(7.05), Inches(4.8), Inches(5.2), Inches(1.7))
    tf_a = tb_a.text_frame
    tf_a.word_wrap = True
    align_items = [
        "Telangana Integrated Command & Control Centre (TGICCC) Banjara Hills",
        "Hyderabad City Police Tactical Drone Surveillance Units (TG-QUEST)",
        "Bureau of Police Research and Development (BPR&D) DoPO Framework",
        "Bharatiya Sakshya Adhiniyam (BSA), 2023 § 63 & § 39(2) Courtroom Admissibility"
    ]
    for idx, item in enumerate(align_items):
        p = tf_a.paragraphs[0] if idx == 0 else tf_a.add_paragraph()
        p.text = f"✓ {item}"
        p.font.name = "Arial"
        p.font.size = Pt(10.5)
        p.font.color.rgb = C_LIGHT_SLATE
        p.space_after = Pt(4)

    # ==========================================================
    # SLIDE 2: THE OPERATIONAL CRISIS (THE 3 FIELD BLIND SPOTS)
    # ==========================================================
    s2 = prs.slides.add_slide(blank_layout)
    set_slide_background(s2)
    add_header(s2, "01", "The Problem Landscape", "The Three Critical Failure Modes of Modern Aerial Policing",
               "Police forces have deployed thousands of drones, but operational, physical, and legal blind spots cripple live execution.")

    # 3 Big Warning Columns
    cards_data_s2 = [
        ("BLIND SPOT 1: THE BRITTLE AI TRAP", C_RED, [
            ("Delhi Police 2% FRT Reality", "Delhi Police admitted ~2% facial recognition accuracy in High Court; NIST confirms oblique pitch (>45°) severely degrades matching."),
            ("Aerial Distance & Blur", "Drones flying at 30-80m capture sub-40px, low-contrast, motion-blurred faces that force standard FRT models (ArcFace/FaceNet) into hallucinated false arrests."),
            ("Civilian Overreach Risk", "Streaming unblurred civilian faces creates mass surveillance and severe constitutional proportionality challenges under the DPDP Act.")
        ]),
        ("BLIND SPOT 2: THE PHYSICAL CROWD GAP", C_AMBER, [
            ("3,253 Stampede Fatalities", "Over 3,253 lives lost in stampedes (2001-2024); crowd collapse begins invisibly when density hits 4.0-5.0 persons/m²."),
            ("Lagging Academic Models", "Density CNNs like CSRNet (3.9 FPS) and DA-Net (2.5 FPS) lag far behind live drone motion, failing to warn commanders in time."),
            ("4G/5G Cellular Choke", "At mega-events (Medaram, Yatras), public mobile network congestion throttles video streams, leaving command walls blacked out.")
        ]),
        ("BLIND SPOT 3: THE EVIDENTIARY CLIFF", C_CYAN, [
            ("BSA 2023 Section 63 Mandate", "Bharatiya Sakshya Adhiniyam, 2023 § 63 explicitly demands tamper-proof SHA-256 hash digests and device serial audit trails."),
            ("The USB Drag-and-Drop Error", "Station officers transferring drone clips via USB drives or messaging apps mutate file hashes and strip metadata."),
            ("Thrown Out of Court", "Crucial video evidence is routinely rejected by trial courts due to broken cryptographic chain-of-custody.")
        ])
    ]

    for idx, (col_title, col_color, points) in enumerate(cards_data_s2):
        cx = Inches(0.8 + idx * 4.0)
        add_card(s2, cx, Inches(1.7), Inches(3.75), Inches(5.2), col_title, col_color)
        tb_c = s2.shapes.add_textbox(cx + Inches(0.2), Inches(2.25), Inches(3.35), Inches(4.5))
        tf_c = tb_c.text_frame
        tf_c.word_wrap = True
        for p_idx, (h, b) in enumerate(points):
            p1 = tf_c.paragraphs[0] if p_idx == 0 else tf_c.add_paragraph()
            p1.text = f"• {h}"
            p1.font.name = "Arial"
            p1.font.size = Pt(11)
            p1.font.bold = True
            p1.font.color.rgb = C_WHITE
            p1.space_after = Pt(2)

            p2 = tf_c.add_paragraph()
            p2.text = b
            p2.font.name = "Arial"
            p2.font.size = Pt(9.5)
            p2.font.color.rgb = C_SLATE
            p2.space_after = Pt(8)

    # ==========================================================
    # SLIDE 3: THE SOLUTION — GARUDASENSE OPERATING SYSTEM
    # ==========================================================
    s3 = prs.slides.add_slide(blank_layout)
    set_slide_background(s3)
    add_header(s3, "02", "System Paradigm", "GarudaSense: The Edge-to-Courtroom Aerial Operating System",
               "A unified, local-first intelligence architecture that solves accuracy, crowd safety, bandwidth, and legal proof simultaneously.")

    # Core value proposition banner
    banner = s3.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(1.65), Inches(11.733), Inches(0.85))
    banner.fill.solid()
    banner.fill.fore_color.rgb = RGBColor(18, 32, 54)
    banner.line.color.rgb = C_CYAN
    tf_b = banner.text_frame
    tf_b.vertical_anchor = MSO_ANCHOR.MIDDLE
    p_b1 = tf_b.paragraphs[0]
    p_b1.text = "THE CORE ARCHITECTURAL PRINCIPLE: 'HONEST & ADMISSIBLE AI'"
    p_b1.font.name = "Arial"
    p_b1.font.size = Pt(11)
    p_b1.font.bold = True
    p_b1.font.color.rgb = C_CYAN
    p_b2 = tf_b.add_paragraph()
    p_b2.text = "GarudaSense explicitly refuses to guess. If facial quality is compromised, it suppresses FRT and activates Re-ID; if 4G drops, it cuts video and pushes GeoJSON; if evidence is sealed, it cryptographically locks the bitstream in RAM."
    p_b2.font.name = "Arial"
    p_b2.font.size = Pt(9.5)
    p_b2.font.color.rgb = C_LIGHT_SLATE

    # 3 Pillar Cards
    pillars = [
        ("PILLAR 1: QUALITY-GATED MULTIMODAL AI", C_CYAN, [
            ("Face Quality Gate", "Evaluates resolution (≥40px), motion blur (Laplacian ≥65), and gimbal pitch (|θ| ≤45°)."),
            ("Zero False-Positive FRT", "Explicitly suppresses facial matching on steep aerial crops to prevent innocent civilian profiling."),
            ("OSNet + HSV Appearance", "Handoff to OSNet-x0.25 Re-ID and HSV clothing descriptors (Upper/Lower/Bag) for oblique tracking.")
        ]),
        ("PILLAR 2: SPATIAL PHYSICS & CROWD CRUSH EARLY WARNING", C_AMBER, [
            ("Planar Homography GIS", "Translates camera frustum to ground meters using drone altitude and gimbal pitch."),
            ("Farneback Optical Flow", "Computes fluid angular turbulence (std dev) to detect opposing pedestrian counter-streams."),
            ("Pre-Asphyxia Alerts", "Issues GIS alerts at ≥3.5/m² (Amber) and ≥4.5/m² (Red Crush) with automated exit diversion routing.")
        ]),
        ("PILLAR 3: ZERO-TOUCH BSA-2023 FORENSIC VAULT", C_GREEN, [
            ("30s Volatile RAM Buffer", "Rolling ring buffer captures pre/post incident evidence in RAM without persistent disk leaks."),
            ("Chained SHA-256 Merkle Tree", "Hashes frames at ingestion and chains roots with device MAC for unbroken provenance."),
            ("Automated Court PDF", "One-click generation of court-formatted Section 63(4) Part A (Custodian) & Part B (Expert) certificates.")
        ])
    ]

    for idx, (p_title, p_color, items) in enumerate(pillars):
        px = Inches(0.8 + idx * 4.0)
        add_card(s3, px, Inches(2.7), Inches(3.75), Inches(4.2), p_title, p_color)
        tb_p = s3.shapes.add_textbox(px + Inches(0.2), Inches(3.25), Inches(3.35), Inches(3.5))
        tf_p = tb_p.text_frame
        tf_p.word_wrap = True
        for i_idx, (head, desc) in enumerate(items):
            p1 = tf_p.paragraphs[0] if i_idx == 0 else tf_p.add_paragraph()
            p1.text = f"• {head}"
            p1.font.name = "Arial"
            p1.font.size = Pt(10.5)
            p1.font.bold = True
            p1.font.color.rgb = C_WHITE
            p1.space_after = Pt(1)

            p2 = tf_p.add_paragraph()
            p2.text = desc
            p2.font.name = "Arial"
            p2.font.size = Pt(9)
            p2.font.color.rgb = C_SLATE
            p2.space_after = Pt(6)

    # ==========================================================
    # SLIDE 4: COMPETITIVE SCORECARD
    # ==========================================================
    s4 = prs.slides.add_slide(blank_layout)
    set_slide_background(s4)
    add_header(s4, "03", "Competitive Benchmark", "Unmatched Operational Capability Across 6 Key Dimensions",
               "Comparing GarudaSense against existing drone hardware, legacy CCTV analytics, and academic AI research.")

    # Table layout
    rows = 7
    cols = 5
    table_shape = s4.shapes.add_table(rows, cols, Inches(0.8), Inches(1.7), Inches(11.733), Inches(5.1))
    t = table_shape.table
    t.columns[0].width = Inches(3.2)
    t.columns[1].width = Inches(2.1)
    t.columns[2].width = Inches(2.1)
    t.columns[3].width = Inches(2.1)
    t.columns[4].width = Inches(2.233)

    table_data = [
        ["OPERATIONAL CAPABILITY", "RAW DRONE VIDEO\n(ideaForge / DJI)", "LEGACY CCTV AI\n(Milestone/Honeywell)", "ACADEMIC DENSITY\n(CSRNet / DA-Net)", "GARUDASENSE\n(Hacksmiths United)"],
        ["Inference Throughput", "0 FPS (Raw Streaming)", "5-10 FPS (Static Angle)", "2.5 - 3.9 FPS (Lagging)", "≥ 15 FPS (Real-Time Edge)"],
        ["Oblique Pitch (>45°) Accuracy", "N/A (Human Eyeball)", "Fails (High False Positives)", "N/A (Density Only)", "Quality-Gated Re-ID (0 False Pos)"],
        ["4G/5G Network Drop Resilience", "Stream Dies / Blacks Out", "Cloud Connection Halts", "Cloud Server Dependent", "Low-BW <10 KB/s GeoJSON Mode"],
        ["Perspective Crowd Density (m²)", "None (Visual Guesstimate)", "2D Pixel Heatmap Only", "Slow Pixel Heatmap Only", "Altitude-Calibrated WGS84 GIS"],
        ["Civilian Bystander Privacy", "None (Mass Identification)", "None (Unblurred Video)", "N/A (No Re-ID)", "RAM Gaussian Face Blur Active"],
        ["Court Admissibility (BSA 2023 §63)", "Fails (Manual USB Copy)", "Partial (Server Logs)", "None (Academic Prototype)", "Automated Chained Merkle PDF"]
    ]

    for r_idx, row in enumerate(table_data):
        for c_idx, cell_value in enumerate(row):
            cell = t.cell(r_idx, c_idx)
            cell.text = cell_value
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.font.name = "Arial"
            p.font.size = Pt(9.5 if r_idx > 0 else 10)
            
            # Styling
            if r_idx == 0:
                cell.fill.solid()
                cell.fill.fore_color.rgb = RGBColor(16, 26, 44)
                p.font.bold = True
                p.font.color.rgb = C_CYAN if c_idx == 4 else C_WHITE
                p.alignment = PP_ALIGN.CENTER if c_idx > 0 else PP_ALIGN.LEFT
            else:
                cell.fill.solid()
                if c_idx == 4:
                    cell.fill.fore_color.rgb = RGBColor(20, 42, 68)  # Highlighted GarudaSense column
                    p.font.bold = True
                    p.font.color.rgb = C_GREEN if ("≥" in cell_value or "Quality-Gated" in cell_value or "Low-BW" in cell_value or "Automated" in cell_value or "RAM" in cell_value or "Altitude" in cell_value) else C_WHITE
                else:
                    cell.fill.fore_color.rgb = RGBColor(14, 22, 38) if r_idx % 2 == 0 else RGBColor(18, 28, 48)
                    p.font.color.rgb = C_SLATE if c_idx > 0 else C_WHITE
                p.alignment = PP_ALIGN.CENTER if c_idx > 0 else PP_ALIGN.LEFT

    # ==========================================================
    # SLIDE 5: TECHNICAL ARCHITECTURE
    # ==========================================================
    s5 = prs.slides.add_slide(blank_layout)
    set_slide_background(s5)
    add_header(s5, "04", "System Engineering", "Deterministic 4-Tier Edge-to-Command Pipeline",
               "Designed for 100% offline resilience on existing police patrol laptops and edge hardware without external cloud APIs.")

    tiers = [
        ("TIER 1: AIRBORNE EDGE WORKER", C_CYAN, [
            ("Adaptive CV Engine", "YOLOv8s + ByteTrack pedestrian tracking with automatic OpenCV HOG/MOG2 CPU fallback."),
            ("Face Quality Gate", "Instant geometric & sharpness checks (size ≥40px, Laplacian ≥65, pitch |θ| ≤45°)."),
            ("Re-ID & Privacy Filter", "OSNet-x0.25 appearance + HSV histograms; RAM Gaussian blurring on all non-targets."),
            ("Volatile Buffer Ring", "Rolling 450-frame RAM ring buffer (~30s at 15 FPS) with per-frame SHA-256 hashing.")
        ]),
        ("TIER 2: FASTAPI GATEWAY (:8000)", C_GREEN, [
            ("10-15 Hz WebSocket Stream", "Real-time telemetry packet distribution with dynamic base64/GeoJSON payload routing."),
            ("Adaptive Low-BW Engine", "Drops video frames on 4G congestion; maintains sub-10 KB/s vector telemetry stream."),
            ("Planar Homography Engine", "Converts camera frustum to WGS84 GeoJSON polygons & ground meter density."),
            ("Statutory PDF Engine", "ReportLab generator creating legal Section 63(4) certificates within 120 milliseconds.")
        ]),
        ("TIER 3: CRYPTOGRAPHIC VAULT & DB", C_AMBER, [
            ("Chained Merkle Ledger", "Merkle root computed across volatile frames and hashed with hardware serial/MAC."),
            ("Zero-Leak In-Memory Lock", "Seals incident clips upon alert trigger without exposing raw unencrypted footage."),
            ("Statutory Legal Purpose Gate", "Enforces mandatory mission authorization codes (BNSS §144 / Police Act)."),
            ("Tamper Verification Service", "Instant bit-level hash comparison verifying authenticity or flagging tampering.")
        ]),
        ("TIER 4: TGICCC COMMAND CONSOLE (:5173)", C_WHITE, [
            ("Left Feed Pane (45%)", "Live privacy-filtered video, Quality Gate status pill, Recharts crowd density sparkline."),
            ("Right Map Pane (55%)", "MapLibre GL JS WGS84 GIS, drone FOV trapezoid, heat sectors, and exit diversion vector."),
            ("HITL Decision Drawer", "Human-in-the-Loop alert confirmation queue preventing autonomous police actions."),
            ("Judicial Audit Modal", "Interactive tool for court examiners to test intact vs modified files on the fly.")
        ])
    ]

    for idx, (t_title, t_color, t_items) in enumerate(tiers):
        tx = Inches(0.8 + idx * 3.0)
        add_card(s5, tx, Inches(1.7), Inches(2.8), Inches(5.2), t_title, t_color)
        tb_t = s5.shapes.add_textbox(tx + Inches(0.15), Inches(2.25), Inches(2.5), Inches(4.5))
        tf_t = tb_t.text_frame
        tf_t.word_wrap = True
        for i_idx, (h, b) in enumerate(t_items):
            p1 = tf_t.paragraphs[0] if i_idx == 0 else tf_t.add_paragraph()
            p1.text = f"• {h}"
            p1.font.name = "Arial"
            p1.font.size = Pt(9.5)
            p1.font.bold = True
            p1.font.color.rgb = C_WHITE
            p1.space_after = Pt(1)

            p2 = tf_t.add_paragraph()
            p2.text = b
            p2.font.name = "Arial"
            p2.font.size = Pt(8.5)
            p2.font.color.rgb = C_SLATE
            p2.space_after = Pt(6)

    # ==========================================================
    # SLIDE 6: CORE BREAKTHROUGH #1 — QUALITY GATE & RE-ID
    # ==========================================================
    s6 = prs.slides.add_slide(blank_layout)
    set_slide_background(s6)
    add_header(s6, "05", "Core Breakthrough #1", "Honest Multimodal Vision: The Face Quality Gate & Re-ID Cascade",
               "Eliminating dangerous aerial facial recognition hallucinations while preserving civilian privacy by design.")

    # Left Container: The Quality Gate Cascade
    add_card(s6, Inches(0.8), Inches(1.7), Inches(5.7), Inches(5.2), "THE QUALITY GATE DECISION CASCADE", C_CYAN)
    tb_q = s6.shapes.add_textbox(Inches(1.0), Inches(2.25), Inches(5.3), Inches(4.5))
    tf_q = tb_q.text_frame
    tf_q.word_wrap = True

    gate_steps = [
        ("Step 1: Face Crop Geometry & Size Check", "Bounding crop must be ≥ 40x40 pixels. If sub-40px, FRT is immediately suppressed to prevent low-resolution false matches."),
        ("Step 2: Aerial Gimbal Pitch Angle Verification", "Gimbal pitch must satisfy |θ| ≤ 45°. At oblique angles (>45°), NIST benchmarks prove frontal FRT collapses. GarudaSense suppresses FRT automatically."),
        ("Step 3: Laplacian Motion Blur Score", "Evaluates variance of the Laplacian filter. If blur variance < 65.0, motion blur suppression triggers."),
        ("Step 4: Transparent Tactical Handoff", "If Quality Gate FAILS: System logs 'FRT Suppressed' and seamlessly routes target tracking to OSNet appearance Re-ID + HSV garment histograms."),
        ("Step 5: Full Fusion When Passed", "If Quality Gate PASSES: System activates combined ArcFace + OSNet deep multimodal verification for high-confidence identification.")
    ]

    for idx, (h, b) in enumerate(gate_steps):
        p1 = tf_q.paragraphs[0] if idx == 0 else tf_q.add_paragraph()
        p1.text = f"{idx+1}. {h}"
        p1.font.name = "Arial"
        p1.font.size = Pt(10.5)
        p1.font.bold = True
        p1.font.color.rgb = C_CYAN if idx == 3 else C_WHITE
        p1.space_after = Pt(1)

        p2 = tf_q.add_paragraph()
        p2.text = b
        p2.font.name = "Arial"
        p2.font.size = Pt(9)
        p2.font.color.rgb = C_SLATE
        p2.space_after = Pt(5)

    # Right Container: Appearance Re-ID & Privacy-by-Design
    add_card(s6, Inches(6.8), Inches(1.7), Inches(5.7), Inches(5.2), "APPEARANCE RE-ID & PRIVACY PRESERVATION", C_GREEN)
    tb_r = s6.shapes.add_textbox(Inches(7.0), Inches(2.25), Inches(5.3), Inches(4.5))
    tf_r = tb_r.text_frame
    tf_r.word_wrap = True

    reid_features = [
        ("OSNet-x0.25 Lightweight Re-ID", "Omni-Scale network extracts structural person appearance embeddings across varying scales, working reliably even when faces are occluded."),
        ("HSV Upper & Lower Clothing Profile", "Computes calibrated hue, saturation, and value histograms for upper garments, lower garments, and accessories (backpacks, caps)."),
        ("Privacy-by-Design RAM Blurring", "Before any frame is streamed to the dashboard or stored in buffer, all non-target civilian bystander faces undergo Gaussian blur (31x31 kernel) directly in volatile RAM."),
        ("Explainable Officer Verification Card", "The operator console displays exact diagnostic rationale: 'FRT Suppressed: Pitch 52° | Appearance Re-ID: 86% Match (Navy Blue Upper, Black Denim Lower)'. No black-box decisions.")
    ]

    for idx, (h, b) in enumerate(reid_features):
        p1 = tf_r.paragraphs[0] if idx == 0 else tf_r.add_paragraph()
        p1.text = f"✓ {h}"
        p1.font.name = "Arial"
        p1.font.size = Pt(10.5)
        p1.font.bold = True
        p1.font.color.rgb = C_GREEN
        p1.space_after = Pt(1)

        p2 = tf_r.add_paragraph()
        p2.text = b
        p2.font.name = "Arial"
        p2.font.size = Pt(9)
        p2.font.color.rgb = C_SLATE
        p2.space_after = Pt(8)

    # ==========================================================
    # SLIDE 7: CORE BREAKTHROUGH #2 — CROWD PHYSICS & GIS
    # ==========================================================
    s7 = prs.slides.add_slide(blank_layout)
    set_slide_background(s7)
    add_header(s7, "06", "Core Breakthrough #2", "Crowd Physics & Spatial Homography Early Warning",
               "Real-time optical flow fluid dynamics and perspective ground calibration to detect crowd crush conditions before tragedy.")

    cards_data_s7 = [
        ("ALTITUDE-CALIBRATED HOMOGRAPHY", C_CYAN, [
            ("Perspective Ground Frustum", "Projects camera horizontal (65°) and vertical (40°) FOV onto WGS84 ground plane using drone altitude (m) and pitch angle (deg)."),
            ("True Physical Area (m²)", "Calculates true ground square meters: d_center = alt / tan(|pitch|). Detections converted to exact GPS coordinates."),
            ("Real-World Density Metric", "Computes true persons/m² instead of 2D pixel density: Density = Person Count / Ground Area m².")
        ]),
        ("FARNEBACK OPTICAL FLOW DIVERGENCE", C_AMBER, [
            ("Fluid Dynamics Modeling", "Dense polynomial expansion optical flow tracks directional crowd velocity vectors at 15 FPS without heavy deep CNN lag."),
            ("Opposing-Stream Detection", "Measures angular standard deviation of flow vectors. High angular divergence indicates opposing crowd streams colliding."),
            ("Compressive Asphyxia Warning", "Triggers Red Alert at ≥ 4.5 persons/m² (or ≥ 3.8/m² with angular std > 1.6), providing 3-5 minutes of early warning.")
        ]),
        ("TACTICAL GEOSPATIAL MAP & EVACUATION", C_GREEN, [
            ("MapLibre GL JS Integration", "Renders moving drone marker, camera FOV polygon, and tracked pedestrian markers in real-time onto offline vector basemaps."),
            ("Dynamic Sector Heat Polygons", "Highlights congested bottleneck zones in Amber (≥3.5/m²) and critical crush hazard zones in Red (≥4.5/m²)."),
            ("Exit Diversion Vector Routing", "Automatically calculates and overlays directional green diversion arrows pointing ground police to the nearest clear exit corridor.")
        ])
    ]

    for idx, (col_title, col_color, items) in enumerate(cards_data_s7):
        cx = Inches(0.8 + idx * 4.0)
        add_card(s7, cx, Inches(1.7), Inches(3.75), Inches(5.2), col_title, col_color)
        tb_c = s7.shapes.add_textbox(cx + Inches(0.2), Inches(2.25), Inches(3.35), Inches(4.5))
        tf_c = tb_c.text_frame
        tf_c.word_wrap = True
        for i_idx, (h, b) in enumerate(items):
            p1 = tf_c.paragraphs[0] if i_idx == 0 else tf_c.add_paragraph()
            p1.text = f"• {h}"
            p1.font.name = "Arial"
            p1.font.size = Pt(10.5)
            p1.font.bold = True
            p1.font.color.rgb = C_WHITE
            p1.space_after = Pt(1)

            p2 = tf_c.add_paragraph()
            p2.text = b
            p2.font.name = "Arial"
            p2.font.size = Pt(9)
            p2.font.color.rgb = C_SLATE
            p2.space_after = Pt(8)

    # ==========================================================
    # SLIDE 8: CORE BREAKTHROUGH #3 — BSA-2023 FORENSIC VAULT
    # ==========================================================
    s8 = prs.slides.add_slide(blank_layout)
    set_slide_background(s8)
    add_header(s8, "07", "Core Breakthrough #3", "BSA 2023 Section 63 Digital Evidence Vault & Tamper Proofing",
               "Automating judicial electronic admissibility from edge volatile RAM to court-admissible forensic certificates.")

    # Left Container: Statutory Legal Framework
    add_card(s8, Inches(0.8), Inches(1.7), Inches(5.7), Inches(5.2), "THE BSA 2023 SECTION 63 MANDATE", C_AMBER)
    tb_b = s8.shapes.add_textbox(Inches(1.0), Inches(2.25), Inches(5.3), Inches(4.5))
    tf_b = tb_b.text_frame
    tf_b.word_wrap = True

    bsa_mandates = [
        ("Statutory Replacement of Sec 65B", "Bharatiya Sakshya Adhiniyam, 2023 § 63 completely replaces Indian Evidence Act § 65B, introducing strict cryptographic admissibility requirements."),
        ("Part A: Custodian Attestation (§ 63(4)(c))", "Requires declaration by the person in lawful control of the computing device certifying regular operations and uncompromised operating conditions."),
        ("Part B: Cyber Expert Certification (§ 39(2) / § 63(4))", "Requires certification by a technical expert identifying the cryptographic hash algorithm (SHA-256) and hardware identifiers (MAC/Serial)."),
        ("The Drag-and-Drop Problem Solved", "Eliminates station-level tampering or metadata stripping. Evidence is locked directly at the edge with mathematical proof of uncorrupted continuity.")
    ]

    for idx, (h, b) in enumerate(bsa_mandates):
        p1 = tf_b.paragraphs[0] if idx == 0 else tf_b.add_paragraph()
        p1.text = f"• {h}"
        p1.font.name = "Arial"
        p1.font.size = Pt(10.5)
        p1.font.bold = True
        p1.font.color.rgb = C_AMBER
        p1.space_after = Pt(1)

        p2 = tf_b.add_paragraph()
        p2.text = b
        p2.font.name = "Arial"
        p2.font.size = Pt(9)
        p2.font.color.rgb = C_SLATE
        p2.space_after = Pt(8)

    # Right Container: GarudaSense Cryptographic Vault Engine
    add_card(s8, Inches(6.8), Inches(1.7), Inches(5.7), Inches(5.2), "GARUDASENSE CRYPTOGRAPHIC VAULT ENGINE", C_CYAN)
    tb_v = s8.shapes.add_textbox(Inches(7.0), Inches(2.25), Inches(5.3), Inches(4.5))
    tf_v = tb_v.text_frame
    tf_v.word_wrap = True

    vault_steps = [
        ("30-Second Volatile RAM Buffer", "Ingests 450 frames in a FIFO ring buffer. No unencrypted video is saved to disk until an incident is sealed by the officer."),
        ("Chained SHA-256 Merkle Root", "Computes Merkle root across frame hashes: Chain Hash = SHA256(Prev_Hash : Merkle_Root : Device_MAC). Forms an unbroken blockchain-style anchor."),
        ("ReportLab Court PDF Generator", "Auto-compiles court-formatted Section 63(4) Part A & Part B certificates complete with hash tables, frame bounds, and digital signature blocks."),
        ("Judicial Tamper Verification Endpoint", "Judges and defense attorneys can test candidate video files against /api/v1/evidence/verify — instantly proves bit-level authenticity (VERIFIED_INTACT) or detects even a 1-byte edit (TAMPERING_DETECTED).")
    ]

    for idx, (h, b) in enumerate(vault_steps):
        p1 = tf_v.paragraphs[0] if idx == 0 else tf_v.add_paragraph()
        p1.text = f"✓ {h}"
        p1.font.name = "Arial"
        p1.font.size = Pt(10.5)
        p1.font.bold = True
        p1.font.color.rgb = C_CYAN
        p1.space_after = Pt(1)

        p2 = tf_v.add_paragraph()
        p2.text = b
        p2.font.name = "Arial"
        p2.font.size = Pt(9)
        p2.font.color.rgb = C_SLATE
        p2.space_after = Pt(6)

    # ==========================================================
    # SLIDE 9: VALIDATION & 3-MINUTE WINNING DEMO SCRIPT
    # ==========================================================
    s9 = prs.slides.add_slide(blank_layout)
    set_slide_background(s9)
    add_header(s9, "08", "Verification & Live Execution", "Target Engineering Benchmarks & 3-Minute Live Demo Flow",
               "Rigorously validated against VisDrone2019, DroneCrowd, and calibrated Hyderabad Tank Bund telemetry.")

    # Left Container: Engineering Benchmarks
    add_card(s9, Inches(0.8), Inches(1.7), Inches(5.7), Inches(5.2), "QUANTITATIVE BENCHMARK TARGETS", C_GREEN)
    tb_m = s9.shapes.add_textbox(Inches(1.0), Inches(2.25), Inches(5.3), Inches(4.5))
    tf_m = tb_m.text_frame
    tf_m.word_wrap = True

    metrics = [
        ("Inference Throughput", "≥ 15.0 FPS end-to-end on CPU laptops (4x faster than CSRNet's 3.92 FPS baseline)."),
        ("False Positive Control", "0 unflagged face matches when pitch > 45° or crop < 40px (100% Quality Gate enforcement)."),
        ("Crush Early-Warning Latency", "< 1.5 seconds from crossing ≥ 4.5 persons/m² threshold to GIS alert display."),
        ("4G Congestion Bandwidth", "Drops from ~350 KB/s HD video to < 10 KB/s GeoJSON vectors (>95% bandwidth reduction)."),
        ("Forensic Tamper Detection", "100% deterministic detection of single-byte alterations via SHA-256 Merkle root verification.")
    ]

    for idx, (h, b) in enumerate(metrics):
        p1 = tf_m.paragraphs[0] if idx == 0 else tf_m.add_paragraph()
        p1.text = f"• {h}: "
        p1.font.name = "Arial"
        p1.font.size = Pt(10.5)
        p1.font.bold = True
        p1.font.color.rgb = C_WHITE
        p1.space_after = Pt(1)

        p2 = tf_m.add_paragraph()
        p2.text = b
        p2.font.name = "Arial"
        p2.font.size = Pt(9.5)
        p2.font.color.rgb = C_GREEN if "100%" in b or ">95%" in b or "4x" in b else C_SLATE
        p2.space_after = Pt(6)

    # Right Container: 3-Minute Live Demo Script
    add_card(s9, Inches(6.8), Inches(1.7), Inches(5.7), Inches(5.2), "THE 3-MINUTE JUDGE DEMO STORYLINE", C_CYAN)
    tb_s = s9.shapes.add_textbox(Inches(7.0), Inches(2.25), Inches(5.3), Inches(4.5))
    tf_s = tb_s.text_frame
    tf_s.word_wrap = True

    demo_steps = [
        ("0:00 - 0:45 | Mission Launch & Privacy Blurring", "Launch mission M-HYD-2026-01 over Hussain Sagar. Show real-time Gaussian face blurring of bystanders in volatile RAM on live video."),
        ("0:45 - 1:30 | Oblique Pitch & Honest Quality Gate", "Drone pitches to -52°: Show Quality Gate immediately suppressing FRT ('Pitch 52° > 45°') and locking suspect TRK-01 via OSNet appearance Re-ID (86% match)."),
        ("1:30 - 2:15 | Crowd Crush Alert & 4G Congestion", "Trigger crowd surge (5.5/m²): Show Red Crush Alert and exit diversion vector. Toggle 'Simulate 4G Congestion' — video halts while <10 KB/s GeoJSON continues smoothly."),
        ("2:15 - 3:00 | Human Sign-off & BSA-63 PDF Sealing", "Officer confirms alert in HITL drawer. Click 'Seal 30s Buffer' -> Instant download of official BSA-63 PDF. Open Tamper Modal and prove 1-byte tamper detection!")
    ]

    for idx, (h, b) in enumerate(demo_steps):
        p1 = tf_s.paragraphs[0] if idx == 0 else tf_s.add_paragraph()
        p1.text = f"⏱ {h}"
        p1.font.name = "Arial"
        p1.font.size = Pt(10)
        p1.font.bold = True
        p1.font.color.rgb = C_CYAN
        p1.space_after = Pt(1)

        p2 = tf_s.add_paragraph()
        p2.text = b
        p2.font.name = "Arial"
        p2.font.size = Pt(9)
        p2.font.color.rgb = C_SLATE
        p2.space_after = Pt(5)

    # ==========================================================
    # SLIDE 10: INSTITUTIONAL ROADMAP & DEPLOYMENT IMPACT
    # ==========================================================
    s10 = prs.slides.add_slide(blank_layout)
    set_slide_background(s10)
    add_header(s10, "09", "Deployment & Scaling", "Telangana Police Integration & Statewide Rollout Plan",
               "Designed for plug-and-play integration with TGICCC Banjara Hills, Dial 112 CAP webhooks, and TG-QUEST drone units.")

    phases = [
        ("PHASE 1: TGICCC SANDBOX INTEGRATION", C_CYAN, [
            ("Live RTSP / ONVIF Ingestion", "Connect directly to existing fixed cameras and patrol drone base-stations at Hussain Sagar & Tank Bund."),
            ("Dial 112 CAP Webhooks", "Push Common Alerting Protocol (CAP) JSON triggers into the unified Hyderabad emergency dispatch console."),
            ("Zero Hardware Cost", "Runs on standard command center servers or police patrol laptops; no expensive specialized GPU clusters needed.")
        ]),
        ("PHASE 2: MEGA-EVENT FIELD DEPLOYMENTS", C_AMBER, [
            ("Medaram Sammakka Saralamma Jatara", "Deploy alongside TG-QUEST tethered drones over Asia's largest tribal gathering (over 1.5 crore pilgrims)."),
            ("Ganesh Nimajjanam & Muharram Processions", "Monitor high-friction choke points along Tank Bund and Charminar with automated opposing-stream crush alerts."),
            ("Tethered Aerial Surveillance", "Provides continuous 24/7 crowd density monitoring without battery swap interruptions.")
        ]),
        ("PHASE 3: STATEWIDE CCTNS & ICJS ADMISSIBILITY", C_GREEN, [
            ("Station-Level BSA-63 Sealing", "Equip drone pilots across all Telangana commissionerates with standardized 1-click Section 63 certificate export."),
            ("Interoperable Criminal Justice System (ICJS)", "Direct digital evidence bundling into court prosecution dossiers, preventing dismissal of aerial footage."),
            ("National BPR&D Bluebook Standard", "Propose GarudaSense Face Quality Gate & Merkle Vault as the standard BPR&D blueprint for aerial policing in India.")
        ])
    ]

    for idx, (p_title, p_color, items) in enumerate(phases):
        px = Inches(0.8 + idx * 4.0)
        add_card(s10, px, Inches(1.7), Inches(3.75), Inches(5.2), p_title, p_color)
        tb_p = s10.shapes.add_textbox(px + Inches(0.2), Inches(2.25), Inches(3.35), Inches(4.5))
        tf_p = tb_p.text_frame
        tf_p.word_wrap = True
        for i_idx, (h, b) in enumerate(items):
            p1 = tf_p.paragraphs[0] if i_idx == 0 else tf_p.add_paragraph()
            p1.text = f"• {h}"
            p1.font.name = "Arial"
            p1.font.size = Pt(10.5)
            p1.font.bold = True
            p1.font.color.rgb = C_WHITE
            p1.space_after = Pt(1)

            p2 = tf_p.add_paragraph()
            p2.text = b
            p2.font.name = "Arial"
            p2.font.size = Pt(9)
            p2.font.color.rgb = C_SLATE
            p2.space_after = Pt(8)

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    prs.save(output_path)
    print(f"Presentation saved successfully to {output_path} (10 slides created).")

if __name__ == "__main__":
    out_file = "deliverables/GarudaSense_CipherCop2026_Hacksmiths_United.pptx"
    create_deck(out_file)
