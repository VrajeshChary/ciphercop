import os
import pptx
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

def build_presentation(output_path: str):
    prs = Presentation()
    # 16:9 Widescreen standard
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    # -------------------------------------------------------------
    # PREMIUM DEFENSE-TECH PALETTE (High Contrast Tactical Dark)
    # -------------------------------------------------------------
    C_BG = RGBColor(7, 11, 20)           # #070B14 Deepest Obsidian Canvas
    C_CARD_BG = RGBColor(15, 23, 42)     # #0F172A Slate 900 Container
    C_CARD_INNER = RGBColor(17, 30, 54)  # #111E36 Elevated Sub-Card
    C_BORDER = RGBColor(30, 41, 59)      # #1E293B Subtle Border
    C_BORDER_LIGHT = RGBColor(51, 65, 85)# #334155 Distinct Card Border

    C_CYAN = RGBColor(56, 189, 248)      # #38BDF8 Electric Cyan Accent
    C_CYAN_DIM = RGBColor(14, 116, 144)  # #0E7490 Muted Cyan
    C_AMBER = RGBColor(251, 191, 36)     # #FBBF24 Tactical Gold/Amber
    C_AMBER_DIM = RGBColor(180, 83, 9)   # #B45309 Muted Amber
    C_RED = RGBColor(248, 113, 113)      # #F87171 Alert Crimson
    C_GREEN = RGBColor(52, 211, 153)     # #34D399 Operational Emerald

    C_WHITE = RGBColor(255, 255, 255)    # #FFFFFF Primary Headlines
    C_ICE = RGBColor(241, 245, 249)      # #F1F5F9 Card Headlines
    C_SLATE = RGBColor(148, 163, 184)    # #94A3B8 Body Text
    C_LIGHT_SLATE = RGBColor(203, 213, 225) # #CBD5E1 High Contrast Body
    C_MUTED = RGBColor(100, 116, 139)    # #64748B Secondary Captions

    FONT_FAMILY = "Segoe UI"
    FONT_MONO = "Consolas"

    blank_layout = prs.slide_layouts[6]

    def set_slide_bg(slide):
        bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
        bg.fill.solid()
        bg.fill.fore_color.rgb = C_BG
        bg.line.fill.background()

        # Top subtle ambient glow hairline
        hairline = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(0.04))
        hairline.fill.solid()
        hairline.fill.fore_color.rgb = C_CYAN
        hairline.line.fill.background()
        return bg

    def add_header(slide, tracker_num: str, tracker_cat: str, title: str, subtitle: str = ""):
        # Category tracker pill
        tb_pill = slide.shapes.add_textbox(Inches(0.8), Inches(0.35), Inches(11.733), Inches(0.35))
        tf_p = tb_pill.text_frame
        tf_p.word_wrap = True
        tf_p.margin_left = tf_p.margin_top = tf_p.margin_right = tf_p.margin_bottom = 0
        p0 = tf_p.paragraphs[0]
        p0.text = f"●  {tracker_num}  |  {tracker_cat.upper()}"
        p0.font.name = FONT_FAMILY
        p0.font.size = Pt(10)
        p0.font.bold = True
        p0.font.color.rgb = C_CYAN

        # Title & Subtitle block
        tb_title = slide.shapes.add_textbox(Inches(0.8), Inches(0.7), Inches(11.733), Inches(0.85))
        tf_t = tb_title.text_frame
        tf_t.word_wrap = True
        tf_t.margin_left = tf_t.margin_top = tf_t.margin_right = tf_t.margin_bottom = 0
        p1 = tf_t.paragraphs[0]
        p1.text = title
        p1.font.name = FONT_FAMILY
        p1.font.size = Pt(21)
        p1.font.bold = True
        p1.font.color.rgb = C_WHITE
        p1.space_after = Pt(2)

        if subtitle:
            p2 = tf_t.add_paragraph()
            p2.text = subtitle
            p2.font.name = FONT_FAMILY
            p2.font.size = Pt(10.5)
            p2.font.color.rgb = C_SLATE

        # Hairline divider
        div = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(1.6), Inches(11.733), Inches(0.015))
        div.fill.solid()
        div.fill.fore_color.rgb = C_BORDER
        div.line.fill.background()

    def create_card(slide, left, top, width, height, title: str = "", title_color=C_ICE,
                    accent_strip_color=None, badge_text: str = "", badge_color=C_CYAN):
        # Card Body
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
        card.fill.solid()
        card.fill.fore_color.rgb = C_CARD_BG
        card.line.color.rgb = C_BORDER_LIGHT
        card.line.width = Pt(1.2)

        # Top Accent Stripe (if specified)
        if accent_strip_color:
            stripe = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, Inches(0.07))
            stripe.fill.solid()
            stripe.fill.fore_color.rgb = accent_strip_color
            stripe.line.fill.background()

        # Title & Badge
        if title:
            tb = slide.shapes.add_textbox(left + Inches(0.25), top + Inches(0.18), width - Inches(0.5), Inches(0.45))
            tf = tb.text_frame
            tf.word_wrap = True
            tf.margin_left = tf.margin_top = tf.margin_right = tf.margin_bottom = 0
            p = tf.paragraphs[0]
            p.text = title
            p.font.name = FONT_FAMILY
            p.font.size = Pt(12)
            p.font.bold = True
            p.font.color.rgb = title_color

            if badge_text:
                # Add pill tag next to title
                p_badge = tf.add_paragraph()
                p_badge.text = f"[{badge_text.upper()}]"
                p_badge.font.name = FONT_MONO
                p_badge.font.size = Pt(8.5)
                p_badge.font.bold = True
                p_badge.font.color.rgb = badge_color
                p_badge.space_before = Pt(1)

        return card

    # =========================================================================
    # SLIDE 1: HERO COVER / TITLE
    # =========================================================================
    s1 = prs.slides.add_slide(blank_layout)
    set_slide_bg(s1)

    # Top Status Pill
    tag_bg = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(0.85), Inches(5.8), Inches(0.42))
    tag_bg.fill.solid()
    tag_bg.fill.fore_color.rgb = RGBColor(16, 32, 58)
    tag_bg.line.color.rgb = C_CYAN
    tag_bg.line.width = Pt(1)
    tf_tag = tag_bg.text_frame
    tf_tag.vertical_anchor = MSO_ANCHOR.MIDDLE
    p_tag = tf_tag.paragraphs[0]
    p_tag.text = "CIPHERCOP 2026  •  TRACK 1: AI FOR SMART PUBLIC SAFETY"
    p_tag.font.name = FONT_FAMILY
    p_tag.font.size = Pt(10)
    p_tag.font.bold = True
    p_tag.font.color.rgb = C_CYAN
    p_tag.alignment = PP_ALIGN.CENTER

    # Hero Title Block
    tb_hero = s1.shapes.add_textbox(Inches(0.8), Inches(1.5), Inches(11.733), Inches(2.2))
    tf_h = tb_hero.text_frame
    tf_h.word_wrap = True
    tf_h.margin_left = tf_h.margin_top = tf_h.margin_right = tf_h.margin_bottom = 0

    p_h1 = tf_h.paragraphs[0]
    p_h1.text = "GARUDASENSE"
    p_h1.font.name = FONT_FAMILY
    p_h1.font.size = Pt(48)
    p_h1.font.bold = True
    p_h1.font.color.rgb = C_WHITE
    p_h1.space_after = Pt(4)

    p_h2 = tf_h.add_paragraph()
    p_h2.text = "Edge-Native Aerial Vision, Crowd Fluid Dynamics & BSA-2023 Evidentiary Forensics"
    p_h2.font.name = FONT_FAMILY
    p_h2.font.size = Pt(18)
    p_h2.font.bold = True
    p_h2.font.color.rgb = C_CYAN
    p_h2.space_after = Pt(8)

    p_h3 = tf_h.add_paragraph()
    p_h3.text = "Transforming tactical drone video feeds into legally unassailable, real-time command decisions with zero external cloud dependencies."
    p_h3.font.name = FONT_FAMILY
    p_h3.font.size = Pt(11.5)
    p_h3.font.color.rgb = C_SLATE

    # 4 Quick KPI Badges
    pills_data = [
        ("≥ 15 FPS", "CPU Edge Inference", C_GREEN),
        ("< 10 KB/s", "Low-BW GeoJSON Mode", C_CYAN),
        ("0% False Pos", "Pitch Quality Gate", C_AMBER),
        ("100% BSA-63", "Court Admissible PDF", C_WHITE)
    ]
    for idx, (num, lbl, col) in enumerate(pills_data):
        bx = Inches(0.8 + idx * 2.95)
        pill = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, bx, Inches(3.45), Inches(2.8), Inches(0.7))
        pill.fill.solid()
        pill.fill.fore_color.rgb = C_CARD_INNER
        pill.line.color.rgb = C_BORDER_LIGHT
        pill.line.width = Pt(1)
        tf_pill = pill.text_frame
        tf_pill.vertical_anchor = MSO_ANCHOR.MIDDLE
        p_n = tf_pill.paragraphs[0]
        p_n.text = num
        p_n.font.name = FONT_FAMILY
        p_n.font.size = Pt(14)
        p_n.font.bold = True
        p_n.font.color.rgb = col
        p_n.alignment = PP_ALIGN.CENTER
        p_l = tf_pill.add_paragraph()
        p_l.text = lbl
        p_l.font.name = FONT_FAMILY
        p_l.font.size = Pt(8.5)
        p_l.font.color.rgb = C_SLATE
        p_l.alignment = PP_ALIGN.CENTER

    # Bottom Two Container Cards
    create_card(s1, Inches(0.8), Inches(4.35), Inches(5.75), Inches(2.7),
                "TEAM: HACKSMITHS UNITED", C_ICE, C_CYAN, "DEVELOPMENT TEAM")
    tb_team = s1.shapes.add_textbox(Inches(1.05), Inches(4.9), Inches(5.25), Inches(2.0))
    tf_team = tb_team.text_frame
    tf_team.word_wrap = True
    team_roster = [
        ("M Vrajesh Chary", "AI CV Pipeline & Geospatial Homography Lead"),
        ("M Nithesh", "Forensic Vault & BSA-2023 Section 63 Architecture"),
        ("Niteesh Reddy Garlapati", "Edge Computer Vision & Quality Gate Engineer"),
        ("Sardar Jugraj Singh", "Full-Stack Tactical Command Gateway & MapLibre UI")
    ]
    for idx, (name, role) in enumerate(team_roster):
        p = tf_team.paragraphs[0] if idx == 0 else tf_team.add_paragraph()
        p.text = f"• {name}"
        p.font.name = FONT_FAMILY
        p.font.size = Pt(10.5)
        p.font.bold = True
        p.font.color.rgb = C_WHITE
        p_sub = tf_team.add_paragraph()
        p_sub.text = f"   {role}"
        p_sub.font.name = FONT_FAMILY
        p_sub.font.size = Pt(9)
        p_sub.font.color.rgb = C_SLATE
        p_sub.space_after = Pt(3)

    create_card(s1, Inches(6.8), Inches(4.35), Inches(5.733), Inches(2.7),
                "OPERATIONAL & INSTITUTIONAL ALIGNMENT", C_ICE, C_AMBER, "STAKEHOLDERS")
    tb_align = s1.shapes.add_textbox(Inches(7.05), Inches(4.9), Inches(5.2), Inches(2.0))
    tf_align = tb_align.text_frame
    tf_align.word_wrap = True
    stakeholders = [
        ("Telangana Integrated Command & Control Centre", "Direct integration with Banjara Hills multi-agency video wall & Dial 112 CAP webhooks."),
        ("Hyderabad City Police & TG-QUEST Units", "Calibrated for Hussain Sagar & Tank Bund patrol drone squadrons."),
        ("Bureau of Police Research and Development (BPR&D)", "Conforming to Data on Police Organizations (DoPO) SOP framework."),
        ("Bharatiya Sakshya Adhiniyam, 2023 § 63 & § 39(2)", "Full statutory compliance for court electronic evidence admissibility.")
    ]
    for idx, (lead, desc) in enumerate(stakeholders):
        p = tf_align.paragraphs[0] if idx == 0 else tf_align.add_paragraph()
        p.text = f"✓ {lead}"
        p.font.name = FONT_FAMILY
        p.font.size = Pt(10)
        p.font.bold = True
        p.font.color.rgb = C_AMBER
        p_desc = tf_align.add_paragraph()
        p_desc.text = f"   {desc}"
        p_desc.font.name = FONT_FAMILY
        p_desc.font.size = Pt(8.5)
        p_desc.font.color.rgb = C_SLATE
        p_desc.space_after = Pt(3)

    # =========================================================================
    # SLIDE 2: THE OPERATIONAL CRISIS (THE 3 FIELD BLIND SPOTS)
    # =========================================================================
    s2 = prs.slides.add_slide(blank_layout)
    set_slide_bg(s2)
    add_header(s2, "01", "The Problem Landscape", "The Three Critical Blind Spots of Modern Aerial Policing",
               "Police forces have deployed thousands of drones, but operational, physical, and legal blind spots cripple live execution.")

    cards_s2 = [
        ("BLIND SPOT 1: THE BRITTLE AI TRAP", C_RED, "FALSE ARRESTS", "2%", "DELHI POLICE FRT ACCURACY", [
            ("Delhi Police 2% FRT Reality", "Delhi Police admitted ~2% facial recognition accuracy in High Court; NIST confirms oblique pitch (>45°) severely degrades matching."),
            ("Aerial Distance & Motion Blur", "Drones flying at 30-80m capture sub-40px, low-contrast faces that force standard FRT (ArcFace) into hallucinated false arrests."),
            ("Constitutional Privacy Overreach", "Streaming unblurred civilian faces creates mass surveillance and severe constitutional proportionality challenges under the DPDP Act.")
        ]),
        ("BLIND SPOT 2: THE PHYSICAL CROWD GAP", C_AMBER, "CROWD CRUSHES", "3,253", "STAMPEDE DEATHS (2001-2024)", [
            ("3,253 Stampede Fatalities", "Over 3,253 lives lost in stampedes; crowd collapse begins invisibly when physical density hits 4.0 to 5.0 persons/m²."),
            ("Lagging Academic Density CNNs", "Models like CSRNet (3.92 FPS) and DA-Net (2.52 FPS) lag far behind live drone motion, failing to warn commanders in time."),
            ("4G/5G Cellular Choke", "At mega-events (Medaram, Yatras), public mobile network congestion stalls video streams, leaving command walls completely blacked out.")
        ]),
        ("BLIND SPOT 3: THE EVIDENTIARY CLIFF", C_CYAN, "LEGAL INADMISSIBILITY", "100%", "BSA 2023 SEC 63 MANDATE", [
            ("BSA 2023 Section 63 Mandate", "Bharatiya Sakshya Adhiniyam, 2023 § 63 explicitly demands tamper-proof SHA-256 hash digests and device serial audit trails."),
            ("The USB Drag-and-Drop Error", "Station officers transferring drone clips via USB drives or messaging apps mutate file hashes and strip metadata."),
            ("Thrown Out of Court", "Crucial aerial video evidence is routinely rejected by trial courts due to broken cryptographic chain-of-custody.")
        ])
    ]

    for idx, (col_title, col_color, badge, stat_num, stat_sub, points) in enumerate(cards_s2):
        cx = Inches(0.8 + idx * 4.0)
        create_card(s2, cx, Inches(1.8), Inches(3.75), Inches(5.3), col_title, C_ICE, col_color, badge)

        # Stat Callout Box
        sbox = s2.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, cx + Inches(0.2), Inches(2.45), Inches(3.35), Inches(0.85))
        sbox.fill.solid()
        sbox.fill.fore_color.rgb = C_CARD_INNER
        sbox.line.color.rgb = col_color
        sbox.line.width = Pt(1)
        tf_sb = sbox.text_frame
        tf_sb.vertical_anchor = MSO_ANCHOR.MIDDLE
        p_sn = tf_sb.paragraphs[0]
        p_sn.text = stat_num
        p_sn.font.name = FONT_FAMILY
        p_sn.font.size = Pt(22)
        p_sn.font.bold = True
        p_sn.font.color.rgb = col_color
        p_sn.alignment = PP_ALIGN.CENTER
        p_sl = tf_sb.add_paragraph()
        p_sl.text = stat_sub
        p_sl.font.name = FONT_FAMILY
        p_sl.font.size = Pt(8.5)
        p_sl.font.bold = True
        p_sl.font.color.rgb = C_LIGHT_SLATE
        p_sl.alignment = PP_ALIGN.CENTER

        # Bullet List
        tb_c = s2.shapes.add_textbox(cx + Inches(0.2), Inches(3.45), Inches(3.35), Inches(3.5))
        tf_c = tb_c.text_frame
        tf_c.word_wrap = True
        for p_idx, (h, b) in enumerate(points):
            p1 = tf_c.paragraphs[0] if p_idx == 0 else tf_c.add_paragraph()
            p1.text = f"• {h}"
            p1.font.name = FONT_FAMILY
            p1.font.size = Pt(10)
            p1.font.bold = True
            p1.font.color.rgb = C_WHITE
            p1.space_after = Pt(1)

            p2 = tf_c.add_paragraph()
            p2.text = b
            p2.font.name = FONT_FAMILY
            p2.font.size = Pt(8.5)
            p2.font.color.rgb = C_SLATE
            p2.space_after = Pt(5)

    # =========================================================================
    # SLIDE 3: THE SOLUTION — GARUDASENSE OPERATING SYSTEM
    # =========================================================================
    s3 = prs.slides.add_slide(blank_layout)
    set_slide_bg(s3)
    add_header(s3, "02", "System Paradigm", "GarudaSense: The Edge-to-Courtroom Aerial Operating System",
               "A unified, local-first intelligence architecture that solves accuracy, crowd safety, bandwidth, and legal proof simultaneously.")

    # Core Value Banner
    banner = s3.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(1.8), Inches(11.733), Inches(0.95))
    banner.fill.solid()
    banner.fill.fore_color.rgb = C_CARD_INNER
    banner.line.color.rgb = C_CYAN
    banner.line.width = Pt(1.5)
    tf_b = banner.text_frame
    tf_b.vertical_anchor = MSO_ANCHOR.MIDDLE
    p_b1 = tf_b.paragraphs[0]
    p_b1.text = "THE CORE ARCHITECTURAL PRINCIPLE: 'HONEST & ADMISSIBLE AI'"
    p_b1.font.name = FONT_FAMILY
    p_b1.font.size = Pt(11)
    p_b1.font.bold = True
    p_b1.font.color.rgb = C_CYAN
    p_b2 = tf_b.add_paragraph()
    p_b2.text = "GarudaSense explicitly refuses to guess. If camera pitch is steep (>45°), it suppresses FRT and activates OSNet Re-ID; if 4G drops, it cuts video and pushes <10 KB/s GeoJSON; if evidence is sealed, it cryptographically commits the volatile bitstream in RAM."
    p_b2.font.name = FONT_FAMILY
    p_b2.font.size = Pt(9.5)
    p_b2.font.color.rgb = C_LIGHT_SLATE

    # 3 Pillar Containers
    pillars = [
        ("PILLAR 01: QUALITY-GATED MULTIMODAL AI", C_CYAN, "VISION STACK", [
            ("Face Quality Gate", "Evaluates resolution (≥40px), motion blur (Laplacian ≥65), and gimbal pitch (|θ| ≤45°)."),
            ("Zero False-Positive FRT", "Explicitly suppresses facial matching on steep aerial crops to prevent innocent civilian profiling."),
            ("OSNet + HSV Appearance", "Handoff to OSNet-x0.25 Re-ID and HSV clothing descriptors (Upper/Lower/Bag) for oblique tracking.")
        ]),
        ("PILLAR 02: SPATIAL PHYSICS & CROWD CRUSH WARNING", C_AMBER, "PHYSICS STACK", [
            ("Planar Homography GIS", "Translates camera frustum to ground meters using drone altitude (m) and gimbal pitch (deg)."),
            ("Farneback Optical Flow", "Computes fluid angular turbulence (std dev) to detect opposing pedestrian counter-streams."),
            ("Pre-Asphyxia Alerts", "Issues GIS alerts at ≥3.5/m² (Amber) and ≥4.5/m² (Red Crush) with automated exit diversion routing.")
        ]),
        ("PILLAR 03: ZERO-TOUCH BSA-2023 FORENSIC VAULT", C_GREEN, "LEGAL STACK", [
            ("30s Volatile RAM Buffer", "Rolling ring buffer captures pre/post incident evidence in RAM without persistent disk leaks."),
            ("Chained SHA-256 Merkle Tree", "Hashes frames at ingestion and chains roots with device MAC for unbroken provenance."),
            ("Automated Court PDF", "One-click generation of court-formatted Section 63(4) Part A (Custodian) & Part B (Expert) certificates.")
        ])
    ]

    for idx, (p_title, p_color, p_badge, items) in enumerate(pillars):
        px = Inches(0.8 + idx * 4.0)
        create_card(s3, px, Inches(2.95), Inches(3.75), Inches(4.15), p_title, C_ICE, p_color, p_badge)
        tb_p = s3.shapes.add_textbox(px + Inches(0.2), Inches(3.55), Inches(3.35), Inches(3.4))
        tf_p = tb_p.text_frame
        tf_p.word_wrap = True
        for i_idx, (head, desc) in enumerate(items):
            p1 = tf_p.paragraphs[0] if i_idx == 0 else tf_p.add_paragraph()
            p1.text = f"• {head}"
            p1.font.name = FONT_FAMILY
            p1.font.size = Pt(10)
            p1.font.bold = True
            p1.font.color.rgb = C_WHITE
            p1.space_after = Pt(1)

            p2 = tf_p.add_paragraph()
            p2.text = desc
            p2.font.name = FONT_FAMILY
            p2.font.size = Pt(8.5)
            p2.font.color.rgb = C_SLATE
            p2.space_after = Pt(6)

    # =========================================================================
    # SLIDE 4: COMPETITIVE SCORECARD
    # =========================================================================
    s4 = prs.slides.add_slide(blank_layout)
    set_slide_bg(s4)
    add_header(s4, "03", "Competitive Benchmark", "Unmatched Operational Capability Across 6 Key Dimensions",
               "Comparing GarudaSense against existing drone hardware, legacy CCTV analytics, and academic AI research.")

    rows = 7
    cols = 5
    table_shape = s4.shapes.add_table(rows, cols, Inches(0.8), Inches(1.8), Inches(11.733), Inches(5.1))
    t = table_shape.table
    t.columns[0].width = Inches(3.1)
    t.columns[1].width = Inches(2.1)
    t.columns[2].width = Inches(2.1)
    t.columns[3].width = Inches(2.1)
    t.columns[4].width = Inches(2.333)

    table_data = [
        ["OPERATIONAL CAPABILITY", "RAW DRONE VIDEO\n(ideaForge / DJI)", "LEGACY CCTV AI\n(Milestone/Honeywell)", "ACADEMIC DENSITY\n(CSRNet / DA-Net)", "GARUDASENSE\n(Hacksmiths United)"],
        ["Inference Throughput", "0 FPS (Raw Streaming)", "5-10 FPS (Static Angle)", "2.5 - 3.9 FPS (Lagging)", "≥ 15 FPS (Real-Time Edge)"],
        ["Oblique Pitch (>45°) Match", "N/A (Human Eyeball)", "Fails (High False Positives)", "N/A (Density Only)", "Quality-Gated Re-ID (0 False Pos)"],
        ["4G/5G Network Drop Survival", "Stream Dies / Blacks Out", "Cloud Connection Halts", "Cloud Server Dependent", "Low-BW <10 KB/s GeoJSON Mode"],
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
            p.font.name = FONT_FAMILY
            p.font.size = Pt(9.5 if r_idx > 0 else 10)

            if r_idx == 0:
                cell.fill.solid()
                cell.fill.fore_color.rgb = RGBColor(16, 26, 44)
                p.font.bold = True
                p.font.color.rgb = C_CYAN if c_idx == 4 else C_WHITE
                p.alignment = PP_ALIGN.CENTER if c_idx > 0 else PP_ALIGN.LEFT
            else:
                cell.fill.solid()
                if c_idx == 4:
                    cell.fill.fore_color.rgb = RGBColor(18, 44, 76)
                    p.font.bold = True
                    p.font.color.rgb = C_GREEN if ("≥" in cell_value or "Quality-Gated" in cell_value or "Low-BW" in cell_value or "Automated" in cell_value or "RAM" in cell_value or "Altitude" in cell_value) else C_WHITE
                else:
                    cell.fill.fore_color.rgb = RGBColor(12, 19, 34) if r_idx % 2 == 0 else RGBColor(16, 24, 42)
                    p.font.color.rgb = C_SLATE if c_idx > 0 else C_WHITE
                p.alignment = PP_ALIGN.CENTER if c_idx > 0 else PP_ALIGN.LEFT

    # =========================================================================
    # SLIDE 5: DETERMINISTIC 4-TIER TECHNICAL ARCHITECTURE
    # =========================================================================
    s5 = prs.slides.add_slide(blank_layout)
    set_slide_bg(s5)
    add_header(s5, "04", "System Engineering", "Deterministic 4-Tier Edge-to-Command Pipeline",
               "Designed for 100% offline resilience on existing police patrol laptops and edge hardware without external cloud APIs.")

    tiers = [
        ("TIER 1: AIRBORNE EDGE WORKER", C_CYAN, "EDGE WORKER", [
            ("Adaptive CV Engine", "YOLOv8s + ByteTrack pedestrian tracking with automatic OpenCV HOG/MOG2 CPU fallback."),
            ("Face Quality Gate", "Instant geometric & sharpness checks (size ≥40px, Laplacian ≥65, pitch |θ| ≤45°)."),
            ("Re-ID & Privacy Filter", "OSNet-x0.25 appearance + HSV histograms; RAM Gaussian blurring on all non-targets."),
            ("Volatile Buffer Ring", "Rolling 450-frame RAM ring buffer (~30s at 15 FPS) with per-frame SHA-256 hashing.")
        ]),
        ("TIER 2: FASTAPI GATEWAY (:8000)", C_GREEN, "COMMAND API", [
            ("10-15 Hz WebSocket Stream", "Real-time telemetry packet distribution with dynamic base64/GeoJSON payload routing."),
            ("Adaptive Low-BW Engine", "Drops video frames on 4G congestion; maintains sub-10 KB/s vector telemetry stream."),
            ("Planar Homography Engine", "Converts camera frustum to WGS84 GeoJSON polygons & ground meter density."),
            ("Statutory PDF Engine", "ReportLab generator creating legal Section 63(4) certificates within 120 milliseconds.")
        ]),
        ("TIER 3: CRYPTOGRAPHIC VAULT & DB", C_AMBER, "FORENSIC CORE", [
            ("Chained Merkle Ledger", "Merkle root computed across volatile frames and hashed with hardware serial/MAC."),
            ("Zero-Leak In-Memory Lock", "Seals incident clips upon alert trigger without exposing raw unencrypted footage."),
            ("Statutory Legal Purpose Gate", "Enforces mandatory mission authorization codes (BNSS §144 / Police Act)."),
            ("Tamper Verification Service", "Instant bit-level hash comparison verifying authenticity or flagging tampering.")
        ]),
        ("TIER 4: TGICCC COMMAND CONSOLE (:5173)", C_WHITE, "TACTICAL UI", [
            ("Left Feed Pane (45%)", "Live privacy-filtered video, Quality Gate status pill, Recharts crowd density sparkline."),
            ("Right Map Pane (55%)", "MapLibre GL JS WGS84 GIS, drone FOV trapezoid, heat sectors, and exit diversion vector."),
            ("HITL Decision Drawer", "Human-in-the-Loop alert confirmation queue preventing autonomous police actions."),
            ("Judicial Audit Modal", "Interactive tool for court examiners to test intact vs modified files on the fly.")
        ])
    ]

    for idx, (t_title, t_color, t_badge, t_items) in enumerate(tiers):
        tx = Inches(0.8 + idx * 3.0)
        create_card(s5, tx, Inches(1.8), Inches(2.8), Inches(5.2), t_title, C_ICE, t_color, t_badge)
        tb_t = s5.shapes.add_textbox(tx + Inches(0.18), Inches(2.4), Inches(2.44), Inches(4.5))
        tf_t = tb_t.text_frame
        tf_t.word_wrap = True
        for i_idx, (h, b) in enumerate(t_items):
            p1 = tf_t.paragraphs[0] if i_idx == 0 else tf_t.add_paragraph()
            p1.text = f"• {h}"
            p1.font.name = FONT_FAMILY
            p1.font.size = Pt(9.5)
            p1.font.bold = True
            p1.font.color.rgb = C_WHITE
            p1.space_after = Pt(1)

            p2 = tf_t.add_paragraph()
            p2.text = b
            p2.font.name = FONT_FAMILY
            p2.font.size = Pt(8.5)
            p2.font.color.rgb = C_SLATE
            p2.space_after = Pt(5)

    # =========================================================================
    # SLIDE 6: CORE BREAKTHROUGH #1 — QUALITY GATE & RE-ID
    # =========================================================================
    s6 = prs.slides.add_slide(blank_layout)
    set_slide_bg(s6)
    add_header(s6, "05", "Core Breakthrough #1", "Honest Multimodal Vision: The Face Quality Gate & Re-ID Cascade",
               "Eliminating dangerous aerial facial recognition hallucinations while preserving civilian privacy by design.")

    # Left Container: The Quality Gate Cascade
    create_card(s6, Inches(0.8), Inches(1.8), Inches(5.7), Inches(5.2), "THE QUALITY GATE DECISION CASCADE", C_ICE, C_CYAN, "HONEST AI")
    tb_q = s6.shapes.add_textbox(Inches(1.05), Inches(2.4), Inches(5.2), Inches(4.4))
    tf_q = tb_q.text_frame
    tf_q.word_wrap = True

    gate_steps = [
        ("Step 1: Face Crop Geometry Check (≥ 40x40 px)", "Bounding crop must be ≥ 40x40 pixels. If sub-40px, FRT is immediately suppressed to prevent low-resolution false matches."),
        ("Step 2: Aerial Gimbal Pitch Verification (|θ| ≤ 45°)", "Gimbal pitch must satisfy |θ| ≤ 45°. At oblique angles (>45°), NIST benchmarks prove frontal FRT collapses. GarudaSense suppresses FRT automatically."),
        ("Step 3: Laplacian Motion Blur Score (≥ 65.0)", "Evaluates variance of the Laplacian filter. If blur variance < 65.0, motion blur suppression triggers to prevent blurred misidentifications."),
        ("Step 4: Transparent Tactical Handoff to Re-ID", "If Quality Gate FAILS: System logs 'FRT Suppressed' and seamlessly routes target tracking to OSNet appearance Re-ID + HSV garment histograms."),
        ("Step 5: Multimodal Fusion When Criteria Pass", "If Quality Gate PASSES: System activates combined ArcFace + OSNet deep multimodal verification for high-confidence identification.")
    ]

    for idx, (h, b) in enumerate(gate_steps):
        p1 = tf_q.paragraphs[0] if idx == 0 else tf_q.add_paragraph()
        p1.text = f"{idx+1}. {h}"
        p1.font.name = FONT_FAMILY
        p1.font.size = Pt(10)
        p1.font.bold = True
        p1.font.color.rgb = C_CYAN if idx == 3 else C_WHITE
        p1.space_after = Pt(1)

        p2 = tf_q.add_paragraph()
        p2.text = b
        p2.font.name = FONT_FAMILY
        p2.font.size = Pt(8.5)
        p2.font.color.rgb = C_SLATE
        p2.space_after = Pt(4)

    # Right Container: Appearance Re-ID & Privacy-by-Design
    create_card(s6, Inches(6.8), Inches(1.8), Inches(5.733), Inches(5.2), "APPEARANCE RE-ID & PRIVACY PRESERVATION", C_ICE, C_GREEN, "PRIVACY BY DESIGN")
    tb_r = s6.shapes.add_textbox(Inches(7.05), Inches(2.4), Inches(5.2), Inches(4.4))
    tf_r = tb_r.text_frame
    tf_r.word_wrap = True

    reid_features = [
        ("OSNet-x0.25 Lightweight Person Re-ID", "Omni-Scale network extracts structural person appearance embeddings across varying scales, working reliably even when faces are occluded."),
        ("HSV Upper & Lower Clothing Histograms", "Computes calibrated hue, saturation, and value color profiles for upper garments, lower garments, and accessories (backpacks, caps)."),
        ("Privacy-by-Design RAM Blurring", "Before any frame is streamed to the dashboard or stored in buffer, all non-target civilian bystander faces undergo Gaussian blur (31x31 kernel) directly in volatile RAM."),
        ("Explainable Officer Verification Card", "The operator console displays exact diagnostic rationale: 'FRT Suppressed: Pitch 52° | Appearance Re-ID: 86% Match (Navy Blue Upper, Black Denim Lower)'. No black-box decisions.")
    ]

    for idx, (h, b) in enumerate(reid_features):
        p1 = tf_r.paragraphs[0] if idx == 0 else tf_r.add_paragraph()
        p1.text = f"✓ {h}"
        p1.font.name = FONT_FAMILY
        p1.font.size = Pt(10)
        p1.font.bold = True
        p1.font.color.rgb = C_GREEN
        p1.space_after = Pt(1)

        p2 = tf_r.add_paragraph()
        p2.text = b
        p2.font.name = FONT_FAMILY
        p2.font.size = Pt(8.5)
        p2.font.color.rgb = C_SLATE
        p2.space_after = Pt(6)

    # =========================================================================
    # SLIDE 7: CORE BREAKTHROUGH #2 — CROWD PHYSICS & GIS
    # =========================================================================
    s7 = prs.slides.add_slide(blank_layout)
    set_slide_bg(s7)
    add_header(s7, "06", "Core Breakthrough #2", "Crowd Physics & Spatial Homography Early Warning",
               "Real-time optical flow fluid dynamics and perspective ground calibration to detect crowd crush conditions before tragedy.")

    cards_s7 = [
        ("ALTITUDE-CALIBRATED HOMOGRAPHY", C_CYAN, "PERSPECTIVE GIS", [
            ("Perspective Ground Frustum", "Projects camera horizontal (65°) and vertical (40°) FOV onto WGS84 ground plane using drone altitude (m) and pitch angle (deg)."),
            ("True Physical Area (m²)", "Calculates true ground square meters: d_center = alt / tan(|pitch|). Detections converted to exact GPS coordinates."),
            ("Real-World Density Metric", "Computes true persons/m² instead of 2D pixel density: Density = Person Count / Ground Area m².")
        ]),
        ("FARNEBACK OPTICAL FLOW DIVERGENCE", C_AMBER, "FLUID DYNAMICS", [
            ("Fluid Dynamics Modeling", "Dense polynomial expansion optical flow tracks directional crowd velocity vectors at 15 FPS without heavy deep CNN lag."),
            ("Opposing-Stream Detection", "Measures angular standard deviation of flow vectors. High angular divergence indicates opposing crowd streams colliding."),
            ("Compressive Asphyxia Warning", "Triggers Red Alert at ≥ 4.5 persons/m² (or ≥ 3.8/m² with angular std > 1.6), providing 3-5 minutes of early warning.")
        ]),
        ("TACTICAL GEOSPATIAL MAP & EVACUATION", C_GREEN, "EVACUATION ROUTING", [
            ("MapLibre GL JS Integration", "Renders moving drone marker, camera FOV polygon, and tracked pedestrian markers in real-time onto offline vector basemaps."),
            ("Dynamic Sector Heat Polygons", "Highlights congested bottleneck zones in Amber (≥3.5/m²) and critical crush hazard zones in Red (≥4.5/m²)."),
            ("Exit Diversion Vector Routing", "Automatically calculates and overlays directional green diversion arrows pointing ground police to the nearest clear exit corridor.")
        ])
    ]

    for idx, (col_title, col_color, badge, items) in enumerate(cards_s7):
        cx = Inches(0.8 + idx * 4.0)
        create_card(s7, cx, Inches(1.8), Inches(3.75), Inches(5.2), col_title, C_ICE, col_color, badge)
        tb_c = s7.shapes.add_textbox(cx + Inches(0.2), Inches(2.4), Inches(3.35), Inches(4.5))
        tf_c = tb_c.text_frame
        tf_c.word_wrap = True
        for i_idx, (h, b) in enumerate(items):
            p1 = tf_c.paragraphs[0] if i_idx == 0 else tf_c.add_paragraph()
            p1.text = f"• {h}"
            p1.font.name = FONT_FAMILY
            p1.font.size = Pt(10)
            p1.font.bold = True
            p1.font.color.rgb = C_WHITE
            p1.space_after = Pt(1)

            p2 = tf_c.add_paragraph()
            p2.text = b
            p2.font.name = FONT_FAMILY
            p2.font.size = Pt(8.5)
            p2.font.color.rgb = C_SLATE
            p2.space_after = Pt(7)

    # =========================================================================
    # SLIDE 8: CORE BREAKTHROUGH #3 — BSA-2023 FORENSIC VAULT
    # =========================================================================
    s8 = prs.slides.add_slide(blank_layout)
    set_slide_bg(s8)
    add_header(s8, "07", "Core Breakthrough #3", "BSA 2023 Section 63 Digital Evidence Vault & Tamper Proofing",
               "Automating judicial electronic admissibility from edge volatile RAM to court-admissible forensic certificates.")

    # Left Container: Statutory Legal Framework
    create_card(s8, Inches(0.8), Inches(1.8), Inches(5.7), Inches(5.2), "THE BSA 2023 SECTION 63 MANDATE", C_ICE, C_AMBER, "STATUTORY AUDIT")
    tb_b = s8.shapes.add_textbox(Inches(1.05), Inches(2.4), Inches(5.2), Inches(4.4))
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
        p1.font.name = FONT_FAMILY
        p1.font.size = Pt(10)
        p1.font.bold = True
        p1.font.color.rgb = C_AMBER
        p1.space_after = Pt(1)

        p2 = tf_b.add_paragraph()
        p2.text = b
        p2.font.name = FONT_FAMILY
        p2.font.size = Pt(8.5)
        p2.font.color.rgb = C_SLATE
        p2.space_after = Pt(7)

    # Right Container: GarudaSense Cryptographic Vault Engine
    create_card(s8, Inches(6.8), Inches(1.8), Inches(5.733), Inches(5.2), "GARUDASENSE CRYPTOGRAPHIC VAULT ENGINE", C_ICE, C_CYAN, "CHAIN OF CUSTODY")
    tb_v = s8.shapes.add_textbox(Inches(7.05), Inches(2.4), Inches(5.2), Inches(4.4))
    tf_v = tb_v.text_frame
    tf_v.word_wrap = True

    vault_steps = [
        ("30-Second Volatile RAM Buffer", "Ingests 450 frames in a FIFO ring buffer. No unencrypted video is saved to disk until an incident is sealed by the officer."),
        ("Chained SHA-256 Merkle Root", "Computes Merkle root across frame hashes: Chain Hash = SHA256(Prev_Hash : Merkle_Root : Device_MAC). Forms an unbroken blockchain-style anchor."),
        ("ReportLab Court PDF Generator", "Auto-compiles court-formatted Section 63(4) Part A & Part B certificates complete with hash tables, frame bounds, and digital signature blocks in <120ms."),
        ("Judicial Tamper Verification Endpoint", "Judges and defense attorneys can test candidate video files against /api/v1/evidence/verify — instantly proves bit-level authenticity (VERIFIED_INTACT) or detects even a 1-byte edit (TAMPERING_DETECTED).")
    ]

    for idx, (h, b) in enumerate(vault_steps):
        p1 = tf_v.paragraphs[0] if idx == 0 else tf_v.add_paragraph()
        p1.text = f"✓ {h}"
        p1.font.name = FONT_FAMILY
        p1.font.size = Pt(10)
        p1.font.bold = True
        p1.font.color.rgb = C_CYAN
        p1.space_after = Pt(1)

        p2 = tf_v.add_paragraph()
        p2.text = b
        p2.font.name = FONT_FAMILY
        p2.font.size = Pt(8.5)
        p2.font.color.rgb = C_SLATE
        p2.space_after = Pt(5)

    # =========================================================================
    # SLIDE 9: VALIDATION & 3-MINUTE WINNING DEMO SCRIPT
    # =========================================================================
    s9 = prs.slides.add_slide(blank_layout)
    set_slide_bg(s9)
    add_header(s9, "08", "Verification & Live Execution", "Target Engineering Benchmarks & 3-Minute Live Demo Flow",
               "Rigorously validated against VisDrone2019, DroneCrowd, and calibrated Hyderabad Tank Bund telemetry.")

    # Left Container: Engineering Benchmarks
    create_card(s9, Inches(0.8), Inches(1.8), Inches(5.7), Inches(5.2), "QUANTITATIVE BENCHMARK TARGETS", C_ICE, C_GREEN, "VALIDATED TARGETS")
    tb_m = s9.shapes.add_textbox(Inches(1.05), Inches(2.4), Inches(5.2), Inches(4.4))
    tf_m = tb_m.text_frame
    tf_m.word_wrap = True

    metrics = [
        ("Inference Throughput (CPU Laptop)", "≥ 15.0 FPS end-to-end (4x faster than CSRNet's 3.92 FPS academic baseline)."),
        ("False Positive Control (Steep Pitch)", "0 unflagged face matches when pitch > 45° or crop < 40px (100% Quality Gate enforcement)."),
        ("Crush Early-Warning Latency", "< 1.5 seconds from crossing ≥ 4.5 persons/m² threshold to GIS alert display."),
        ("4G Congestion Bandwidth Footprint", "Drops from ~350 KB/s HD video to < 10 KB/s GeoJSON vectors (>95% bandwidth reduction)."),
        ("Forensic Tamper Detection Rate", "100% deterministic detection of single-byte alterations via SHA-256 Merkle root verification.")
    ]

    for idx, (h, b) in enumerate(metrics):
        p1 = tf_m.paragraphs[0] if idx == 0 else tf_m.add_paragraph()
        p1.text = f"• {h}:"
        p1.font.name = FONT_FAMILY
        p1.font.size = Pt(10)
        p1.font.bold = True
        p1.font.color.rgb = C_WHITE
        p1.space_after = Pt(1)

        p2 = tf_m.add_paragraph()
        p2.text = b
        p2.font.name = FONT_FAMILY
        p2.font.size = Pt(8.5)
        p2.font.color.rgb = C_GREEN if "100%" in b or ">95%" in b or "4x" in b or "≥" in b else C_SLATE
        p2.space_after = Pt(5)

    # Right Container: 3-Minute Live Demo Script
    create_card(s9, Inches(6.8), Inches(1.8), Inches(5.733), Inches(5.2), "THE 3-MINUTE JUDGE DEMO STORYLINE", C_ICE, C_CYAN, "DEMO SCRIPT")
    tb_s = s9.shapes.add_textbox(Inches(7.05), Inches(2.4), Inches(5.2), Inches(4.4))
    tf_s = tb_s.text_frame
    tf_s.word_wrap = True

    demo_steps = [
        ("0:00 - 0:45 | Mission Launch & Privacy Blurring", "Launch mission M-HYD-2026-01 over Hussain Sagar. Show real-time Gaussian face blurring of bystanders in volatile RAM on live video."),
        ("0:45 - 1:30 | Oblique Pitch & Honest Quality Gate", "Drone pitches to -52°: Show Quality Gate immediately suppressing FRT ('Pitch 52° > 45°') and locking suspect TRK-01 via OSNet appearance Re-ID (86% match)."),
        ("1:30 - 2:15 | Crowd Crush Alert & 4G Congestion", "Trigger crowd surge (5.5/m²): Show Red Crush Alert and exit diversion vector. Toggle 'Simulate 4G Congestion' — video halts while <10 KB/s GeoJSON continues."),
        ("2:15 - 3:00 | Human Sign-off & BSA-63 PDF Sealing", "Officer confirms alert in HITL drawer. Click 'Seal 30s Buffer' -> Instant download of official BSA-63 PDF. Open Tamper Modal and prove 1-byte tamper detection!")
    ]

    for idx, (h, b) in enumerate(demo_steps):
        p1 = tf_s.paragraphs[0] if idx == 0 else tf_s.add_paragraph()
        p1.text = f"⏱ {h}"
        p1.font.name = FONT_FAMILY
        p1.font.size = Pt(10)
        p1.font.bold = True
        p1.font.color.rgb = C_CYAN
        p1.space_after = Pt(1)

        p2 = tf_s.add_paragraph()
        p2.text = b
        p2.font.name = FONT_FAMILY
        p2.font.size = Pt(8.5)
        p2.font.color.rgb = C_SLATE
        p2.space_after = Pt(5)

    # =========================================================================
    # SLIDE 10: INSTITUTIONAL ROADMAP & DEPLOYMENT IMPACT
    # =========================================================================
    s10 = prs.slides.add_slide(blank_layout)
    set_slide_bg(s10)
    add_header(s10, "09", "Deployment & Scaling", "Telangana Police Integration & Statewide Rollout Plan",
               "Designed for plug-and-play integration with TGICCC Banjara Hills, Dial 112 CAP webhooks, and TG-QUEST drone units.")

    phases = [
        ("PHASE 1: TGICCC SANDBOX INTEGRATION", C_CYAN, "IMMEDIATE (0-3 MO)", [
            ("Live RTSP / ONVIF Ingestion", "Connect directly to existing fixed cameras and patrol drone base-stations at Hussain Sagar & Tank Bund."),
            ("Dial 112 CAP Webhooks", "Push Common Alerting Protocol (CAP) JSON triggers into the unified Hyderabad emergency dispatch console."),
            ("Zero Hardware Capex", "Runs on standard command center servers or police patrol laptops; no expensive specialized GPU clusters needed.")
        ]),
        ("PHASE 2: MEGA-EVENT FIELD DEPLOYMENTS", C_AMBER, "NEAR-TERM (3-6 MO)", [
            ("Medaram Sammakka Saralamma Jatara", "Deploy alongside TG-QUEST tethered drones over Asia's largest tribal gathering (over 1.5 crore pilgrims)."),
            ("Ganesh Nimajjanam & Muharram Processions", "Monitor high-friction choke points along Tank Bund and Charminar with automated opposing-stream crush alerts."),
            ("Tethered Aerial Surveillance", "Provides continuous 24/7 crowd density monitoring without battery swap interruptions.")
        ]),
        ("PHASE 3: STATEWIDE CCTNS & ICJS ADMISSIBILITY", C_GREEN, "SCALE (6-12 MO)", [
            ("Station-Level BSA-63 Sealing", "Equip drone pilots across all Telangana commissionerates with standardized 1-click Section 63 certificate export."),
            ("Interoperable Criminal Justice System (ICJS)", "Direct digital evidence bundling into court prosecution dossiers, preventing dismissal of aerial footage."),
            ("National BPR&D Bluebook Standard", "Propose GarudaSense Face Quality Gate & Merkle Vault as the standard BPR&D blueprint for aerial policing in India.")
        ])
    ]

    for idx, (p_title, p_color, p_badge, items) in enumerate(phases):
        px = Inches(0.8 + idx * 4.0)
        create_card(s10, px, Inches(1.8), Inches(3.75), Inches(5.2), p_title, C_ICE, p_color, p_badge)
        tb_p = s10.shapes.add_textbox(px + Inches(0.2), Inches(2.4), Inches(3.35), Inches(4.5))
        tf_p = tb_p.text_frame
        tf_p.word_wrap = True
        for i_idx, (h, b) in enumerate(items):
            p1 = tf_p.paragraphs[0] if i_idx == 0 else tf_p.add_paragraph()
            p1.text = f"• {h}"
            p1.font.name = FONT_FAMILY
            p1.font.size = Pt(10)
            p1.font.bold = True
            p1.font.color.rgb = C_WHITE
            p1.space_after = Pt(1)

            p2 = tf_p.add_paragraph()
            p2.text = b
            p2.font.name = FONT_FAMILY
            p2.font.size = Pt(8.5)
            p2.font.color.rgb = C_SLATE
            p2.space_after = Pt(7)

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    prs.save(output_path)
    print(f"World-class presentation successfully generated at {output_path} (10 slides).")

if __name__ == "__main__":
    out_file = "deliverables/GarudaSense_CipherCop2026_Hacksmiths_United.pptx"
    build_presentation(out_file)
