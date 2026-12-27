"""Layout and table extraction: PDF text layer, Docling, and plain OCR.

    python -B ex02_layout_tables.py
The first Docling run downloads its layout and table models (about 500 MB).
"""
import json
import time

import pypdfium2 as pdfium
import pytesseract
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions, TesseractCliOcrOptions
from docling.document_converter import DocumentConverter, ImageFormatOption, PdfFormatOption
from PIL import Image

from common import SAMPLES, THREADS, set_threads
from metrics import cell_accuracy

set_threads()
truth = json.loads((SAMPLES / "plans_truth.json").read_text())


def docling_converter(ocr):
    options = PdfPipelineOptions()
    options.do_ocr = ocr
    options.accelerator_options.num_threads = THREADS
    options.accelerator_options.device = "cpu"
    if ocr:
        options.ocr_options = TesseractCliOcrOptions(lang=["eng"])
    return DocumentConverter(format_options={
        InputFormat.PDF: PdfFormatOption(pipeline_options=options),
        InputFormat.IMAGE: ImageFormatOption(pipeline_options=options)})


def table_rows(document):
    frame = document.tables[0].export_to_dataframe(doc=document)
    return [list(map(str, frame.columns))] + frame.astype(str).values.tolist()


def exact(rows):
    """Strict score: the cell text must match character for character."""
    pairs = [(v, rows[r][c] if r < len(rows) and c < len(rows[r]) else None)
             for r, row in enumerate(truth) for c, v in enumerate(row)]
    return sum(a == b for a, b in pairs) / len(pairs)


def plain_rows(text):
    """What you get if you split plain text into lines and words: no table model."""
    lines = [ln for ln in text.splitlines() if ln.strip()]
    start = next((i for i, ln in enumerate(lines) if ln.startswith("Plan")), len(lines))
    return [ln.split() for ln in lines[start:start + len(truth)]]


print("1. Text layer of the digital PDF (no model)")
start = time.perf_counter()
page = pdfium.PdfDocument(str(SAMPLES / "plans.pdf"))[0]
text = page.get_textpage().get_text_range()
print(f"   cell accuracy {cell_accuracy(truth, plain_rows(text)):.2f}, {time.perf_counter() - start:.2f} s")

print("2. Tesseract on the scan, split on spaces")
start = time.perf_counter()
text = pytesseract.image_to_string(Image.open(SAMPLES / "plans_scan.png"))
print(f"   cell accuracy {cell_accuracy(truth, plain_rows(text)):.2f}, {time.perf_counter() - start:.2f} s")

for number, (label, source, ocr) in enumerate(
        [("digital PDF", "plans.pdf", False), ("scan", "plans_scan.png", True)], start=3):
    converter = docling_converter(ocr)
    start = time.perf_counter()
    result = converter.convert(SAMPLES / source)
    first = time.perf_counter() - start
    start = time.perf_counter()
    result = converter.convert(SAMPLES / source)
    again = time.perf_counter() - start
    doc = result.document
    rows = table_rows(doc)
    print(f"{number}. Docling on the {label}: cell accuracy {cell_accuracy(truth, rows):.2f} "
          f"(exact text {exact(rows):.2f}), first call {first:.1f} s, second call {again:.1f} s")
    print("   layout items:", [(str(item.label.value), item.text[:24]) for item, _ in doc.iterate_items()
                               if getattr(item, "text", None)][:5])
    if number == 4:
        print("\nMarkdown from the scan:\n" + doc.export_to_markdown())
