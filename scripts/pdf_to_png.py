#!/usr/bin/env python3
"""Render every page of a (possibly scanned / image-only) PDF to PNG.

Usage:
    python pdf_to_png.py <source.pdf> [out_dir] [dpi]

Use this when pdftotext / pdfplumber extract no text (image-only PDF). After
rendering, Read the PNGs to verify facts against an SRT script.

Requires: pymupdf  (pip install pymupdf)
"""
import sys
import os


def main():
    if len(sys.argv) < 2:
        print("Usage: python pdf_to_png.py <source.pdf> [out_dir] [dpi]")
        sys.exit(1)
    src = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else "pdf_pages"
    dpi = int(sys.argv[3]) if len(sys.argv) > 3 else 150

    try:
        import fitz  # PyMuPDF
    except ImportError:
        print("ERROR: pymupdf not installed. Run: pip install pymupdf")
        sys.exit(1)

    if not os.path.isfile(src):
        print(f"ERROR: file not found: {src}")
        sys.exit(1)

    os.makedirs(out, exist_ok=True)
    doc = fitz.open(src)
    for i, page in enumerate(doc):
        pix = page.get_pixmap(dpi=dpi)
        path = os.path.join(out, f"page_{i + 1:02d}.png")
        pix.save(path)
    doc.close()
    print(f"rendered {len(doc)} pages -> {out}/")


if __name__ == "__main__":
    main()
