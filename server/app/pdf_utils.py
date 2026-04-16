from __future__ import annotations

import re
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

import markdown

_BLOCK_TAGS = {
    "p",
    "br",
    "li",
    "ul",
    "ol",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "pre",
    "blockquote",
    "table",
    "tr",
}


class _HtmlTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:  # type: ignore[override]
        t = tag.lower()
        if t == "li":
            self.parts.append("\n• ")
        elif t in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:  # type: ignore[override]
        if tag.lower() in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:  # type: ignore[override]
        if data:
            self.parts.append(data)

    def get_text(self) -> str:
        return "".join(self.parts)


def _normalize_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _html_to_text(html: str) -> str:
    parser = _HtmlTextExtractor()
    parser.feed(html)
    parser.close()
    return _normalize_text(unescape(parser.get_text()))


def markdown_to_text(md_text: str) -> str:
    try:
        html = markdown.markdown(md_text or "", extensions=["tables", "fenced_code"])
    except Exception:
        return (md_text or "").strip()
    return _html_to_text(html)


def export_pdf_reportlab(*, md_text: str, pdf_path: Path, title: str | None = None) -> None:
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.units import mm
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.cidfonts import UnicodeCIDFont
        from reportlab.pdfgen import canvas
    except Exception as e:  # pragma: no cover - dependency error
        raise RuntimeError(
            "ReportLab not available. Install it in the Poetry environment, e.g. "
            "`poetry update reportlab` (or `poetry lock && poetry install`). "
            "Alternatively set TUMUGI_PDF_BACKEND=pandoc to use pandoc backend. "
            f"Original error: {e}"
        )

    text = markdown_to_text(md_text or "")
    if title and title.strip() and not text.strip().startswith(title.strip()):
        text = f"{title.strip()}\n\n{text}"

    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    width, height = A4
    margin = 20 * mm
    font_name = "Helvetica"
    try:
        pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
        font_name = "STSong-Light"
    except Exception:
        pass

    font_size = 12
    line_height = font_size * 1.6
    max_width = width - 2 * margin

    def wrap_text(text_value: str) -> list[str]:
        lines: list[str] = []
        for raw in text_value.splitlines():
            if not raw.strip():
                lines.append("")
                continue
            buf = ""
            for ch in raw:
                if pdfmetrics.stringWidth(buf + ch, font_name, font_size) <= max_width:
                    buf += ch
                else:
                    if buf:
                        lines.append(buf)
                    buf = ch
            if buf:
                lines.append(buf)
        return lines

    c = canvas.Canvas(str(pdf_path), pagesize=A4)
    c.setFont(font_name, font_size)
    y = height - margin
    for line in wrap_text(text):
        if y <= margin:
            c.showPage()
            c.setFont(font_name, font_size)
            y = height - margin
        c.drawString(margin, y, line)
        y -= line_height
    c.save()
