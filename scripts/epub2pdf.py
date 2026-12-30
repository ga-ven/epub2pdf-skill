# -*- coding: utf-8 -*-
"""epub2pdf — Convert an EPUB file to PDF using headless Chrome/Edge.

Usage:
    python epub2pdf.py <input.epub> [-o output.pdf] [--keep-html]

Requires: Python 3.8+ (stdlib only). Chrome or Edge installed (auto-detected).
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

PRINT_CSS = """
@page { size: A4; margin: 17mm 15mm; }
html, body { margin: 0; padding: 0; }
body {
  font-family: "Source Han Serif SC", "Noto Serif CJK SC", "SimSun",
               "Microsoft YaHei", serif;
  font-size: 11pt; line-height: 1.8; color: #111; text-align: justify;
}
img { max-width: 100%; height: auto; }
h1, h2, h3, h4, h5, h6 { line-height: 1.45; }
.chapter { page-break-before: always; }
a { color: inherit; text-decoration: none; }
p { text-indent: 2em; }
"""


def find_browsers():
    """Return candidate browser executables, Chrome first, then Edge."""
    pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    pf = os.environ.get("ProgramFiles", r"C:\Program Files")
    lap = os.environ.get("LOCALAPPDATA", "")
    cands = [
        Path(pf86) / "Google" / "Chrome" / "Application" / "chrome.exe",
        Path(pf) / "Google" / "Chrome" / "Application" / "chrome.exe",
        Path(lap) / "Google" / "Chrome" / "Application" / "chrome.exe",
        Path(pf86) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
        Path(pf) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
        Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
        Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
    ]
    for name in ("google-chrome", "google-chrome-stable", "chromium",
                 "chromium-browser", "msedge", "chrome"):
        w = shutil.which(name)
        if w:
            cands.append(Path(w))
    seen, out = set(), []
    for c in cands:
        if c and c.exists() and str(c).lower() not in seen:
            seen.add(str(c).lower())
            out.append(c)
    return out


def parse_opf(book_dir):
    """Parse container.xml + OPF. Return (opf_dir, ordered hrefs, title)."""
    container = book_dir / "META-INF" / "container.xml"
    if not container.exists():
        sys.exit("Invalid EPUB: META-INF/container.xml missing")
    txt = container.read_text(encoding="utf-8", errors="replace")
    m = re.search(r'full-path\s*=\s*["\']([^"\']+)["\']', txt)
    if not m:
        sys.exit("Invalid EPUB: rootfile full-path missing")
    opf_path = book_dir / m.group(1)
    opf = opf_path.read_text(encoding="utf-8", errors="replace")

    t = re.search(r"<dc:title[^>]*>(.*?)</dc:title>", opf, re.S)
    title = t.group(1).strip() if t else "EPUB Book"

    manifest = {}
    for it in re.finditer(r"<item\b[^>]*>", opf):
        tag = it.group(0)
        i = re.search(r'\bid\s*=\s*["\']([^"\']+)["\']', tag)
        h = re.search(r'\bhref\s*=\s*["\']([^"\']+)["\']', tag)
        mt = re.search(r'media-type\s*=\s*["\']([^"\']+)["\']', tag)
        if i and h and mt and "xhtml" in mt.group(1):
            manifest[i.group(1)] = h.group(1)

    docs, seen = [], set()
    for ir in re.finditer(r"<itemref\b[^>]*>", opf):
        i = re.search(r'\bidref\s*=\s*["\']([^"\']+)["\']', ir.group(0))
        if not i or i.group(1) not in manifest:
            continue
        href = manifest[i.group(1)]
        if href not in seen:  # same file may be referenced by multiple ids
            seen.add(href)
            docs.append(href)
    return opf_path.parent, docs, title


def merge_html(opf_dir, docs, title):
    """Merge chapter bodies into one printable HTML inside opf_dir so
    relative image/css paths keep working."""
    parts = []
    for i, href in enumerate(docs):
        f = opf_dir / href
        if not f.exists():
            continue
        html = f.read_text(encoding="utf-8", errors="replace")
        styles = re.findall(r"<style[^>]*>.*?</style>", html, re.S | re.I)
        bm = re.search(r"<body[^>]*>(.*)</body>", html, re.S | re.I)
        body = bm.group(1) if bm else html
        brk = "" if not parts else " page-break-before: always;"
        parts.append('<div class="chapter" style="%s">\n%s\n%s\n</div>'
                     % (brk, "\n".join(styles), body))
    merged = (
        '<!DOCTYPE html>\n<html>\n<head>\n<meta charset="utf-8"/>\n'
        "<title>%s</title>\n<style>%s</style>\n</head>\n<body>\n%s\n</body>\n</html>"
        % (escape(title), PRINT_CSS, "\n\n".join(parts))
    )
    out = opf_dir / "merged_print.html"
    out.write_text(merged, encoding="utf-8")
    return out


def render_pdf(browser, html_file, pdf_out, workdir):
    """Print one PDF with headless browser. Return True on success."""
    profile = workdir / ("profile_" + browser.stem)
    if profile.exists():
        shutil.rmtree(profile, ignore_errors=True)
    cmd = [
        str(browser),
        "--headless=new",
        "--disable-gpu",
        "--no-first-run",
        "--no-pdf-header-footer",
        "--user-data-dir=" + str(profile),
        "--print-to-pdf=" + str(pdf_out),
        html_file.as_uri(),
    ]
    try:
        subprocess.Popen(
            cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "DETACHED_PROCESS", 0),
        ).wait(timeout=180)
    except (subprocess.TimeoutExpired, OSError) as e:
        print("  ! %s failed: %s" % (browser.name, e), file=sys.stderr)
        return False
    # The writing child may outlive the launcher; wait until the PDF is
    # complete and stable instead of a fixed short sleep.
    deadline = time.time() + 30
    last = -1
    while time.time() < deadline:
        if pdf_out.exists():
            try:
                size = pdf_out.stat().st_size
                if size > 1000 and size == last:
                    return pdf_out.read_bytes()[:5] == b"%PDF-"
                last = size
            except OSError:
                pass
        time.sleep(0.4)
    return False


def main():
    ap = argparse.ArgumentParser(description="Convert EPUB to PDF via headless Chrome/Edge")
    ap.add_argument("epub", help="input .epub file")
    ap.add_argument("-o", "--output", help="output PDF path (default: same name .pdf)")
    ap.add_argument("--keep-html", action="store_true",
                    help="also save the merged intermediate HTML next to the PDF")
    args = ap.parse_args()

    epub = Path(args.epub).resolve()
    if not epub.exists():
        sys.exit("input not found: %s" % epub)
    out = Path(args.output).resolve() if args.output else epub.with_suffix(".pdf")

    browsers = find_browsers()
    if not browsers:
        sys.exit("No Chrome/Edge browser found")

    with tempfile.TemporaryDirectory(prefix="epub2pdf_", ignore_cleanup_errors=True) as td:
        workdir = Path(td)
        book = workdir / "book"
        with zipfile.ZipFile(epub) as z:
            z.extractall(book)
        opf_dir, docs, title = parse_opf(book)
        if not docs:
            sys.exit("No spine documents found in OPF")
        merged = merge_html(opf_dir, docs, title)
        print("Book: %s (%d chapters)" % (title, len(docs)))

        # Render to an ASCII-only temp path first: browsers may silently fail
        # to write to paths containing CJK characters.
        tmp_pdf = workdir / "out.pdf"
        done = None
        for b in browsers:
            print("Rendering with %s ..." % b.name)
            if render_pdf(b, merged, tmp_pdf, workdir):
                done = b
                break
            print("  ! %s produced no PDF, trying next browser" % b.name, file=sys.stderr)
        if not done:
            sys.exit("All browsers failed. If running in a sandbox, retry outside it.")

        if args.keep_html:
            keep = out.with_suffix(".html")
            keep.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(merged, keep)
            print("HTML: %s" % keep)
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(tmp_pdf, out)
        print("OK  %s  (%d bytes)" % (out, out.stat().st_size))


if __name__ == "__main__":
    main()
