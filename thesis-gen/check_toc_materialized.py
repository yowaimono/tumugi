import argparse
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W_NS}


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", "", text or "")


def paragraph_text(paragraph: ET.Element) -> str:
    return "".join(node.text or "" for node in paragraph.findall(".//w:t", NS))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("docx_path")
    args = parser.parse_args()

    with zipfile.ZipFile(Path(args.docx_path)) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))

    paragraphs = root.findall(".//w:body/w:p", NS)

    toc_title_idx = None
    chapter1_idx = None
    for idx, paragraph in enumerate(paragraphs):
        normalized = normalize_text(paragraph_text(paragraph))
        if toc_title_idx is None and normalized == "目录":
            toc_title_idx = idx
            continue
        if toc_title_idx is not None and re.match(r"^第.+章", normalized):
            chapter1_idx = idx
            break

    if toc_title_idx is None:
        print("TOC materialization check failed:")
        print("- missing TOC title paragraph")
        return 1

    if chapter1_idx is None:
        print("TOC materialization check failed:")
        print("- missing first chapter heading after TOC title")
        return 1

    toc_entry_count = 0
    for paragraph in paragraphs[toc_title_idx + 1:chapter1_idx]:
        xml = ET.tostring(paragraph, encoding="unicode")
        has_hyperlink = "HYPERLINK" in xml
        has_pageref = "PAGEREF" in xml
        if has_hyperlink and has_pageref:
            toc_entry_count += 1

    if toc_entry_count == 0:
        print("TOC materialization check failed:")
        print("- TOC field exists but contains no materialized TOC entry paragraphs")
        return 1

    print(f"TOC materialization check passed. entries={toc_entry_count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
