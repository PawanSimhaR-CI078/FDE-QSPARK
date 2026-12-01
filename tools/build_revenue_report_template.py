"""Rebuild src/templates/revenue_report_template.docx after template changes."""

from pathlib import Path

from lxml import etree
from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.opc.packuri import PackURI
from docx.opc.part import Part
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "src" / "templates" / "revenue_report_template.docx"

ACCENT = "2563EB"
BRAND = "0F172A"
BRAND_RED = "FA143B"
NAVY = "1E293B"
BODY = "475569"
BRAND_TITLE = "FFFFFF"
BRAND_META = "BFDBFE"
BRAND_SUBTLE = "CBD5E1"
PALE_BLUE = "EFF6FF"
PALE_GRAY = "F8FAFC"
BORDER = "D8E0EA"
FONT = "Inter"


def _font(run, size, bold=False, color=BODY):
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor.from_string(color)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.rFonts
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("ascii", "hAnsi", "eastAsia"):
        rfonts.set(qn(f"w:{attr}"), FONT)
    rfonts.set(qn("w:cs"), "Arial")


def _paragraph(container, text="", size=9.5, bold=False, color=BODY,
               align=None, after=4, before=0):
    paragraph = container.add_paragraph()
    if text:
        _font(paragraph.add_run(text), size, bold, color)
    paragraph.paragraph_format.space_after = Pt(after)
    paragraph.paragraph_format.space_before = Pt(before)
    paragraph.paragraph_format.line_spacing = 1.05
    if align is not None:
        paragraph.alignment = align
    return paragraph


def _cell_padding(cell, value="60"):
    tcpr = cell._tc.get_or_add_tcPr()
    margins = tcpr.first_child_found_in("w:tcMar")
    if margins is None:
        margins = OxmlElement("w:tcMar")
        tcpr.append(margins)
    for edge in ("top", "bottom", "left", "right"):
        element = margins.find(qn(f"w:{edge}"))
        if element is None:
            element = OxmlElement(f"w:{edge}")
            margins.append(element)
        element.set(qn("w:w"), value)
        element.set(qn("w:type"), "dxa")


def _table_padding(table, value):
    for row in table.rows:
        for cell in row.cells:
            _cell_padding(cell, value)


def _cell_text(cell, text, size=8.5, bold=False, color=BODY, align=None):
    _cell_padding(cell)
    paragraph = cell.paragraphs[0]
    paragraph.text = ""
    _font(paragraph.add_run(text), size, bold, color)
    paragraph.paragraph_format.space_after = Pt(1)
    if align is not None:
        paragraph.alignment = align
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def _shade(cell, fill):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcpr.append(shd)


def _borders(table):
    tblpr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "single" if edge in ("top", "bottom", "insideH") else "nil")
        element.set(qn("w:sz"), "4")
        element.set(qn("w:color"), BORDER)
        borders.append(element)
    tblpr.append(borders)


def _no_borders(table):
    tblpr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "nil")
        borders.append(element)
    tblpr.append(borders)


def _table(doc, headers, widths=None, aligns=None):
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    if widths:
        for column, width in zip(table.columns, widths):
            column.width = Inches(width)
    _borders(table)
    for index, (cell, header) in enumerate(zip(table.rows[0].cells, headers)):
        _shade(cell, ACCENT)
        _cell_text(cell, header, size=8.5, bold=True, color="FFFFFF",
                   align=(aligns[index] if aligns else None))
        if widths:
            cell.width = Inches(widths[index])
    return table


def add_dynamic_table(doc, headers, variable, columns, widths=None, aligns=None):
    table = _table(doc, headers, widths, aligns)
    tag_row = table.add_row().cells
    tag_row[0].text = "{%tr for r in " + variable + " %}"
    body = table.add_row().cells
    for index, (cell, key) in enumerate(zip(body, columns)):
        _cell_text(cell, "{{r." + key + "}}", align=(aligns[index] if aligns else None))
        if widths:
            cell.width = Inches(widths[index])
        if index % 2:
            _shade(cell, PALE_GRAY)
    table.add_row().cells[0].text = "{%tr endfor %}"
    return table


def _field(paragraph, instruction):
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {instruction} "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    placeholder = OxmlElement("w:t")
    placeholder.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for element in (begin, instr, separate, placeholder, end):
        run._r.append(element)
    _font(run, 8, color=BODY)


def _kpi_cells(table, items):
    for cell, (label, value) in zip(table._cells, items):
        _shade(cell, PALE_BLUE)
        _cell_padding(cell)
        cell.text = ""
        _paragraph(cell, label, size=8, bold=True, color=BODY, after=2)
        _paragraph(cell, value, size=18, bold=True, color=ACCENT, after=0)


