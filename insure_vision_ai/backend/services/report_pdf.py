"""Paginated PDF rendering for incident reports and linked photo evidence."""

import html
import io
from typing import Any, Dict, List

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.platypus import (
    Image,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


NAVY = colors.HexColor("#17264B")
BLUE = colors.HexColor("#4357B8")
PALE_BLUE = colors.HexColor("#EEF2FF")
GRAY = colors.HexColor("#5B6478")
LIGHT_GRAY = colors.HexColor("#E5E8F0")


def _fault_chart(user_fault: Any, other_fault: Any, width: float, height: float) -> Drawing:
    drawing = Drawing(width, height)
    drawing.add(Rect(
        0, 0, width, height,
        fillColor=colors.HexColor("#F8F9FD"),
        strokeColor=LIGHT_GRAY,
        strokeWidth=0.8,
        rx=8,
        ry=8,
    ))
    drawing.add(String(
        12, height - 19, "FAULT ATTRIBUTION",
        fontName="Helvetica-Bold", fontSize=8, fillColor=NAVY,
    ))
    try:
        user_value = float(user_fault)
        other_value = float(other_fault)
    except (TypeError, ValueError):
        user_value = other_value = -1

    if not (0 <= user_value <= 100 and 0 <= other_value <= 100):
        drawing.add(String(
            12, height / 2 - 4, "No fault attribution recorded",
            fontName="Helvetica", fontSize=8, fillColor=GRAY,
        ))
        return drawing

    total = user_value + other_value
    bar_x = 12
    bar_y = 32
    bar_width = width - 24
    split = bar_width * user_value / total if total else bar_width / 2
    drawing.add(Rect(bar_x, bar_y, split, 14, fillColor=BLUE, strokeColor=None))
    drawing.add(Rect(
        bar_x + split, bar_y, bar_width - split, 14,
        fillColor=colors.HexColor("#F08A55"), strokeColor=None,
    ))
    drawing.add(String(
        12, 14, f"Your vehicle  {user_value:g}%",
        fontName="Helvetica", fontSize=7.5, fillColor=BLUE,
    ))
    drawing.add(String(
        width - 12, 14, f"Other vehicle  {other_value:g}%",
        fontName="Helvetica", fontSize=7.5, fillColor=colors.HexColor("#B9552A"),
        textAnchor="end",
    ))
    return drawing


def _damage_severity_chart(assessments: List[Dict[str, Any]], width: float, height: float) -> Drawing:
    drawing = Drawing(width, height)
    drawing.add(Rect(
        0, 0, width, height,
        fillColor=colors.HexColor("#F8F9FD"),
        strokeColor=LIGHT_GRAY,
        strokeWidth=0.8,
        rx=8,
        ry=8,
    ))
    drawing.add(String(
        12, height - 19, "DAMAGE FINDINGS",
        fontName="Helvetica-Bold", fontSize=8, fillColor=NAVY,
    ))
    categories = [
        ("Severe", {"critical", "severe", "major"}, colors.HexColor("#D94D58")),
        ("Moderate", {"moderate", "medium"}, colors.HexColor("#F0A23A")),
        ("Minor", {"minor", "low"}, colors.HexColor("#27A17C")),
        ("Other", set(), BLUE),
    ]
    counts = {label: 0 for label, _, _ in categories}
    for item in assessments:
        for damage in (item.get("assessment") or {}).get("damages") or []:
            severity = str(damage.get("severity") or "").strip().lower()
            category = next(
                (label for label, aliases, _ in categories if severity in aliases),
                "Other",
            )
            counts[category] += 1

    max_count = max(counts.values(), default=0)
    if not max_count:
        drawing.add(String(
            12, height / 2 - 4, "No damage findings recorded",
            fontName="Helvetica", fontSize=8, fillColor=GRAY,
        ))
        return drawing

    label_x = 12
    bar_x = 76
    count_x = width - 12
    bar_width = count_x - bar_x - 20
    first_row_y = height - 35
    row_spacing = 14
    for index, (label, _, color) in enumerate(categories):
        y = first_row_y - index * row_spacing
        count = counts[label]
        drawing.add(String(
            label_x, y - 1, label, fontName="Helvetica", fontSize=7,
            fillColor=GRAY,
        ))
        drawing.add(Rect(
            bar_x, y, bar_width, 6,
            fillColor=PALE_BLUE, strokeColor=None,
        ))
        bar_length = bar_width * count / max_count
        drawing.add(Rect(
            bar_x, y, bar_length, 6,
            fillColor=color, strokeColor=None,
        ))
        drawing.add(String(
            count_x, y - 1, str(count),
            fontName="Helvetica-Bold", fontSize=7.5, fillColor=NAVY,
            textAnchor="end",
        ))
    return drawing


def _plain_text(value: Any) -> str:
    return str(value if value is not None else "Not recorded").encode(
        "latin-1", "replace"
    ).decode("latin-1")


def _paragraph(value: Any, style: ParagraphStyle) -> Paragraph:
    text = html.escape(_plain_text(value)).replace("\n", "<br/>")
    return Paragraph(text, style)


def _table(
    rows: List[List[Any]],
    widths: List[float],
    body_style: ParagraphStyle,
    header_style: ParagraphStyle,
) -> Table:
    cells = []
    for row_index, row in enumerate(rows):
        style = header_style if row_index == 0 else body_style
        cells.append([_paragraph(value, style) for value in row])
    table = Table(cells, colWidths=widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("BACKGROUND", (0, 1), (-1, -1), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, LIGHT_GRAY),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return table


def _photo_flowable(asset: Dict[str, Any]) -> Image:
    image_bytes = asset.get("image_bytes")
    if not isinstance(image_bytes, bytes):
        raise ValueError("Incident report photo evidence is not binary.")
    with PILImage.open(io.BytesIO(image_bytes)) as source:
        source.thumbnail((1400, 1000))
        converted = io.BytesIO()
        source.convert("RGB").save(converted, format="JPEG", quality=82, optimize=True)
    converted.seek(0)
    return Image(
        converted,
        width=4.8 * inch,
        height=3.1 * inch,
        kind="proportional",
        hAlign="LEFT",
    )


def build_report_pdf(report_data: Dict[str, Any], image_assets: List[Dict[str, Any]]) -> bytes:
    buffer = io.BytesIO()
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "IncidentTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=21,
        leading=25,
        textColor=NAVY,
        alignment=TA_CENTER,
        spaceAfter=8,
    )
    subtitle_style = ParagraphStyle(
        "IncidentSubtitle",
        parent=styles["Normal"],
        fontSize=9,
        leading=13,
        textColor=GRAY,
        alignment=TA_CENTER,
        spaceAfter=15,
    )
    section_style = ParagraphStyle(
        "IncidentSection",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=16,
        textColor=NAVY,
        spaceBefore=14,
        spaceAfter=7,
        keepWithNext=True,
    )
    body_style = ParagraphStyle(
        "IncidentBody",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#20283A"),
    )
    table_header_style = ParagraphStyle(
        "IncidentTableHeader",
        parent=body_style,
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=10,
        textColor=colors.white,
    )
    small_style = ParagraphStyle(
        "IncidentSmall",
        parent=body_style,
        fontSize=7.5,
        leading=10,
        textColor=GRAY,
    )

    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=48,
        rightMargin=48,
        topMargin=68,
        bottomMargin=48,
        title=f"Incident Report {_plain_text(report_data.get('incident', {}).get('id', ''))}",
        author="InsureVisionAI",
    )
    usable_width = letter[0] - doc.leftMargin - doc.rightMargin
    story = []
    incident = report_data.get("incident", {})
    user = report_data.get("user", {})
    analysis = report_data.get("analysis", {})
    insurance = report_data.get("insurance") or {}

    story.append(_paragraph("DETAILED INCIDENT REPORT", title_style))
    story.append(_paragraph(
        f"Incident {_plain_text(incident.get('id', ''))} · "
        f"Generated {_plain_text(report_data.get('generated_at', ''))}",
        subtitle_style,
    ))
    story.append(_paragraph("Incident overview", section_style))
    story.append(_table([
        ["Field", "Recorded details"],
        ["Incident ID", incident.get("id", "Not recorded")],
        ["Date and time", f"{incident.get('date', 'Not recorded')} {incident.get('time', '')}"],
        ["Location", incident.get("location", "Not recorded")],
        ["Severity / status", f"{incident.get('severity', 'Not recorded')} / {incident.get('status', 'Not recorded')}"],
        ["Driver / vehicle", f"{user.get('name', 'Not recorded')} / {user.get('vehicle_type', 'Not recorded')}"],
        ["Vehicle registration", user.get("vehicle_number", "Not recorded")],
    ], [usable_width * 0.28, usable_width * 0.72], body_style, table_header_style))

    story.append(_paragraph("Telemetry and observations", section_style))
    story.append(_table([
        ["Observation", "Recorded value"],
        ["Speed / posted limit", f"{incident.get('speed', 'Not recorded')} / {incident.get('speed_limit', 'Not recorded')}"],
        ["Braking", incident.get("braking", "Not recorded")],
        ["Traffic signal", incident.get("signal", "Not recorded")],
        ["Impact point", incident.get("impact", "Not recorded")],
    ], [usable_width * 0.34, usable_width * 0.66], body_style, table_header_style))

    story.append(_paragraph("Rule-based incident analysis", section_style))
    user_fault = analysis.get("user_fault_percentage")
    other_fault = analysis.get("other_vehicle_fault_percentage")
    if user_fault is None or other_fault is None:
        story.append(_paragraph("No fault analysis is available for this incident.", body_style))
    else:
        story.append(_table([
            ["Your vehicle", "Other vehicle", "Confidence", "Method"],
            [
                f"{user_fault}%",
                f"{other_fault}%",
                f"{analysis.get('confidence', 'Not recorded')}%",
                analysis.get("analysis_type", "Rule-based simulation"),
            ],
        ], [usable_width * 0.2, usable_width * 0.2, usable_width * 0.2, usable_width * 0.4],
            body_style, table_header_style))
    chart_width = (usable_width - 12) / 2
    story.append(Table(
        [[
            _fault_chart(user_fault, other_fault, chart_width, 92),
            "",
            _damage_severity_chart(
                report_data.get("damage_assessments") or [],
                chart_width,
                92,
            ),
        ]],
        colWidths=[chart_width, 12, chart_width],
        hAlign="LEFT",
        style=TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]),
    ))
    factors = analysis.get("factors") or []
    if factors:
        story.append(Spacer(1, 7))
        story.append(_table(
            [["Contributing factor", "Attributed party", "Evidence / description"]]
            + [[factor.get("factor", ""), factor.get("responsible", ""), factor.get("description", "")]
               for factor in factors],
            [usable_width * 0.25, usable_width * 0.22, usable_width * 0.53],
            body_style,
            table_header_style,
        ))

    story.append(_paragraph("Insurance details", section_style))
    if insurance:
        story.append(_table([
            ["Provider", "Policy number", "Coverage", "Expiry"],
            [
                insurance.get("provider", "Not recorded"),
                insurance.get("policy_number", "Not recorded"),
                insurance.get("coverage_type", "Not recorded"),
                insurance.get("expiry_date", "Not recorded"),
            ],
        ], [usable_width * 0.26, usable_width * 0.25, usable_width * 0.25, usable_width * 0.24],
            body_style, table_header_style))
    else:
        story.append(_paragraph("No active insurance policy was recorded at report time.", body_style))

    assessments = report_data.get("damage_assessments") or []
    image_by_id = {asset.get("id"): asset for asset in image_assets}
    story.append(_paragraph(
        f"Linked damage assessments ({len(assessments)} image(s))",
        section_style,
    ))
    if not assessments:
        story.append(_paragraph("No damage-assessment images are linked to this incident.", body_style))
    for index, item in enumerate(assessments, start=1):
        assessment = item.get("assessment") or {}
        story.append(KeepTogether([
            _paragraph(
                f"Image {index} · {_plain_text(item.get('created_at', 'Date not recorded'))} · "
                f"{_plain_text(assessment.get('vehicle_type', 'Vehicle type unknown'))}",
                ParagraphStyle(
                    f"AssessmentHeading{index}",
                    parent=body_style,
                    fontName="Helvetica-Bold",
                    fontSize=9,
                    leading=12,
                    textColor=BLUE,
                    spaceBefore=8,
                    spaceAfter=4,
                ),
            ),
            _paragraph(assessment.get("summary", "No summary recorded."), body_style),
        ]))
        damages = assessment.get("damages") or []
        if damages:
            story.append(Spacer(1, 5))
            story.append(_table(
                [["Component", "Damage / severity", "Description", "Confidence", "Estimate"]]
                + [[
                    damage.get("component", ""),
                    f"{damage.get('damage_type', '')} / {damage.get('severity', '')}",
                    damage.get("description", ""),
                    f"{damage.get('confidence', '—')}%",
                    damage.get("repair_estimate_inr") or "Not estimated",
                ] for damage in damages],
                [
                    usable_width * 0.16,
                    usable_width * 0.19,
                    usable_width * 0.31,
                    usable_width * 0.12,
                    usable_width * 0.22,
                ],
                small_style,
                table_header_style,
            ))
        if assessment.get("repair_estimate_inr"):
            story.append(_paragraph(
                f"Overall preliminary repair estimate: {assessment['repair_estimate_inr']}",
                body_style,
            ))
        for limitation in assessment.get("limitations") or []:
            story.append(_paragraph(f"Limitation: {limitation}", small_style))
        asset = image_by_id.get(item.get("id"))
        if asset:
            story.append(Spacer(1, 6))
            story.append(_photo_flowable(asset))
            story.append(_paragraph(
                f"Original evidence image · {asset.get('image_mime_type', 'image')}",
                small_style,
            ))

    story.append(_paragraph("Suggested follow-up", section_style))
    for step in report_data.get("next_steps") or []:
        story.append(_paragraph(f"• {step}", body_style))
    story.append(Spacer(1, 12))
    story.append(_paragraph(report_data.get("disclaimer", ""), small_style))

    def decorate_page(canvas, page_doc):
        canvas.saveState()
        page_width, page_height = letter
        canvas.setFillColor(NAVY)
        canvas.rect(0, page_height - 48, page_width, 48, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 9)
        canvas.drawString(48, page_height - 29, "INSUREVISION AI")
        canvas.setFont("Helvetica", 8)
        canvas.drawRightString(page_width - 48, page_height - 29, "PRIVATE INCIDENT REPORT")
        canvas.setStrokeColor(LIGHT_GRAY)
        canvas.line(48, 36, page_width - 48, 36)
        canvas.setFillColor(GRAY)
        canvas.setFont("Helvetica", 7)
        canvas.drawString(48, 23, "For reference only · Not a legal or insurance determination")
        canvas.drawRightString(page_width - 48, 23, f"Page {page_doc.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=decorate_page, onLaterPages=decorate_page)
    return buffer.getvalue()
