"""Text from a PDF with two libraries. Run in the requirements-db.txt environment."""
import io

import pymupdf
from pypdf import PdfReader


def make_pdf():
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 40), "Acme India. Internal use only.", fontsize=8)
    page.insert_text((72, 90), "Travel limits", fontsize=18)
    rows = [("City type", "Hotel cap"), ("Metro", "INR 7000"), ("Other", "INR 4500")]
    for r, row in enumerate(rows):
        for c, cell in enumerate(row):
            box = pymupdf.Rect(72 + 150 * c, 120 + 24 * r, 222 + 150 * c, 144 + 24 * r)
            page.draw_rect(box)
            page.insert_text((box.x0 + 6, box.y0 + 16), cell, fontsize=11)
    return doc.tobytes()


data = make_pdf()
print("--- pypdf\n" + PdfReader(io.BytesIO(data)).pages[0].extract_text())
page = pymupdf.open(stream=data, filetype="pdf")[0]
print("--- pymupdf font sizes (a simple way to find headings)")
for block in page.get_text("dict")["blocks"]:
    for line in block.get("lines", []):
        for span in line["spans"]:
            print(f'{span["size"]:>5.0f}  {span["text"]}')
print("--- pymupdf table detection")
for table in page.find_tables().tables:
    print(table.to_markdown())
