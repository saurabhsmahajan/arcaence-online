import re
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader
import zipfile
import xml.etree.ElementTree as ET
from openpyxl import load_workbook
import os

import pypdfium2 as pdfium
import pytesseract
from dotenv import load_dotenv
from PIL import Image, ImageOps


@dataclass
class Unit:
    text: str
    section_ref: str | None = None
    page: int | None = None
    is_ocr: bool = False


def load_markdown(path: Path) -> list[Unit]:
    text = path.read_text(encoding="utf-8")
    units: list[Unit] = []
    current_ref: str | None = None
    buf: list[str] = []

    def flush() -> None:
        body = "\n".join(buf).strip()
        if body:
            units.append(Unit(text=body, section_ref=current_ref))

    for line in text.splitlines():
        m = re.match(r"^#{1,6}\s+(.*)", line)
        if m:
            flush()
            current_ref = m.group(1).strip()
            buf = [line]
        else:
            buf.append(line)
    flush()
    return units


def load_pdf_text(path: Path) -> list[Unit]:
    reader = PdfReader(str(path))
    units: list[Unit] = []
    for page_number, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            units.append(Unit(text=text, page=page_number))
    return units

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _run_text(run) -> str:
    if run.find(f"{W}rPr/{W}vanish") is not None:
        return ""  # hidden text
    parts = []
    for el in run:
        if el.tag == f"{W}t":
            parts.append(el.text or "")
        elif el.tag == f"{W}tab":
            parts.append("\t")
    return "".join(parts)


def _paragraph_text(p) -> str:
    out = []

    def walk(node):
        for child in node:
            if child.tag == f"{W}del":
                continue  # tracked deletion: drop
            if child.tag == f"{W}r":
                out.append(_run_text(child))
            else:
                walk(child)  # w:ins, w:hyperlink and so on

    walk(p)
    return "".join(out).strip()


def load_docx(path: Path) -> list[Unit]:
    xml = zipfile.ZipFile(path).read("word/document.xml")
    root = ET.fromstring(xml)
    units: list[Unit] = []
    heading: str | None = None
    buffer: list[str] = []

    def flush():
        if buffer:
            units.append(Unit(text="\n".join(buffer), section_ref=heading))
            buffer.clear()

    for p in root.iter(f"{W}p"):
        text = _paragraph_text(p)
        if not text:
            continue
        style = p.find(f"{W}pPr/{W}pStyle")
        style_id = style.get(f"{W}val", "") if style is not None else ""
        if style_id.startswith(("Heading", "Title")):
            flush()
            heading = text
        else:
            buffer.append(text)
    flush()
    return units

def load_xlsx(path: Path, header_rows: tuple[int, ...] = (3, 4)) -> list[Unit]:
    wb = load_workbook(path, data_only=True)
    units: list[Unit] = []
    for ws in wb.worksheets:
        if ws.sheet_state != "visible":
            print(f"  [skipped hidden sheet '{ws.title}' in {path.name}]")
            continue

        # fill merged cells, but only inside the header rows
        for rng in list(ws.merged_cells.ranges):
            if rng.min_row in header_rows:
                value = ws.cell(rng.min_row, rng.min_col).value
                ws.unmerge_cells(str(rng))
                for row in ws.iter_rows(
                    min_row=rng.min_row, max_row=rng.max_row,
                    min_col=rng.min_col, max_col=rng.max_col,
                ):
                    for cell in row:
                        cell.value = value

        # A heading is a word. A number here means header_rows points at data: stop.
        for r in header_rows:
            numbers = [c.value for c in ws[r] if isinstance(c.value, (int, float))]
            if numbers:
                raise ValueError(
                    f"{path.name}, sheet '{ws.title}': row {r} is declared as a heading "
                    f"but holds numbers {numbers}. Set header_rows in the manifest."
                )

        # one label per column, e.g. "Monthly EUR"
        labels = {}
        for col in range(2, ws.max_column + 1):
            parts = [
                str(ws.cell(r, col).value)
                for r in header_rows
                if ws.cell(r, col).value is not None
            ]
            labels[col] = " ".join(parts)

        for r in range(1, ws.max_row + 1):
            if r in header_rows:
                continue
            first = ws.cell(r, 1).value
            if first is None:
                continue
            pairs = [
                f"{labels[c]} {ws.cell(r, c).value}"
                for c in range(2, ws.max_column + 1)
                if ws.cell(r, c).value is not None
            ]
            text = f"{first}: " + "; ".join(pairs) if pairs else str(first)
            units.append(Unit(text=text, section_ref=ws.title))
    return units

