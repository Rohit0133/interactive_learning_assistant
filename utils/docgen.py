from io import BytesIO
from docx import Document
from docx.shared import Pt
from fpdf import FPDF
import re
import unicodedata

# ---------- Helpers ----------
def _strip_zero_width(s: str) -> str:
    # remove zero-width and BOM characters
    return re.sub(r'[\u200B-\u200D\uFEFF]', '', s)

def _to_ascii(s: str) -> str:
    # normalize and drop non-ascii characters (safe for FPDF built-in fonts)
    s = unicodedata.normalize("NFKD", s)
    return s.encode("ascii", "ignore").decode("ascii")

def _clean_line_for_doc(line: str) -> str:
    # remove common markdown markers but keep text
    line = line.strip()
    line = re.sub(r'^[#>*\s]+', '', line)         # remove leading #, >, * or spaces
    line = line.replace("**", "")                 # remove bold markers
    line = line.replace("`", "")                  # remove inline code ticks
    line = _strip_zero_width(line)
    # collapse multiple spaces
    line = re.sub(r'\s{2,}', ' ', line)
    return line

# Word-wrap helper using FPDF string width (returns list of lines)
def _wrap_text(pdf: FPDF, text: str, max_width: float):
    # text expected to be ASCII-safe already
    words = text.split(' ')
    lines = []
    current = ""
    for w in words:
        if current == "":
            candidate = w
        else:
            candidate = current + " " + w
        if pdf.get_string_width(candidate) <= max_width:
            current = candidate
        else:
            # if current is empty, the single word is too long -> break the word
            if current == "":
                # break the long word char-by-char into chunks that fit
                chunk = ""
                for ch in w:
                    if pdf.get_string_width(chunk + ch) <= max_width:
                        chunk += ch
                    else:
                        if chunk:
                            lines.append(chunk)
                        chunk = ch
                if chunk:
                    current = chunk
                else:
                    current = ""
            else:
                lines.append(current)
                current = w
    if current:
        lines.append(current)
    # ensure we never return empty list
    if not lines:
        return [""]
    return lines

# ---------- DOCX generator ----------
def make_docx_bytes(title: str, body: str) -> bytes:
    """
    Create a DOCX with headings and bullet lists from simple markdown-like input.
    """
    doc = Document()
    doc.add_heading(title, level=1)

    lines = body.splitlines()
    for raw_line in lines:
        if raw_line is None:
            continue
        if raw_line.strip() == "":
            doc.add_paragraph()
            continue

        # preserve original for detecting bullets/numbered lines
        orig = raw_line.rstrip()
        clean = _clean_line_for_doc(orig)

        # detect headings by keywords (case-insensitive)
        low = clean.lower()
        if any(low.startswith(k) for k in ("prerequisites", "foundational", "learning goals",
                                          "key takeaways", "summary", "examples", "revision",
                                          "detailed walkthrough")):
            doc.add_heading(clean, level=2)
            continue

        # bullets or numbered lists
        if orig.lstrip().startswith(("- ", "* ")) or re.match(r'^\s*\d+[.)]\s+', orig):
            # use List Bullet style - if not available fallback to simple paragraph
            try:
                p = doc.add_paragraph(re.sub(r'^[-*\s]+', '', clean), style="List Bullet")
            except Exception:
                doc.add_paragraph("• " + clean)
            continue

        # normal paragraph
        p = doc.add_paragraph(clean)
        p.style.font.size = Pt(11)

    bio = BytesIO()
    doc.save(bio)
    bio.seek(0)
    return bio.read()

# ---------- PDF generator ----------
def make_pdf_bytes(title: str, body: str) -> bytes:
    """
    Create a PDF with wrapped text. Robust to long words and non-ascii characters.
    """
    pdf = FPDF(unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # set margins explicitly
    left_margin = 15
    right_margin = 15
    pdf.set_left_margin(left_margin)
    pdf.set_right_margin(right_margin)

    # Title
    pdf.set_font("Arial", "B", 16)
    pdf.cell(0, 10, _to_ascii(_strip_zero_width(title)), ln=True, align="C")
    pdf.ln(6)

    # Prepare body
    pdf.set_font("Arial", size=11)
    available_w = pdf.w - pdf.l_margin - pdf.r_margin
    if available_w <= 0:
        # fallback safety width (mm)
        available_w = 160

    # Clean up body: remove zero-width chars and transliterate to ascii
    body = _strip_zero_width(body)
    # Replace CRLF with LF, convert tabs to spaces
    body = body.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")
    # collapse multiple blank lines to single
    body = re.sub(r'\n\s*\n+', '\n\n', body)

    for raw_line in body.split("\n"):
        if raw_line.strip() == "":
            pdf.ln(6)
            continue

        # Remove markdown markers for PDF, then transliterate to ascii
        orig = raw_line.rstrip()
        clean = _clean_line_for_doc(orig)
        clean_ascii = _to_ascii(clean)

        low = clean_ascii.lower()

        # Headings detection
        if any(low.startswith(k) for k in ("prerequisites", "foundational", "learning goals",
                                          "key takeaways", "summary", "examples", "revision",
                                          "detailed walkthrough")):
            pdf.set_font("Arial", "B", 13)
            # wrap heading if needed
            lines = _wrap_text(pdf, clean_ascii, available_w)
            for l in lines:
                pdf.multi_cell(available_w, 7, l)
            pdf.set_font("Arial", size=11)
            pdf.ln(2)
            continue

        # Bullet or numbered list detection (based on raw original)
        if orig.lstrip().startswith(("- ", "* ")) or re.match(r'^\s*\d+[.)]\s+', orig):
            # remove the marker for processing content
            if orig.lstrip().startswith(("- ", "* ")):
                content = re.sub(r'^[-*\s]+', '', clean_ascii)
                prefix = "- "
            else:
                # numbered
                m = re.match(r'^\s*(\d+[.)])\s+(.*)', orig)
                if m:
                    prefix = m.group(1) + " "
                    content = _to_ascii(_clean_line_for_doc(m.group(2)))
                else:
                    prefix = "- "
                    content = clean_ascii

            # compute width available for content after prefix
            prefix_width = pdf.get_string_width(prefix)
            content_available = max(10, available_w - prefix_width)

            wrapped = _wrap_text(pdf, content, content_available)

            # print first line with prefix
            if wrapped:
                pdf.multi_cell(available_w, 7, prefix + wrapped[0])
                # subsequent lines indented
                for cont in wrapped[1:]:
                    pdf.multi_cell(available_w, 7, "    " + cont)
            else:
                pdf.multi_cell(available_w, 7, prefix + content)
            continue

        # Normal paragraph — wrap by words
        wrapped = _wrap_text(pdf, clean_ascii, available_w)
        for w in wrapped:
            pdf.multi_cell(available_w, 7, w)

    # Export to bytes
    buf = BytesIO()
    pdf.output(buf)
    buf.seek(0)
    return buf.read()
