import hashlib
import json
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def generate_bsa63_pdf(cert, output_path):
    """Render the stored measurements in an unsigned integrity report."""
    if isinstance(output_path, (str, Path)):
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(output_path, pagesize=letter, title="GarudaSense unsigned integrity report")
    story = [Paragraph("GarudaSense", styles["Heading2"]), Paragraph("Unsigned integrity report", styles["Title"]),
             Paragraph("Compare the SHA-256 digest of the exported bundle with the recorded digest below.", styles["BodyText"]),
             Spacer(1, 16)]
    fields = [
        ("Evidence ID", "evidence_id"), ("Mission ID", "mission_id"),
        ("Sealed at (UTC)", "sealed_utc"), ("Configured device identifier", "device_identifier"),
        ("Requested by", "requested_by"), ("First frame ingested (UTC)", "first_ingested_utc"),
        ("Last frame ingested (UTC)", "last_ingested_utc"), ("Ingest span (seconds)", "buffer_duration_seconds"),
        ("Frame sequence range", "frame_range"), ("Frames sealed", "total_frames_sealed"),
        ("Bundle size (bytes)", "raw_file_size_bytes"), ("Bundle SHA-256", "raw_file_sha256"),
        ("SHA-256 of concatenated frame digests", "merkle_root_sha256"),
        ("Previous chain digest", "previous_ledger_sha256"), ("Chain digest", "chained_ledger_sha256"),
    ]
    rows = [[Paragraph(label, styles["BodyText"]), Paragraph(escape(str(cert.get(key, "Unavailable"))), styles["BodyText"])]
            for label, key in fields]
    table = Table(rows, colWidths=[150, 310])
    table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.whitesmoke, colors.white])]))
    story.extend([table, Spacer(1, 12), Paragraph("Signature status: unsigned. This report records a local digest comparison reference.", styles["BodyText"])])
    if cert.get("custodian_notes"):
        story.append(Paragraph("Operator notes", styles["Heading3"]))
        story.append(Paragraph(escape(cert["custodian_notes"]), styles["BodyText"]))
    doc.build(story)
    return output_path


def generate_mission_aar_pdf(mission_data, output_path):
    """Render a tamper-evident TGICCC Mission After-Action Report (AAR) PDF."""
    if isinstance(output_path, (str, Path)):
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(output_path, pagesize=letter, title="TGICCC Mission After-Action Report")
    story = [
        Paragraph("TGICCC · GarudaSense Command Gateway", styles["Heading2"]),
        Paragraph("Mission After-Action Report (AAR)", styles["Title"]),
        Spacer(1, 10),
    ]

    meta_rows = [
        ("Mission ID", mission_data.get("mission_id", "Unknown")),
        ("Legal Purpose Code", mission_data.get("purpose_code", "TGICCC-SMART-SAFETY-2026")),
        ("Mission Start (UTC)", mission_data.get("started_utc", "Unavailable")),
        ("Report Exported (UTC)", mission_data.get("exported_utc", "Unavailable")),
    ]
    meta_table = Table(
        [[Paragraph(k, styles["BodyText"]), Paragraph(escape(str(v)), styles["BodyText"])] for k, v in meta_rows],
        colWidths=[150, 310],
    )
    meta_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.whitesmoke, colors.white]),
    ]))
    story.extend([meta_table, Spacer(1, 14)])

    story.append(Paragraph("Chronological Audit Trail (HITL, CAP v1.2 Dispatches & Handovers)", styles["Heading3"]))
    events = mission_data.get("events", [])
    if events:
        event_rows = [[
            Paragraph("<b>Timestamp</b>", styles["BodyText"]),
            Paragraph("<b>Type / ID</b>", styles["BodyText"]),
            Paragraph("<b>Decision / Dispatch</b>", styles["BodyText"]),
        ]]
        for ev in events:
            event_rows.append([
                Paragraph(escape(str(ev.get("timestamp", ""))), styles["BodyText"]),
                Paragraph(escape(str(ev.get("type_id", ""))), styles["BodyText"]),
                Paragraph(escape(str(ev.get("summary", ""))), styles["BodyText"]),
            ])
        ev_table = Table(event_rows, colWidths=[125, 130, 205])
        ev_table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.white]),
        ]))
        story.append(ev_table)
    else:
        story.append(Paragraph("No HITL decisions, CAP dispatches, or handover events recorded.", styles["BodyText"]))

    story.append(Spacer(1, 12))
    story.append(Paragraph("Sealed BSA-2023 Evidence Merkle Roots", styles["Heading3"]))
    sealed = mission_data.get("sealed_evidence", [])
    if sealed:
        seal_rows = [[
            Paragraph("<b>Evidence ID</b>", styles["BodyText"]),
            Paragraph("<b>Frames</b>", styles["BodyText"]),
            Paragraph("<b>Merkle Root SHA-256</b>", styles["BodyText"]),
        ]]
        for s in sealed:
            seal_rows.append([
                Paragraph(escape(str(s.get("evidence_id", ""))), styles["BodyText"]),
                Paragraph(escape(str(s.get("total_frames_sealed", ""))), styles["BodyText"]),
                Paragraph(escape(str(s.get("merkle_root_sha256", ""))), styles["BodyText"]),
            ])
        s_table = Table(seal_rows, colWidths=[120, 60, 280])
        s_table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.white]),
        ]))
        story.append(s_table)
    else:
        story.append(Paragraph("No sealed evidence bundles recorded in this session.", styles["BodyText"]))

    audit_digest = hashlib.sha256(
        json.dumps(mission_data, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()
    story.extend([
        Spacer(1, 16),
        Paragraph(f"<b>Mission Audit Log SHA-256:</b> {audit_digest}", styles["BodyText"]),
    ])
    doc.build(story)
    return output_path