load_dotenv()
if os.getenv("TESSERACT_CMD"):
    pytesseract.pytesseract.tesseract_cmd = os.getenv("TESSERACT_CMD")


def _ocr_image(img) -> str:
    return pytesseract.image_to_string(ImageOps.grayscale(img), lang="eng").strip()


def load_pdf_ocr(path: Path) -> list[Unit]:
    pdf = pdfium.PdfDocument(str(path))
    units: list[Unit] = []
    for i in range(len(pdf)):
        img = pdf[i].render(scale=300 / 72).to_pil()
        text = _ocr_image(img)
        if text:
            units.append(Unit(text=text, page=i + 1, is_ocr=True))
    return units


# A page with less typed text than this is treated as a picture and read with OCR
MIN_PAGE_CHARS = 40


EDGE_LINES = 3  # how far from the top or bottom a running header or footer can sit
MIN_RUNNING_CHARS = 20  # short repeats are often table cells, so they are never removed
CLAUSE_START = re.compile(r"^\s*(\d+(\.\d+)+|[A-Z]\.\d+)\s")


def _shape(line: str) -> str:
    """'Page 1 of 2' and 'Page 2 of 2' have the same shape."""
    return re.sub(r"\d+", "#", " ".join(line.split()))


def remove_running_lines(units: list[Unit]) -> None:
    """Drop lines that sit at the top or bottom of every typed page."""
    typed = [u for u in units if not u.is_ocr]
    if len(typed) < 2:
        return

    def edges(lines):
        return set(range(len(lines))[:EDGE_LINES]) | set(range(len(lines))[-EDGE_LINES:])

    pages = [u.text.splitlines() for u in typed]
    shapes = [{_shape(lines[i]) for i in edges(lines)} for lines in pages]
    repeated = {
        s for s in set.intersection(*shapes)
        if len(s) >= MIN_RUNNING_CHARS and re.search("[A-Za-z]", s)
    }
    if not repeated:
        return
    for unit, lines in zip(typed, pages):
        drop = {i for i in edges(lines) if _shape(lines[i]) in repeated}
        unit.text = "\n".join(l for i, l in enumerate(lines) if i not in drop).strip()
    for shape in sorted(repeated):
        print(f"  [removed running line: {shape[:60]}]")


def stitch_pages(units: list[Unit]) -> None:
    """If a page ends mid-sentence, move the next page's opening lines back to it."""
    for previous, current in zip(units, units[1:]):
        if previous.is_ocr or current.is_ocr or not previous.text:
            continue
        if previous.text.rstrip().endswith((".", "!", "?", ":")):
            continue
        lines = current.text.splitlines()
        cut = next((i for i, l in enumerate(lines) if CLAUSE_START.match(l)), len(lines))
        if cut:
            previous.text = previous.text.rstrip() + "\n" + "\n".join(lines[:cut])
            current.text = "\n".join(lines[cut:])
            print(f"  [joined the start of page {current.page} to page {previous.page}]")


def load_pdf_auto(path: Path) -> list[Unit]:
    """Decide page by page: use the typed text, or OCR the page if there is none."""
    reader = PdfReader(str(path))
    pdf = None
    units: list[Unit] = []
    for i, page in enumerate(reader.pages):
        text = (page.extract_text() or "").strip()
        if len(text) >= MIN_PAGE_CHARS:
            units.append(Unit(text=text, page=i + 1))
            continue
        pdf = pdf or pdfium.PdfDocument(str(path))
        img = pdf[i].render(scale=300 / 72).to_pil()
        ocr = _ocr_image(img)
        if len(ocr) > len(text):
            print(f"  [OCR used for page {i + 1} of {path.name}]")
            units.append(Unit(text=ocr, page=i + 1, is_ocr=True))
        elif text:
            units.append(Unit(text=text, page=i + 1))
        else:
            print(f"  [WARNING: no text read from page {i + 1} of {path.name}]")
    remove_running_lines(units)
    stitch_pages(units)
    return [u for u in units if u.text.strip()]


def load_image_ocr(path: Path) -> list[Unit]:
    text = _ocr_image(ImageOps.exif_transpose(Image.open(path)))
    return [Unit(text=text, is_ocr=True)] if text else []

LOADERS = {
    "md": load_markdown,
    "pdf": load_pdf_auto,
    "docx": load_docx,
    "xlsx": load_xlsx,
    "jpg": load_image_ocr,
    "jpeg": load_image_ocr,
    "png": load_image_ocr,
}