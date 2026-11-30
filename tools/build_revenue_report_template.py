"""Rebuild src/templates/revenue_report_template.docx after template changes."""

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "src" / "templates" / "revenue_report_template.docx"


def add_dynamic_table(doc, headers, variable, columns):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Light Grid Accent 1"
    for cell, header in zip(table.rows[0].cells, headers):
        cell.text = header

    start = table.add_row().cells
    start[0].text = "{%tr for r in " + variable + " %}"
    body = table.add_row().cells
    for cell, key in zip(body, columns):
        cell.text = "{{r." + key + "}}"
    table.add_row().cells[0].text = "{%tr endfor %}"
    return table


def build():
    doc = Document()
    section = doc.sections[0]
    section.header.paragraphs[0].text = "QSPARK · Revenue Collection Report"
    section.footer.paragraphs[0].text = "QSPARK confidential · Generated from ORDS data"

    title = doc.add_paragraph("QSPARK Revenue Collection Report", style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    period = doc.add_paragraph("{{report_period}}")
    period.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta = doc.add_paragraph("Generated {{generated_at}} by {{generated_by}}")
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_heading("1. Executive summary", level=1)
    kpi = doc.add_table(rows=1, cols=2)
    kpi.style = "Light List Accent 1"
    kpi.cell(0, 0).text = "Metric"
    kpi.cell(0, 1).text = "Value"
    for label, value in (
        ("Gross collections", "{{gross_revenue}}"),
        ("Refund reversals", "{{total_refunds}}"),
        ("Net revenue", "{{net_revenue}}"),
        ("Average per completed booking", "{{avg_revenue_per_booking}}"),
    ):
        row = kpi.add_row().cells
        row[0].text = label
        row[1].text = value
    doc.add_paragraph("{{executive_summary}}")

    doc.add_page_break()
    doc.add_heading("2. Booking and collection breakdown", level=1)

    doc.add_heading("Booking status", level=2)
    stats = doc.add_table(rows=1, cols=2)
    stats.style = "Light List Accent 1"
    stats.cell(0, 0).text = "Status"
    stats.cell(0, 1).text = "Bookings"
    for label, value in (
        ("Total bookings", "{{total_bookings}}"),
        ("Completed", "{{completed_bookings}}"),
        ("Cancelled", "{{cancelled_bookings}}"),
        ("Pending (HELD + CONFIRMED)", "{{pending_bookings}}"),
    ):
        row = stats.add_row().cells
        row[0].text = label
        row[1].text = value

    doc.add_heading("Collections by type", level=2)
    add_dynamic_table(
        doc,
        ["Collection type", "Count", "Amount"],
        "collection_rows",
        ["type", "count", "amount"],
    )

    doc.add_heading("Revenue by floor (gross and net)", level=2)
    add_dynamic_table(
        doc,
        ["Floor", "Bookings", "Gross", "Net"],
        "floor_rows",
        ["floor", "bookings", "gross", "net"],
    )

    doc.add_heading("Vehicle-type collection activity (gross)", level=2)
    add_dynamic_table(
        doc,
        ["Vehicle type", "Collections", "Gross amount", "Bookings"],
        "vehicle_rows",
        ["type", "collections", "gross", "bookings"],
    )

    doc.add_page_break()
    doc.add_heading("3. Daily trend and observations", level=1)
    doc.add_paragraph("{{daily_chart}}")
    doc.add_paragraph("{{highest_day}}")
    doc.add_paragraph("{{highest_floor}}")
    doc.add_paragraph("{{most_used_vehicle}}")
    doc.add_paragraph("{{contribution_text}}")
    doc.add_heading("Observations", level=2)
    doc.add_paragraph("{{observations}}")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    build()