def _embed_inter(doc):
    """Embed Inter so Word renders it even where the font is not installed."""
    fonts = ROOT / "src" / "static" / "fonts"
    font_table = next(p for p in doc.part.package.parts
                      if str(p.partname) == "/word/fontTable.xml")
    root = etree.fromstring(font_table.blob)
    element = etree.SubElement(root, qn("w:font"))
    element.set(qn("w:name"), FONT)
    for filename, tag in (("Inter-Regular.ttf", "embedRegular"),
                          ("Inter-SemiBold.ttf", "embedBold")):
        part = Part(PackURI("/word/fonts/" + filename), "application/x-font-ttf",
                    (fonts / filename).read_bytes(), doc.part.package)
        rid = font_table.relate_to(part, RT.FONT)
        embed = etree.SubElement(element, qn("w:" + tag))
        embed.set(qn("r:id"), rid)
    font_table._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8",
                                      standalone=True)
    settings = next(p for p in doc.part.package.parts
                    if str(p.partname) == "/word/settings.xml")
    config = etree.fromstring(settings.blob)
    config.append(etree.Element(qn("w:embedTrueTypeFonts")))
    settings._blob = etree.tostring(config, xml_declaration=True, encoding="UTF-8",
                                    standalone=True)


def _sans_theme(doc):
    """Word substitutes the theme font when Inter is absent; keep that fallback sans."""
    import re
    for rel in doc.part.rels.values():
        if "theme" not in rel.reltype:
            continue
        part = rel.target_part
        theme = re.sub(
            r'(<a:(?:majorFont|minorFont)>.*?<a:latin typeface=")[^"]+(")',
            r"\g<1>Arial\g<2>", part.blob.decode("utf-8"), count=2, flags=re.S)
        part._blob = theme.encode("utf-8")


def _header_band(header, width):
    intro = header.paragraphs[0]
    intro.text = ""
    intro.paragraph_format.space_after = Pt(0)
    intro.paragraph_format.space_before = Pt(0)

    band = header.add_table(rows=1, cols=2, width=Inches(width))
    band.alignment = WD_TABLE_ALIGNMENT.CENTER
    band.autofit = False
    band.rows[0].height = Inches(0.72)
    sizes = (1.55, width - 1.55)
    for column, size in zip(band.columns, sizes):
        column.width = Inches(size)
    for cell, size in zip(band.rows[0].cells, sizes):
        cell.width = Inches(size)
        _shade(cell, BRAND)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER

    logo = band.rows[0].cells[0].paragraphs[0]
    logo.text = ""
    logo.add_run("{{header_logo}}")
    logo.paragraph_format.space_after = Pt(0)

    meta = band.rows[0].cells[1]
    _cell_text(meta, "QSPARK  |  Revenue Collection Report", size=14,
               bold=True, color=BRAND_TITLE)
    _paragraph(meta, "{{report_period}}", size=8.5, bold=True,
               color=BRAND_META, after=0)
    _paragraph(meta, "Generated {{generated_at}} by {{generated_by}}", size=7.5,
               color=BRAND_SUBTLE, after=0)


def _header_wave(header, width):
    wave = header.add_table(rows=1, cols=1, width=Inches(width))
    wave.alignment = WD_TABLE_ALIGNMENT.CENTER
    wave.autofit = False
    wave.columns[0].width = Inches(width)
    _no_borders(wave)
    cell = wave.rows[0].cells[0]
    cell.width = Inches(width)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    _shade(cell, BRAND_RED)
    _cell_padding(cell, "0")
    wave.rows[0].height = Inches(0.59)
    paragraph = cell.paragraphs[0]
    paragraph.text = ""
    paragraph.add_run("{{header_wave}}")
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.space_before = Pt(0)


