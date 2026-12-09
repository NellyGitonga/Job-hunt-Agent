#!/usr/bin/env python3
"""Turn a tailored CV / cover letter written in simple Markdown into ATS-friendly files.

Usage: render_docs.py INPUT.md --out-dir DIR [--basename NAME] [--formats docx,pdf,txt]

DOCX is written directly (no Word, pandoc or LibreOffice needed). PDF uses headless
Chrome/Edge if installed (set CHROME_PATH to point at it); otherwise it is skipped with a note.

Markdown supported:  # Name   ## Section   ### Role line   - bullet   **bold**   plain text
ATS rules applied: one column, no tables/images/text boxes/headers/footers, standard headings,
real text, Calibri 11pt.
"""
from __future__ import annotations

import argparse
import html
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path


def parse(md: str) -> list[tuple[str, str]]:
    blocks = []
    for raw in md.splitlines():
        line = raw.rstrip()
        if not line.strip():
            blocks.append(("blank", ""))
        elif line.startswith("### "):
            blocks.append(("h3", line[4:].strip()))
        elif line.startswith("## "):
            blocks.append(("h2", line[3:].strip()))
        elif line.startswith("# "):
            blocks.append(("h1", line[2:].strip()))
        elif re.match(r"^\s*[-*] ", line):
            blocks.append(("li", re.sub(r"^\s*[-*] ", "", line)))
        else:
            blocks.append(("p", line.strip()))
    return blocks


def runs(text: str) -> list[tuple[str, bool]]:
    out = []
    for i, part in enumerate(re.split(r"\*\*(.+?)\*\*", text)):
        if part:
            out.append((part, i % 2 == 1))
    return out


# ---------- DOCX ----------
def _run_xml(text: str, bold: bool, size: int) -> str:
    rpr = f'<w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>{"<w:b/>" if bold else ""}' \
          f'<w:sz w:val="{size}"/></w:rPr>'
    return f'<w:r>{rpr}<w:t xml:space="preserve">{html.escape(text, quote=False)}</w:t></w:r>'


def _para(text: str, size=22, bold=False, before=0, after=60, center=False, bullet=False, border=False) -> str:
    ppr = f'<w:spacing w:before="{before}" w:after="{after}"/>'
    if center:
        ppr += '<w:jc w:val="center"/>'
    if bullet:
        ppr = '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>' + ppr
    if border:
        ppr += '<w:pBdr><w:bottom w:val="single" w:sz="4" w:space="1" w:color="808080"/></w:pBdr>'
    body = "".join(_run_xml(t, bold or b, size) for t, b in runs(text))
    return f"<w:p><w:pPr>{ppr}</w:pPr>{body}</w:p>"


def to_docx(blocks, path: Path) -> None:
    paras = []
    for kind, text in blocks:
        if kind == "h1":
            paras.append(_para(text, size=32, bold=True, after=40, center=True))
        elif kind == "h2":
            paras.append(_para(text.upper(), size=24, bold=True, before=200, after=80, border=True))
        elif kind == "h3":
            paras.append(_para(text, size=22, bold=True, before=120, after=40))
        elif kind == "li":
            paras.append(_para(text, bullet=True, after=20))
        elif kind == "p":
            centered = bool(paras) and len(paras) == 1  # contact line under the name
            paras.append(_para(text, center=centered, after=80))
    ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    document = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {ns}><w:body>'
                + "".join(paras) +
                '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1000" w:right="1000" '
                'w:bottom="1000" w:left="1000" w:header="0" w:footer="0" w:gutter="0"/></w:sectPr>'
                '</w:body></w:document>')
    numbering = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:numbering {ns}>'
                 '<w:abstractNum w:abstractNumId="0"><w:lvl w:ilvl="0"><w:start w:val="1"/>'
                 '<w:numFmt w:val="bullet"/><w:lvlText w:val="•"/><w:lvlJc w:val="left"/>'
                 '<w:pPr><w:ind w:left="360" w:hanging="260"/></w:pPr></w:lvl></w:abstractNum>'
                 '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>')
    content_types = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                     '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                     '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                     '<Default Extension="xml" ContentType="application/xml"/>'
                     '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                     '<Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>'
                     '</Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '</Relationships>')
    doc_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/numbering" Target="numbering.xml"/>'
                '</Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", rels)
        z.writestr("word/document.xml", document)
        z.writestr("word/numbering.xml", numbering)
        z.writestr("word/_rels/document.xml.rels", doc_rels)


