---
name: epub2pdf
description: Convert EPUB e-books to PDF with proper Chinese typography and per-chapter pagination using headless Chrome or Edge. Use when the user asks to convert an epub file to pdf or print an epub as pdf. Do not use for converting other formats.
---

# EPUB to PDF

Convert an EPUB file to a paginated A4 PDF. No Calibre or pandoc needed — only Python 3.8+ (stdlib) and an installed Chrome/Edge.

## Steps

1. Run the conversion script (see `scripts/epub2pdf.py` for the exact implementation):

```bash
python <skill-dir>/scripts/epub2pdf.py "input.epub" -o "output.pdf"
```

2. Confirm the script prints `OK <path> <bytes>`. It validates the PDF header internally and automatically falls back from Edge to Chrome.
3. Verify the result when in doubt — page count and text extraction with pypdf (`pip install pypdf`) if the user reports issues.

## How it works

- Extracts the EPUB, parses `container.xml` + OPF to get spine order
- Merges chapter bodies into one HTML placed inside the OPS directory so relative image/CSS paths keep working; injects A4 print CSS (each chapter starts on a new page, CJK serif fonts, justified text)
- Prints to PDF via `--headless=new --print-to-pdf` of Edge first, then Chrome
- Renders to an ASCII-only temp path first because browsers may silently fail writing to paths with CJK characters, then copies to the final path

## Notes

- Output PDF is saved next to the input by default; use `-o` to override
- `--keep-html` saves the merged intermediate HTML for debugging layout issues
- In sandboxed environments the browser may be blocked from writing its profile — retry outside the sandbox
- Fixed layout EPUBs (media overlays, heavy absolute positioning) may render imperfectly; this targets reflowable EPUBs