def build():
    doc = Document()
    _sans_theme(doc)
    _embed_inter(doc)
    section = doc.sections[0]
    section.top_margin = Inches(1.4)
    section.bottom_margin = Inches(0.55)
    section.left_margin = Inches(0.7)
    section.right_margin = Inches(0.7)

    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(9.5)
    normal.font.color.rgb = RGBColor.from_string(BODY)

    _header_band(section.header, 7.1)
    _header_wave(section.header, 7.1)

    footer = section.footer.paragraphs[0]
    footer.text = ""
    _font(footer.add_run("QSPARK confidential · Generated from ORDS data    Page "),
          8, color=BODY)
    _field(footer, "PAGE")
    _font(footer.add_run(" of "), 8, color=BODY)
    _field(footer, "NUMPAGES")

    _paragraph(doc, "1 · Revenue overview", size=12, bold=True, color=NAVY, after=4)
    kpi = _table(doc, ["", ""], widths=[3.43, 3.43])
    kpi.add_row()
    _kpi_cells(kpi, [
        ("Gross Collections", "{{gross_revenue}}"),
        ("Refund Reversals", "{{total_refunds}}"),
        ("Net Revenue", "{{net_revenue}}"),
        ("Completed Bookings", "{{completed_bookings}}"),
    ])
    _table_padding(kpi, "120")
    _paragraph(doc, "Average per completed booking: {{avg_revenue_per_booking}}",
               size=8.5, after=8)

    _paragraph(doc, "Booking status summary", size=10, bold=True, color=NAVY, after=3)
    status = _table(doc, ["Status", "Bookings"], widths=[4.83, 2.03],
                    aligns=[None, WD_ALIGN_PARAGRAPH.RIGHT])
    for label, value in (
        ("Total bookings", "{{total_bookings}}"),
        ("Completed", "{{completed_bookings}}"),
        ("Cancelled", "{{cancelled_bookings}}"),
        ("Pending (HELD + CONFIRMED)", "{{pending_bookings}}"),
        ("Other statuses", "{{other_bookings}}"),
    ):
        cells = status.add_row().cells
        _cell_text(cells[0], label)
        _cell_text(cells[1], value, align=WD_ALIGN_PARAGRAPH.RIGHT)
    _table_padding(status, "160")

    _paragraph(doc, "Collections by type", size=10, bold=True, color=NAVY,
               after=3, before=7)
    collection = add_dynamic_table(
        doc, ["Collection type", "Count", "Amount"], "collection_rows",
        ["type", "count", "amount"], widths=[3.63, 1.43, 1.8],
        aligns=[None, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT],
    )
    _table_padding(collection, "160")
    summary = _table(doc, [""], widths=[6.86])
    summary_cell = summary.rows[0].cells[0]
    _shade(summary_cell, PALE_BLUE)
    _cell_text(summary_cell, "Executive summary", size=9.5, bold=True, color=NAVY)
    _paragraph(summary_cell, "{{executive_summary}}", size=8.5, after=0, before=2)
    _paragraph(summary_cell, "{{reconciliation}}", size=8.5, bold=True,
               color=NAVY, after=0, before=2)
    _paragraph(summary_cell, "{{basis_note}}", size=7, after=0, before=2)
    _table_padding(summary, "120")

    heading = _paragraph(doc, "2 · Revenue analytics", size=12, bold=True,
                         color=NAVY, after=4)
    heading._p.get_or_add_pPr().append(OxmlElement("w:pageBreakBefore"))

    _paragraph(doc, "Floor-wise revenue", size=10, bold=True, color=NAVY, after=3)
    add_dynamic_table(
        doc, ["Floor", "{{column_labels.floor_bookings}}", "Gross", "Net"],
        "floor_rows", ["floor", "bookings", "gross", "net"],
        widths=[1.43, 2.03, 1.7, 1.7],
        aligns=[None, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT,
                WD_ALIGN_PARAGRAPH.RIGHT],
    )

    _paragraph(doc, "Vehicle-type collections", size=10, bold=True, color=NAVY,
               after=3, before=7)
    add_dynamic_table(
        doc, ["Vehicle type", "{{column_labels.vehicle_amount}}", "Bookings"],
        "vehicle_rows", ["type", "collected_amount", "bookings"],
        widths=[3.03, 2.2, 1.63],
        aligns=[None, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT],
    )

    _paragraph(doc, "Daily collections", size=10, bold=True, color=NAVY,
               after=2, before=7)
    _paragraph(doc, "{{daily_chart}}", align=WD_ALIGN_PARAGRAPH.CENTER, after=2)

    insights = _table(doc, ["", ""], widths=[3.43, 3.43])
    insights.add_row()
    for cell, index in zip(insights._cells, range(4)):
        _shade(cell, PALE_BLUE)
        _cell_padding(cell)
        cell.text = ""
        _paragraph(cell, "{{insights[" + str(index) + "].label}}",
                   size=8, bold=True, color=BODY, after=2)
        _paragraph(cell, "{{insights[" + str(index) + "].value}}",
                   size=12, bold=True, color=NAVY, after=0)

    _paragraph(doc, "Management observations", size=10, bold=True, color=NAVY,
               after=3, before=7)
    _paragraph(doc, "{{observations}}", size=8.5, after=2)
    _paragraph(doc, "{{contribution_text}}", size=8.5, after=0)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    build()
