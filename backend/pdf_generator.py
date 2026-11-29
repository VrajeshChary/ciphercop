import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

PAGE_MARGIN_X = 48
PAGE_TOP_MARGIN = 62
PAGE_BOTTOM_MARGIN = 54
CONTENT_WIDTH = letter[0] - (2 * PAGE_MARGIN_X)  # 516pt on US Letter (612pt)
STATUTORY_HEADER_TEXT = "TGICCC / GarudaSense \u2014 Statutory Forensic Record"
_SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")


class _ForensicNumberedCanvas(rl_canvas.Canvas):
    """Two-pass ReportLab Canvas drawing uniform headers, footers, and Page X of Y."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict[str, Any]] = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_page_chrome(total_pages)
            super().showPage()
        super().save()

    def _draw_page_chrome(self, total_pages: int):
        page_width, page_height = self._pagesize
        self.saveState()
        self.setStrokeColor(colors.HexColor("#cbd5e1"))
        self.setLineWidth(0.5)

        # Header rule + subtle record identifier
        self.line(PAGE_MARGIN_X, page_height - 44, page_width - PAGE_MARGIN_X, page_height - 44)
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#475569"))
        self.drawString(PAGE_MARGIN_X, page_height - 38, STATUTORY_HEADER_TEXT)
        self.drawRightString(page_width - PAGE_MARGIN_X, page_height - 38, "BSA-2023 Section 63(4) Audit")

        # Footer rule + Page X of Y
        self.line(PAGE_MARGIN_X, 40, page_width - PAGE_MARGIN_X, 40)
        self.drawString(PAGE_MARGIN_X, 28, STATUTORY_HEADER_TEXT)
        self.drawRightString(page_width - PAGE_MARGIN_X, 28, f"Page {self._pageNumber} of {max(1, total_pages)}")
        self.restoreState()


def _build_pdf_styles() -> Dict[str, Any]:
    styles = getSampleStyleSheet()
    body = ParagraphStyle(
        "ForensicBody",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9,
        leading=12,
        wordWrap="CJK",
        textColor=colors.HexColor("#0f172a"),
    )
    label = ParagraphStyle(
        "ForensicLabel",
        parent=body,
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#1e293b"),
    )
    mono_hash = ParagraphStyle(
        "ForensicMonoHash",
        parent=styles["BodyText"],
        fontName="Courier",
        fontSize=8.5,
        leading=11,
        wordWrap="CJK",
        textColor=colors.HexColor("#0f172a"),
    )
    table_hdr = ParagraphStyle(
        "ForensicTableHeader",
        parent=label,
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#0f172a"),
    )
    return {
        "base": styles,
        "body": body,
        "label": label,
        "mono_hash": mono_hash,
        "table_hdr": table_hdr,
    }


def _format_hash_paragraph(value: Any, mono_style: ParagraphStyle) -> Paragraph:
    """Format 64-char SHA-256 digests cleanly across two 32-char monospace lines without overflow."""
    text = str(value if value is not None else "Unavailable").strip() or "Unavailable"
    if _SHA256_RE.fullmatch(text):
        wrapped = f"{escape(text[:32])}<br/>{escape(text[32:])}"
        return Paragraph(wrapped, mono_style)
    return Paragraph(escape(text), mono_style)


def _create_doc(output_path: Any, title: str) -> SimpleDocTemplate:
    if isinstance(output_path, (str, Path)):
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    target = str(output_path) if isinstance(output_path, Path) else output_path
    return SimpleDocTemplate(
        target,
        pagesize=letter,
        title=title,
        leftMargin=PAGE_MARGIN_X,
        rightMargin=PAGE_MARGIN_X,
        topMargin=PAGE_TOP_MARGIN,
        bottomMargin=PAGE_BOTTOM_MARGIN,
    )


def generate_bsa63_pdf(cert, output_path):
    """Render the stored measurements in an unsigned integrity report."""
    pdf_styles = _build_pdf_styles()
    styles = pdf_styles["base"]
    body_style = pdf_styles["body"]
    label_style = pdf_styles["label"]
    mono_style = pdf_styles["mono_hash"]

    doc = _create_doc(output_path, "GarudaSense unsigned integrity report")
    story = [
        Paragraph("GarudaSense", styles["Heading2"]),
        Paragraph("Unsigned integrity report", styles["Title"]),
        Paragraph(
            "Compare the SHA-256 digest of the exported bundle with the recorded digest below.",
            body_style,
        ),
        Spacer(1, 14),
    ]

    hash_keys = {
        "raw_file_sha256",
        "merkle_root_sha256",
        "previous_ledger_sha256",
        "chained_ledger_sha256",
    }
    fields = [
        ("Evidence ID", "evidence_id"),
        ("Mission ID", "mission_id"),
        ("Sealed at (UTC)", "sealed_utc"),
        ("Configured device identifier", "device_identifier"),
        ("Requested by", "requested_by"),
        ("First frame ingested (UTC)", "first_ingested_utc"),
        ("Last frame ingested (UTC)", "last_ingested_utc"),
        ("Ingest span (seconds)", "buffer_duration_seconds"),
        ("Frame sequence range", "frame_range"),
        ("Frames sealed", "total_frames_sealed"),
        ("Bundle size (bytes)", "raw_file_size_bytes"),
        ("Bundle SHA-256", "raw_file_sha256"),
        ("SHA-256 of concatenated frame digests", "merkle_root_sha256"),
        ("Previous chain digest", "previous_ledger_sha256"),
        ("Chain digest", "chained_ledger_sha256"),
    ]
    rows = []
    for label_text, key in fields:
        val = cert.get(key, "Unavailable")
        val_para = (
            _format_hash_paragraph(val, mono_style)
            if key in hash_keys
            else Paragraph(escape(str(val)), body_style)
        )
        rows.append([Paragraph(escape(label_text), label_style), val_para])

    table = Table(rows, colWidths=[166, 350], repeatRows=0)
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#e2e8f0")),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.whitesmoke, colors.white]),
    ]))
    story.extend([
        table,
        Spacer(1, 12),
        Paragraph(
            "Signature status: unsigned. This report records a local digest comparison reference.",
            body_style,
        ),
    ])
    if cert.get("custodian_notes"):
        story.append(Spacer(1, 6))
        story.append(Paragraph("Operator notes", styles["Heading3"]))
        story.append(Paragraph(escape(str(cert["custodian_notes"])), body_style))

    doc.build(story, canvasmaker=_ForensicNumberedCanvas)
    return output_path


def generate_mission_aar_pdf(mission_data, output_path):
    """Render a tamper-evident TGICCC Mission After-Action Report (AAR) PDF."""
    pdf_styles = _build_pdf_styles()
    styles = pdf_styles["base"]
    body_style = pdf_styles["body"]
    label_style = pdf_styles["label"]
    mono_style = pdf_styles["mono_hash"]
    hdr_style = pdf_styles["table_hdr"]

    doc = _create_doc(output_path, "TGICCC Mission After-Action Report")
    story = [
        Paragraph("TGICCC \u00b7 GarudaSense Command Gateway", styles["Heading2"]),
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
        [
            [Paragraph(escape(k), label_style), Paragraph(escape(str(v)), body_style)]
            for k, v in meta_rows
        ],
        colWidths=[166, 350],
    )
    meta_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#e2e8f0")),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.whitesmoke, colors.white]),
    ]))
    story.extend([meta_table, Spacer(1, 14)])

    story.append(Paragraph("Chronological Audit Trail (HITL, CAP v1.2 Dispatches & Handovers)", styles["Heading3"]))
    events = mission_data.get("events", [])
    if events:
        event_rows = [[
            Paragraph("Timestamp", hdr_style),
            Paragraph("Type / ID", hdr_style),
            Paragraph("Decision / Dispatch", hdr_style),
        ]]
        for ev in events:
            event_rows.append([
                Paragraph(escape(str(ev.get("timestamp", ""))), body_style),
                Paragraph(escape(str(ev.get("type_id", ""))), body_style),
                Paragraph(escape(str(ev.get("summary", ""))), body_style),
            ])
        ev_table = Table(event_rows, colWidths=[116, 134, 266], repeatRows=1)
        ev_table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.white]),
        ]))
        story.append(ev_table)
    else:
        story.append(Paragraph("No HITL decisions, CAP dispatches, or handover events recorded.", body_style))

    story.append(Spacer(1, 12))
    story.append(Paragraph("Sealed evidence frame digests", styles["Heading3"]))
    sealed = mission_data.get("sealed_evidence", [])
    if sealed:
        seal_rows = [[
            Paragraph("Evidence ID", hdr_style),
            Paragraph("Frames", hdr_style),
            Paragraph("SHA-256 of concatenated frame digests", hdr_style),
        ]]
        for s in sealed:
            seal_rows.append([
                Paragraph(escape(str(s.get("evidence_id", ""))), body_style),
                Paragraph(escape(str(s.get("total_frames_sealed", ""))), body_style),
                _format_hash_paragraph(s.get("merkle_root_sha256", ""), mono_style),
            ])
        s_table = Table(seal_rows, colWidths=[140, 56, 320], repeatRows=1)
        s_table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.white]),
        ]))
        story.append(s_table)
    else:
        story.append(Paragraph("No sealed evidence bundles recorded in this session.", body_style))

    audit_digest = hashlib.sha256(
        json.dumps(mission_data, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()
    audit_table = Table(
        [[
            Paragraph("Mission Audit Log SHA-256", label_style),
            _format_hash_paragraph(audit_digest, mono_style),
        ]],
        colWidths=[166, 350],
    )
    audit_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
    ]))
    story.extend([Spacer(1, 14), audit_table])

    doc.build(story, canvasmaker=_ForensicNumberedCanvas)
    return output_path
