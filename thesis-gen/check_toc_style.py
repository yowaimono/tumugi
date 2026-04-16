import argparse
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS = {"w": W_NS, "r": R_NS}


def qn(tag: str) -> str:
    return f"{{{W_NS}}}{tag}"


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", "", text or "")


def paragraph_text(paragraph: ET.Element) -> str:
    return "".join(node.text or "" for node in paragraph.findall(".//w:t", NS))


def child_map(parent: ET.Element) -> dict:
    return {child.tag: child for child in list(parent)}


def style_id_by_name(styles_root: ET.Element, style_name: str) -> str | None:
    for style in styles_root.findall("w:style", NS):
        name = style.find("w:name", NS)
        if name is not None and name.get(qn("val")) == style_name:
            return style.get(qn("styleId"))
    return None


def get_header_targets(rels_root: ET.Element) -> dict[str, str]:
    rel_map = {}
    for rel in rels_root:
        rel_id = rel.get("Id")
        target = rel.get("Target")
        if rel_id and target:
            rel_map[rel_id] = target
    return rel_map


def iter_body_children(root: ET.Element):
    body = root.find("w:body", NS)
    if body is None:
        return []
    return list(body)


def header_texts(archive: zipfile.ZipFile) -> dict[str, str]:
    rels_root = ET.fromstring(archive.read("word/_rels/document.xml.rels"))
    doc_root = ET.fromstring(archive.read("word/document.xml"))
    rel_map = get_header_targets(rels_root)
    texts = {}
    for sect in doc_root.findall(".//w:sectPr", NS):
        for header_ref in sect.findall("w:headerReference", NS):
            rel_id = header_ref.get(f"{{{R_NS}}}id")
            target = rel_map.get(rel_id)
            if not target:
                continue
            part = f"word/{target}"
            if part in texts:
                continue
            try:
                root = ET.fromstring(archive.read(part))
            except KeyError:
                continue
            text = "".join(paragraph_text(p) for p in root.findall(".//w:p", NS)).strip()
            texts[target] = text
    return texts