# ---------- HTML / PDF / TXT ----------
def _inline_html(text: str) -> str:
    return "".join(f"<b>{html.escape(t)}</b>" if b else html.escape(t) for t, b in runs(text))


def to_html(blocks) -> str:
    out, in_list = [], False
    for kind, text in blocks:
        if kind != "li" and in_list:
            out.append("</ul>"); in_list = False
        if kind == "li":
            if not in_list:
                out.append("<ul>"); in_list = True
            out.append(f"<li>{_inline_html(text)}</li>")
        elif kind in ("h1", "h2", "h3"):
            out.append(f"<{kind}>{_inline_html(text)}</{kind}>")
        elif kind == "p":
            out.append(f"<p>{_inline_html(text)}</p>")
    if in_list:
        out.append("</ul>")
    css = ("@page{size:A4;margin:16mm}body{font-family:Calibri,Arial,sans-serif;font-size:11pt;"
           "line-height:1.3;color:#000}h1{text-align:center;font-size:16pt;margin:0 0 2pt}"
           "h1+p{text-align:center;margin-top:0}h2{font-size:12pt;text-transform:uppercase;"
           "border-bottom:1px solid #888;margin:12pt 0 4pt}h3{font-size:11pt;margin:8pt 0 2pt}"
           "ul{margin:2pt 0 4pt 16pt;padding:0}li{margin:0 0 1pt}p{margin:0 0 5pt}")
    return f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{css}</style></head><body>{''.join(out)}</body></html>"


def to_txt(blocks) -> str:
    lines = []
    for kind, text in blocks:
        plain = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
        lines.append({"h2": f"\n{plain.upper()}", "li": f"- {plain}", "blank": ""}.get(kind, plain))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip() + "\n"


def find_chrome() -> str | None:
    if os.environ.get("CHROME_PATH"):
        return os.environ["CHROME_PATH"]
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "msedge"):
        if shutil.which(name):
            return shutil.which(name)
    candidates = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                  "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]
    for env in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        base = os.environ.get(env)
        if base:
            candidates += [os.path.join(base, "Google", "Chrome", "Application", "chrome.exe"),
                           os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe")]
    return next((c for c in candidates if os.path.exists(c)), None)


def to_pdf(html_text: str, path: Path) -> bool:
    chrome = find_chrome()
    if not chrome:
        print("note: Chrome/Edge not found - PDF skipped (DOCX and TXT still created)")
        return False
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "doc.html"
        src.write_text(html_text, encoding="utf-8")
        res = subprocess.run([chrome, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                              f"--print-to-pdf={path}", src.as_uri()], capture_output=True, timeout=90)
    return res.returncode == 0 and path.exists()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--basename")
    ap.add_argument("--formats", default="docx,pdf,txt")
    a = ap.parse_args()
    src = Path(a.input).expanduser()
    out_dir = Path(a.out_dir).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    base = re.sub(r"[^A-Za-z0-9_.-]+", "_", a.basename or src.stem)
    blocks = parse(src.read_text(encoding="utf-8"))
    made = []
    old_umask = os.umask(0o077)
    try:
        fmts = {f.strip() for f in a.formats.split(",")}
        if "docx" in fmts:
            to_docx(blocks, out_dir / f"{base}.docx"); made.append(f"{base}.docx")
        if "txt" in fmts:
            (out_dir / f"{base}.txt").write_text(to_txt(blocks), encoding="utf-8"); made.append(f"{base}.txt")
        if "pdf" in fmts and to_pdf(to_html(blocks), out_dir / f"{base}.pdf"):
            made.append(f"{base}.pdf")
    finally:
        os.umask(old_umask)
    for m in made:
        print(out_dir / m)


if __name__ == "__main__":
    main()
