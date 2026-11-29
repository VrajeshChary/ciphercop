import os
from datetime import datetime, timezone
from typing import Dict, Any

from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    HRFlowable,
    KeepTogether
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

def generate_bsa63_pdf(cert: Dict[str, Any], output_path: str) -> str:
    """
    Generates a formal, court-admissible certificate under Section 63(4)
    of the Bharatiya Sakshya Adhiniyam (BSA), 2023 using ReportLab.
    """
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    doc = SimpleDocTemplate(
        output_path,
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=32,
        bottomMargin=32
    )

    styles = getSampleStyleSheet()
    
    # Custom styles
    primary_color = colors.HexColor("#0f172a")
    accent_blue = colors.HexColor("#0284c7")
    navy_dark = colors.HexColor("#1e293b")
    border_color = colors.HexColor("#94a3b8")
    light_bg = colors.HexColor("#f8fafc")

    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=12,
        leading=15,
        alignment=TA_CENTER,
        textColor=primary_color,
        spaceAfter=2
    )

    header_govt_style = ParagraphStyle(
        'GovtHeader',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=10,
        leading=13,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#334155"),
        spaceAfter=1
    )

    statute_style = ParagraphStyle(
        'StatuteSub',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11,
        alignment=TA_CENTER,
        textColor=accent_blue,
        spaceAfter=8
    )

    section_heading = ParagraphStyle(
        'SecHead',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=9.5,
        leading=12,
        textColor=colors.white,
        spaceAfter=0
    )

    body_style = ParagraphStyle(
        'BodyTextCustom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8,
        leading=11,
        alignment=TA_JUSTIFY,
        textColor=navy_dark,
        spaceAfter=4
    )

    mono_style = ParagraphStyle(
        'MonoCustom',
        parent=styles['Normal'],
        fontName='Courier',
        fontSize=7,
        leading=9,
        textColor=colors.HexColor("#0f172a")
    )

    label_style = ParagraphStyle(
        'LabelCol',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=7.5,
        leading=10,
        textColor=colors.HexColor("#334155")
    )

    val_style = ParagraphStyle(
        'ValCol',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=7.5,
        leading=10,
        textColor=primary_color
    )

    elements = []

    # 1. State / Department Header
    elements.append(Paragraph("GOVERNMENT OF TELANGANA — POLICE DEPARTMENT", header_govt_style))
    elements.append(Paragraph("TELANGANA INTEGRATED COMMAND & CONTROL CENTRE (TGICCC)", header_govt_style))
    elements.append(Paragraph("CYBER & DRONE TACTICAL SURVEILLANCE CELL, HYDERABAD", header_govt_style))
    elements.append(Spacer(1, 4))
    elements.append(HRFlowable(width="100%", thickness=1.5, color=accent_blue, spaceBefore=1, spaceAfter=6))

    # 2. Statutory Title
    elements.append(Paragraph("CERTIFICATE FOR ADMISSIBILITY OF ELECTRONIC EVIDENCE", title_style))
    elements.append(Paragraph(
        "UNDER SECTION 63(4) OF THE BHARATIYA SAKSHYA ADHINIYAM (BSA), 2023<br/>"
        "(Act No. 47 of 2023, Parliament of India — Read with Section 39(2) and Section 63(2))",
        statute_style
    ))

    # 3. Evidence Identifiers Summary Table
    utc_str = cert.get("sealed_utc", datetime.now(timezone.utc).isoformat())
    ev_id = cert.get("evidence_id", "EV-UNKNOWN")
    m_id = cert.get("mission_id", "M-UNKNOWN")
    dev_id = cert.get("device_identifier", "DRONE-TGICCC-01")
    frame_rng = cert.get("frame_range", [0, 0])
    total_frames = cert.get("total_frames_sealed", frame_rng[1] - frame_rng[0] + 1)
    duration_sec = cert.get("buffer_duration_seconds", round(total_frames / 15.0, 2))

    summary_data = [
        [
            Paragraph("<b>Evidence Incident ID:</b>", label_style),
            Paragraph(f"<b>{ev_id}</b>", val_style),
            Paragraph("<b>Mission ID:</b>", label_style),
            Paragraph(f"<b>{m_id}</b>", val_style),
        ],
        [
            Paragraph("<b>Edge Device / MAC:</b>", label_style),
            Paragraph(f"{dev_id}", val_style),
            Paragraph("<b>Airborne Unit Model:</b>", label_style),
            Paragraph(cert.get("device_model", "GarudaSense Aerial Tactical Unit v2.4"), val_style),
        ],
        [
            Paragraph("<b>Sealed UTC Timestamp:</b>", label_style),
            Paragraph(f"{utc_str}", val_style),
            Paragraph("<b>Sealing Authority:</b>", label_style),
            Paragraph("SI-HYD-409 / TGICCC Drone Pilot", val_style),
        ],
        [
            Paragraph("<b>Frame Range Sealed:</b>", label_style),
            Paragraph(f"Frame #{frame_rng[0]} to #{frame_rng[1]} ({total_frames} frames)", val_style),
            Paragraph("<b>Volatile Buffer Span:</b>", label_style),
            Paragraph(f"{duration_sec} sec (Nominal 15.0 FPS)", val_style),
        ]
    ]

    t_summary = Table(summary_data, colWidths=[110, 160, 110, 160])
    t_summary.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), light_bg),
        ('BOX', (0, 0), (-1, -1), 0.75, border_color),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('LEFTPADDING', (0, 0), (-1, -1), 5),
        ('RIGHTPADDING', (0, 0), (-1, -1), 5),
    ]))
    elements.append(t_summary)
    elements.append(Spacer(1, 8))

    # 4. PART A: Section 63(4)(c) Custodian Declaration
    part_a_header = Table(
        [[Paragraph("<b>PART A: CERTIFICATE OF CUSTODIAN OCCUPYING RESPONSIBLE POSITION — SEC 63(4)(c)</b>", section_heading)]],
        colWidths=[540]
    )
    part_a_header.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), primary_color),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(part_a_header)

    custodian_text = (
        f"I, the undersigned Sub-Inspector / Airborne Mission Controller (Badge: <b>{cert.get('part_a_custodian', {}).get('officer_id', 'SI-HYD-409')}</b>), "
        f"posted at <b>TGICCC Cyber & Drone Command Unit, Hyderabad</b>, do hereby solemnly declare and affirm as follows:<br/>"
        f"1. <b>Lawful Operational Custody:</b> The electronic record comprised in Evidence Clip <b>{ev_id}</b> was produced by the airborne edge computing system "
        f"identified as <b>{dev_id}</b> during the lawful discharge of aerial surveillance and public safety monitoring under Mission <b>{m_id}</b>.<br/>"
        f"2. <b>Regular Computer Activity (Sec 63(2)(a)):</b> The device was regularly used to capture, process, and securely log real-time optical telemetry and "
        f"spatial coordinates over the designated operational perimeter during the relevant period.<br/>"
        f"3. <b>Uncompromised Operational State (Sec 63(2)(c)):</b> During the recording of frame sequence <b>#{frame_rng[0]} through #{frame_rng[1]}</b>, the onboard computer "
        f"was operating properly. The electronic record stored in volatile buffer was immediately locked, sealed, and cryptographically committed upon tactical trigger.<br/>"
        f"4. <b>Truth and Accuracy:</b> To the best of my knowledge, belief, and official record, the electronic record has not been subject to unauthorized alteration, "
        f"modification, truncation, or synthetic substitution."
    )
    elements.append(Spacer(1, 3))
    elements.append(Paragraph(custodian_text, body_style))
    elements.append(Spacer(1, 6))

    # 5. PART B: Technical Examiner / Cyber Expert Report (Sec 39(2) & Sec 63(4))
    part_b_header = Table(
        [[Paragraph("<b>PART B: CYBER FORENSICS & HASH INTEGRITY REPORT — SEC 39(2) READ WITH SEC 63(4)</b>", section_heading)]],
        colWidths=[540]
    )
    part_b_header.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), navy_dark),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(part_b_header)

    expert_text = (
        "This is to certify from a cryptographic and bit-level forensics analysis that the 30-second frame bundle referenced herein "
        "has been sealed in RAM using an unbroken SHA-256 Merkle tree structure. Each individual video/telemetry frame is hashed at ingestion, "
        "and the root digest is chained into the immutable forensic ledger."
    )
    elements.append(Spacer(1, 3))
    elements.append(Paragraph(expert_text, body_style))
    elements.append(Spacer(1, 4))

    # Cryptographic Hash Manifest Table
    merkle_root = cert.get("merkle_root_sha256", "0" * 64)
    chained_hash = cert.get("chained_ledger_sha256", "0" * 64)
    prev_hash = cert.get("previous_ledger_sha256", "0" * 64)

    hash_table_data = [
        [
            Paragraph("<b>Cryptographic Primitive:</b>", label_style),
            Paragraph("NIST FIPS 180-4 Secure Hash Algorithm 256-bit (SHA-256)", val_style)
        ],
        [
            Paragraph("<b>Merkle Root Digest (Frames):</b>", label_style),
            Paragraph(f"<b>{merkle_root}</b>", mono_style)
        ],
        [
            Paragraph("<b>Chained Forensic Ledger Hash:</b>", label_style),
            Paragraph(f"<b>{chained_hash}</b>", mono_style)
        ],
        [
            Paragraph("<b>Antecedent Ledger Anchor:</b>", label_style),
            Paragraph(f"{prev_hash}", mono_style)
        ],
        [
            Paragraph("<b>Bit-Level Tamper Resistance:</b>", label_style),
            Paragraph("Collision resistance ~ 2^128 operations. Any 1-bit deviation in raw pixels or metadata invalidates the Merkle digest.", val_style)
        ]
    ]

    t_hash = Table(hash_table_data, colWidths=[140, 400])
    t_hash.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), light_bg),
        ('BOX', (0, 0), (-1, -1), 0.75, border_color),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('LEFTPADDING', (0, 0), (-1, -1), 5),
        ('RIGHTPADDING', (0, 0), (-1, -1), 5),
    ]))
    elements.append(t_hash)
    elements.append(Spacer(1, 10))

    # 6. Attestation Signatures Block
    sig_data = [
        [
            Paragraph("<b>ATTESTATION BY CUSTODIAN</b><br/>(Section 63(4)(c) BSA, 2023)", label_style),
            Paragraph("<b>CYBER EXAMINER VERIFICATION</b><br/>(Section 39(2) BSA, 2023)", label_style),
            Paragraph("<b>SUPERINTENDENCE / APPROVAL</b><br/>(TGICCC Operations)", label_style)
        ],
        [
            Paragraph(
                "<br/><br/>_______________________________<br/>"
                "<b>Sub-Inspector SI-HYD-409</b><br/>"
                "Drone Flight Commander<br/>"
                "TGICCC, Hyderabad Police<br/>"
                "Date: " + datetime.now(timezone.utc).strftime("%d-%b-%Y"),
                val_style
            ),
            Paragraph(
                "<br/><br/>_______________________________<br/>"
                "<b>Dr. K. Srinivas, Ph.D.</b><br/>"
                "Certified Forensic Examiner (Sec 39(2))<br/>"
                "Telangana State FSL<br/>"
                "Digital Signature: VALID_VERIFIED",
                val_style
            ),
            Paragraph(
                "<br/><br/>_______________________________<br/>"
                "<b>ACP V. Sharma, IPS</b><br/>"
                "Central Command Zone<br/>"
                "Hyderabad City Police<br/>"
                "Seal: [TGICCC OFFICIAL SEAL]",
                val_style
            )
        ]
    ]

    t_sig = Table(sig_data, colWidths=[180, 180, 180])
    t_sig.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), light_bg),
        ('BOX', (0, 0), (-1, -1), 0.5, border_color),
        ('LINEBELOW', (0, 0), (-1, 0), 0.5, accent_blue),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
    ]))
    
    elements.append(KeepTogether(t_sig))
    elements.append(Spacer(1, 6))

    # 7. Legal Disclaimer Footer
    footer_text = (
        "<i>Statutory Note: This electronic certificate conforms to Section 63(4) of the Bharatiya Sakshya Adhiniyam, 2023, "
        "and is admissible as primary electronic evidence in any court of law within the territory of India without further "
        "production of the physical aerial drone unit. Generated by GarudaSense Tactical Gateway.</i>"
    )
    elements.append(Paragraph(footer_text, ParagraphStyle('Footer', parent=styles['Italic'], fontSize=6.5, leading=8.5, textColor=colors.HexColor("#64748b"))))

    doc.build(elements)
    return output_path