def fail_if(condition: bool, message: str, failures: list[str]) -> None:
    if condition:
        failures.append(message)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("docx_path")
    args = parser.parse_args()

    failures: list[str] = []

    with zipfile.ZipFile(args.docx_path) as archive:
        document_root = ET.fromstring(archive.read("word/document.xml"))
        styles_root = ET.fromstring(archive.read("word/styles.xml"))
        settings_root = ET.fromstring(archive.read("word/settings.xml"))
        headers = header_texts(archive)

    paragraphs = document_root.findall(".//w:body/w:p", NS)
    title = None
    title_ppr = None
    for paragraph in paragraphs:
        if normalize_text(paragraph_text(paragraph)) == "目录":
            title = paragraph
            title_ppr = paragraph.find("w:pPr", NS)
            break

    if title is None or title_ppr is None:
        failures.append("missing TOC title paragraph")
    else:
        ppr_children = child_map(title_ppr)
        tabs = title_ppr.find("w:tabs", NS)
        tab_positions = []
        if tabs is not None:
            tab_positions = [tab.get(qn("pos")) for tab in tabs.findall("w:tab", NS)]
        fail_if(tab_positions != ["1665", "4393"], f"TOC title tabs mismatch: {tab_positions}", failures)

        jc = title_ppr.find("w:jc", NS)
        fail_if(jc is None or jc.get(qn("val")) != "left", "TOC title is not left aligned with sample tabs", failures)
        fail_if(qn("keepNext") in ppr_children, "TOC title still has keepNext", failures)
        fail_if(qn("keepLines") in ppr_children, "TOC title still has keepLines", failures)
        fail_if(qn("bidi") in ppr_children, "TOC title still has bidi flag", failures)

        for run in title.findall("w:r", NS):
            run_pr = run.find("w:rPr", NS)
            if run_pr is None:
                continue
            bold = run_pr.find("w:b", NS)
            fail_if(bold is not None, "TOC title still contains bold formatting", failures)

    style_expectations = {
        "toc 1": {"tabs": [("right", "dot", "8777")], "ind": None},
        "toc 2": {"tabs": [("right", "dot", "8777")], "ind": {"left": "480", "leftChars": "200"}},
        "toc 3": {"tabs": [("right", "dot", "8777")], "ind": {"left": "960", "leftChars": "400"}},
        "header": {"tabs": [("center", None, "4153"), ("right", None, "8306")]},
    }

    normal_first_line = None
    normal_first_line_chars = None
    normal_style_id = style_id_by_name(styles_root, "Normal")
    if normal_style_id:
        normal_style = styles_root.find(f".//w:style[@w:styleId='{normal_style_id}']", NS)
        if normal_style is not None:
            normal_ppr = normal_style.find("w:pPr", NS)
            if normal_ppr is not None:
                normal_ind = normal_ppr.find("w:ind", NS)
                if normal_ind is not None:
                    normal_first_line = normal_ind.get(qn("firstLine"))
                    normal_first_line_chars = normal_ind.get(qn("firstLineChars"))

    for style_name, expected in style_expectations.items():
        style_id = style_id_by_name(styles_root, style_name)
        if not style_id:
            failures.append(f"missing style named '{style_name}'")
            continue
        style = styles_root.find(f".//w:style[@w:styleId='{style_id}']", NS)
        if style is None:
            failures.append(f"missing style node for '{style_name}'")
            continue

        ppr = style.find("w:pPr", NS)
        if ppr is None:
            failures.append(f"style '{style_name}' has no pPr")
            continue

        tabs = []
        tabs_node = ppr.find("w:tabs", NS)
        if tabs_node is not None:
            for tab in tabs_node.findall("w:tab", NS):
                tabs.append((tab.get(qn("val")), tab.get(qn("leader")), tab.get(qn("pos"))))
        if "tabs" in expected:
            fail_if(tabs != expected["tabs"], f"style '{style_name}' tabs mismatch: {tabs}", failures)

        expected_ind = expected.get("ind")
        ind_node = ppr.find("w:ind", NS)
        if expected_ind is not None:
            actual_ind = {}
            if ind_node is not None:
                actual_ind = {
                    "left": ind_node.get(qn("left")),
                    "leftChars": ind_node.get(qn("leftChars")),
                }
            fail_if(actual_ind != expected_ind, f"style '{style_name}' indent mismatch: {actual_ind}", failures)

        if style_name in {"toc 1", "toc 2", "toc 3"}:
            actual_first_line = None if ind_node is None else ind_node.get(qn("firstLine"))
            actual_first_line_chars = None if ind_node is None else ind_node.get(qn("firstLineChars"))
            fail_if(
                (
                    (normal_first_line not in {None, "0"} and actual_first_line != "0")
                    or (normal_first_line_chars not in {None, "0"} and actual_first_line_chars != "0")
                ),
                f"style '{style_name}' still inherits first-line indent from Normal",
                failures,
            )

        if style_name == "header":
            p_bdr = ppr.find("w:pBdr", NS)
            bottom = None if p_bdr is None else p_bdr.find("w:bottom", NS)
            fail_if(
                bottom is None or bottom.get(qn("val")) != "single" or bottom.get(qn("sz")) != "6",
                "style 'header' is missing the sample bottom border",
                failures,
            )

        if style_name in {"toc 1", "toc 2", "toc 3"}:
            rpr = style.find("w:rPr", NS)
            if rpr is not None:
                fail_if(
                    any(rpr.find(f"w:{tag}", NS) is not None for tag in ["rFonts", "sz", "szCs", "kern"]),
                    f"style '{style_name}' still has direct font overrides unlike the sample",
                    failures,
                )

    update_fields = settings_root.find("w:updateFields", NS)
    fail_if(
        update_fields is None or update_fields.get(qn("val")) not in {"true", "1", "on"},
        "settings.xml does not enable updateFields",
        failures,
    )

    expected_headers = {
        "header1.xml": "摘  要",
        "header2.xml": "摘  要",
        "header4.xml": "目录",
        "header5.xml": "目录",
        "header6.xml": "南昌工程学院本科毕业论文",
        "header7.xml": "南昌工程学院本科毕业论文",
    }
    for name, expected_text in expected_headers.items():
        actual = headers.get(name, "")
        fail_if(actual != expected_text, f"{name} mismatch: '{actual}'", failures)

    body_children = iter_body_children(document_root)
    title_pos = None
    chapter_pos = None
    sect_positions = []
    for idx, node in enumerate(body_children):
        if node.tag != qn("p"):
            continue
        text = normalize_text(paragraph_text(node))
        if text == "目录":
            title_pos = idx
        if text == "第一章绪论" and chapter_pos is None:
            chapter_pos = idx
        if node.find("w:pPr/w:sectPr", NS) is not None:
            sect_positions.append(idx)

    fail_if(title_pos is None, "body is missing TOC title paragraph", failures)
    fail_if(chapter_pos is None, "body is missing first chapter paragraph", failures)
    if title_pos is not None:
        fail_if(title_pos - 1 not in sect_positions, "missing section break immediately before TOC title", failures)
    if chapter_pos is not None:
        fail_if(chapter_pos - 1 not in sect_positions, "missing section break immediately before first chapter", failures)
    fail_if(len(document_root.findall(".//w:sectPr", NS)) < 5, "section count is still lower than the sample structure", failures)

    for paragraph in paragraphs:
        text = normalize_text(paragraph_text(paragraph))
        level = None
        if text.startswith("摘要") or text.startswith("Abstract") or text.startswith("第") or text.startswith("结论与展望"):
            level = 1
        if re.match(r"^\d+\.\d+", text):
            level = 2
        if re.match(r"^\d+\.\d+\.\d+", text):
            level = 3
        if level is None:
            continue
        if paragraph.find(".//w:fldChar", NS) is None:
            continue
        ppr = paragraph.find("w:pPr", NS)
        if ppr is None:
            failures.append(f"TOC paragraph missing pPr: {text[:30]}")
            continue
        ind = ppr.find("w:ind", NS)
        if ind is not None:
            first_line = ind.get(qn("firstLine"))
            first_line_chars = ind.get(qn("firstLineChars"))
            fail_if(
                (
                    (normal_first_line not in {None, "0"} and first_line != "0")
                    or (normal_first_line_chars not in {None, "0"} and first_line_chars != "0")
                ),
                f"TOC paragraph still has first-line indent leak: {text[:30]}",
                failures,
            )

        for run in paragraph.findall("w:r", NS):
            if run.find("w:instrText", NS) is not None:
                continue
            if not any((node.text or "").strip() for node in run.findall(".//w:t", NS)):
                continue
            run_pr = run.find("w:rPr", NS)
            if run_pr is None:
                continue
            fail_if(
                any(run_pr.find(f"w:{tag}", NS) is not None for tag in ["rFonts", "b", "bCs", "kern", "sz", "szCs"]),
                f"TOC run still has direct font formatting: {text[:30]}",
                failures,
            )

    if failures:
        print("TOC style check failed:")
        for item in failures:
            print(f"- {item}")
        return 1

    print("TOC style check passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
