import argparse
import copy
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
ET.register_namespace("w", W_NS)
ET.register_namespace("r", R_NS)

NS = {"w": W_NS, "r": R_NS}

COVER_TEMPLATE_DOCX = "赵良强--基于PTK-Means聚类算法的个性化智慧学习系统（毕业论文）.converted.docx"
FRONT_MATTER_DEFAULTS = {
    "gradeLabel": "2022级毕业（设计）论文",
    "officeLine": "南 昌 工 程 学 院 教 务 处 订 制",
}


def qn(tag: str) -> str:
    return f"{{{W_NS}}}{tag}"


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", "", text or "")


def paragraph_text(paragraph: ET.Element) -> str:
    return "".join(node.text or "" for node in paragraph.findall(".//w:t", NS))


def is_toc_sdt(node: ET.Element) -> bool:
    if node.tag != qn("sdt"):
        return False
    gallery = node.find(".//w:docPartGallery", NS)
    return gallery is not None and gallery.get(qn("val")) == "Table of Contents"


def materialize_toc_block(body: ET.Element) -> bool:
    body_children = list(body)
    toc_sdt = next((node for node in body_children if is_toc_sdt(node)), None)
    if toc_sdt is None:
        return False

    if any(node.tag == qn("p") and normalize_text(paragraph_text(node)) == "目录" for node in body_children):
        body.remove(toc_sdt)
        return False

    sdt_content = toc_sdt.find("w:sdtContent", NS)
    toc_nodes = [] if sdt_content is None else [copy.deepcopy(child) for child in list(sdt_content) if child.tag == qn("p")]
    body.remove(toc_sdt)
    if not toc_nodes:
        return False
    set_title_paragraph(toc_nodes[0])

    body_children = list(body)
    insert_index = len(body_children)
    for index, node in enumerate(body_children):
        if node.tag == qn("p") and normalize_text(paragraph_text(node)) == "第一章绪论":
            insert_index = index
            while insert_index > 0 and body_children[insert_index - 1].tag == qn("bookmarkStart"):
                insert_index -= 1
            break

    for offset, node in enumerate(toc_nodes):
        body.insert(insert_index + offset, node)
    return True


def ensure_child(parent: ET.Element, tag: str) -> ET.Element:
    child = parent.find(f"w:{tag}", NS)
    if child is None:
        child = ET.Element(qn(tag))
        parent.append(child)
    return child


def set_attrs(node: ET.Element, attrs: dict[str, str | None]) -> None:
    node.attrib.clear()
    for key, value in attrs.items():
        if value is not None:
            node.set(qn(key), value)


def preserve_space(text_node: ET.Element, text: str) -> None:
    if text.startswith(" ") or text.endswith(" "):
        text_node.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    else:
        text_node.attrib.pop("{http://www.w3.org/XML/1998/namespace}space", None)


def style_id_by_name(styles_root: ET.Element, style_name: str) -> str | None:
    for style in styles_root.findall("w:style", NS):
        name = style.find("w:name", NS)
        if name is not None and name.get(qn("val")) == style_name:
            return style.get(qn("styleId"))
    return None


def clear_children(node: ET.Element) -> None:
    for child in list(node):
        node.remove(child)


def build_run(text: str | None = None, tab: bool = False, hint_east_asia: bool = False) -> ET.Element:
    run = ET.Element(qn("r"))
    if text is not None:
        run_pr = ET.SubElement(run, qn("rPr"))
        if hint_east_asia:
            fonts = ET.SubElement(run_pr, qn("rFonts"))
            fonts.set(qn("hint"), "eastAsia")
        size = ET.SubElement(run_pr, qn("sz"))
        size.set(qn("val"), "28")
        size_cs = ET.SubElement(run_pr, qn("szCs"))
        size_cs.set(qn("val"), "28")
        text_node = ET.SubElement(run, qn("t"))
        if text.startswith(" ") or text.endswith(" "):
            text_node.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        text_node.text = text
    elif tab:
        ET.SubElement(run, qn("tab"))
    return run


def set_title_paragraph(paragraph: ET.Element) -> None:
    bookmarks_start = [copy.deepcopy(node) for node in paragraph.findall("w:bookmarkStart", NS)]
    bookmarks_end = [copy.deepcopy(node) for node in paragraph.findall("w:bookmarkEnd", NS)]

    clear_children(paragraph)
    ppr = ET.SubElement(paragraph, qn("pPr"))
    tabs = ET.SubElement(ppr, qn("tabs"))
    left_tab = ET.SubElement(tabs, qn("tab"))
    set_attrs(left_tab, {"val": "left", "pos": "1665"})
    center_tab = ET.SubElement(tabs, qn("tab"))
    set_attrs(center_tab, {"val": "center", "pos": "4393"})
    jc = ET.SubElement(ppr, qn("jc"))
    jc.set(qn("val"), "left")
    rpr = ET.SubElement(ppr, qn("rPr"))
    sz = ET.SubElement(rpr, qn("sz"))
    sz.set(qn("val"), "28")
    sz_cs = ET.SubElement(rpr, qn("szCs"))
    sz_cs.set(qn("val"), "28")

    paragraph.append(build_run(tab=True))
    paragraph.append(build_run(tab=True))
    for node in bookmarks_start:
        paragraph.append(node)
    paragraph.append(build_run(text="目 ", hint_east_asia=True))
    paragraph.append(build_run(text=" "))
    paragraph.append(build_run(text="录", hint_east_asia=True))
    for node in bookmarks_end:
        paragraph.append(node)


def toc_level_for_text(text: str) -> int | None:
    normalized = normalize_text(text)
    normalized = re.sub(r"(?:[IVXLCDM]+|\d+)$", "", normalized)

    if re.match(r"^\d+\.\d+\.\d+", normalized):
        return 3
    if re.match(r"^\d+\.\d+", normalized):
        return 2
    if normalized in {"摘要", "Abstract", "结论与展望", "参考文献", "致谢", "附录"}:
        return 1
    if normalized.startswith("第") and "章" in normalized:
        return 1
    return None


def apply_toc_paragraph_format(paragraph: ET.Element, level: int, style_ids: dict[str, str | None]) -> None:
    style_name = {1: "toc 1", 2: "toc 2", 3: "toc 3"}[level]
    style_id = style_ids.get(style_name)

    ppr = paragraph.find("w:pPr", NS)
    if ppr is None:
        ppr = ET.Element(qn("pPr"))
        paragraph.insert(0, ppr)
    clear_children(ppr)

    if style_id:
        p_style = ET.SubElement(ppr, qn("pStyle"))
        p_style.set(qn("val"), style_id)

    tabs = ET.SubElement(ppr, qn("tabs"))
    tab = ET.SubElement(tabs, qn("tab"))
    set_attrs(tab, {"val": "right", "leader": "dot", "pos": "8777"})

    if level == 2:
        ind = ET.SubElement(ppr, qn("ind"))
        set_attrs(ind, {"left": "480", "leftChars": "200", "firstLine": "0", "firstLineChars": "0"})
    elif level == 3:
        ind = ET.SubElement(ppr, qn("ind"))
        set_attrs(ind, {"left": "960", "leftChars": "400", "firstLine": "0", "firstLineChars": "0"})
        spacing = ET.SubElement(ppr, qn("spacing"))
        set_attrs(spacing, {"line": "360", "lineRule": "auto"})
    else:
        ind = ET.SubElement(ppr, qn("ind"))
        set_attrs(ind, {"left": "0", "leftChars": "0", "firstLine": "0", "firstLineChars": "0"})

    jc = ET.SubElement(ppr, qn("jc"))
    jc.set(qn("val"), "both")

    paragraph_rpr = ET.SubElement(ppr, qn("rPr"))
    fonts = ET.SubElement(paragraph_rpr, qn("rFonts"))
    set_attrs(fonts, {"ascii": "等线", "hAnsi": "等线", "eastAsia": "等线", "cs": "Times New Roman"})
    bold = ET.SubElement(paragraph_rpr, qn("b"))
    bold.set(qn("val"), "0")
    bold_cs = ET.SubElement(paragraph_rpr, qn("bCs"))
    bold_cs.set(qn("val"), "0")
    kern = ET.SubElement(paragraph_rpr, qn("kern"))
    kern.set(qn("val"), "2")
    sz = ET.SubElement(paragraph_rpr, qn("sz"))
    sz.set(qn("val"), "21")
    sz_cs = ET.SubElement(paragraph_rpr, qn("szCs"))
    sz_cs.set(qn("val"), "22")
    lang = ET.SubElement(paragraph_rpr, qn("lang"))
    set_attrs(lang, {"val": "en-US", "eastAsia": "zh-CN"})

    for run in paragraph.findall("w:r", NS):
        for instr in run.findall("w:instrText", NS):
            text = instr.text or ""
            bookmark_match = re.search(r"_Toc\d+", text)
            if "TOC" in text:
                instr.text = ' TOC \\o "1-3" \\h \\z \\u '
            elif "HYPERLINK" in text and bookmark_match:
                instr.text = f' HYPERLINK \\l "{bookmark_match.group(0)}" '
            elif "PAGEREF" in text and bookmark_match:
                instr.text = f" PAGEREF {bookmark_match.group(0)} \\h "

        # Keep TOC visual text driven by paragraph-level formatting like the sample.
        # Direct run-level font/size/bold overrides make the rendered TOC visibly heavier.
        if run.find("w:instrText", NS) is not None:
            continue
        run_pr = run.find("w:rPr", NS)
        if run_pr is None:
            continue
        for child in list(run_pr):
            local_name = child.tag.split("}", 1)[1]
            if local_name in {"rFonts", "b", "bCs", "kern", "sz", "szCs"}:
                run_pr.remove(child)
        if len(run_pr) == 0:
            run.remove(run_pr)

        if level != 1:
            continue

        hyperlink_style_id = style_ids.get("Hyperlink")
        if not hyperlink_style_id:
            continue
        visible_text = "".join(node.text or "" for node in run.findall("w:t", NS))
        normalized_visible = normalize_text(visible_text)
        if not normalized_visible or re.fullmatch(r"[IVXLCDM\d]+", normalized_visible):
            continue
        run_pr = run.find("w:rPr", NS)
        if run_pr is None:
            run_pr = ET.Element(qn("rPr"))
            run.insert(0, run_pr)
        if run_pr.find("w:rStyle", NS) is None:
            run_style = ET.SubElement(run_pr, qn("rStyle"))
            run_style.set(qn("val"), hyperlink_style_id)


def update_style(styles_root: ET.Element, style_name: str, *, tabs: list[tuple[str, str | None, str]] | None = None,
                 ind: dict[str, str] | None = None, spacing: dict[str, str] | None = None,
                 jc_val: str | None = None, font_size: tuple[str, str] | None = None,
                 kern_val: str | None = None, fonts_map: dict[str, str] | None = None) -> None:
    style_id = style_id_by_name(styles_root, style_name)
    if not style_id:
        return
    style = styles_root.find(f".//w:style[@w:styleId='{style_id}']", NS)
    if style is None:
        return

    ppr = style.find("w:pPr", NS)
    if ppr is None:
        ppr = ET.SubElement(style, qn("pPr"))
    clear_children(ppr)

    if jc_val:
        jc = ET.SubElement(ppr, qn("jc"))
        jc.set(qn("val"), jc_val)
    if style_name == "header":
        p_bdr = ET.SubElement(ppr, qn("pBdr"))
        bottom = ET.SubElement(p_bdr, qn("bottom"))
        set_attrs(bottom, {"val": "single", "color": "auto", "sz": "6", "space": "1"})
    if ind:
        ind_node = ET.SubElement(ppr, qn("ind"))
        set_attrs(ind_node, ind)
    elif style_name in {"toc 1", "toc 2", "toc 3"}:
        ind_node = ET.SubElement(ppr, qn("ind"))
        set_attrs(ind_node, {"firstLine": "0", "firstLineChars": "0"})
    if tabs:
        tabs_node = ET.SubElement(ppr, qn("tabs"))
        for val, leader, pos in tabs:
            tab = ET.SubElement(tabs_node, qn("tab"))
            set_attrs(tab, {"val": val, "leader": leader, "pos": pos})
    if spacing:
        spacing_node = ET.SubElement(ppr, qn("spacing"))
        set_attrs(spacing_node, spacing)

    rpr = style.find("w:rPr", NS)
    wants_rpr = bool(fonts_map or font_size or kern_val)
    if not wants_rpr:
        if rpr is not None:
            style.remove(rpr)
        return

    if rpr is None:
        rpr = ET.SubElement(style, qn("rPr"))
    clear_children(rpr)
    if fonts_map:
        fonts = ET.SubElement(rpr, qn("rFonts"))
        set_attrs(fonts, fonts_map)
    if font_size:
        sz = ET.SubElement(rpr, qn("sz"))
        sz.set(qn("val"), font_size[0])
        sz_cs = ET.SubElement(rpr, qn("szCs"))
        sz_cs.set(qn("val"), font_size[1])
    if kern_val:
        kern = ET.SubElement(rpr, qn("kern"))
        kern.set(qn("val"), kern_val)


def ensure_toc1_style_emphasis(styles_root: ET.Element) -> None:
    style_id = style_id_by_name(styles_root, "toc 1")
    if not style_id:
        return
    style = styles_root.find(f".//w:style[@w:styleId='{style_id}']", NS)
    if style is None:
        return

    rpr = style.find("w:rPr", NS)
    if rpr is None:
        rpr = ET.SubElement(style, qn("rPr"))
    clear_children(rpr)
    ET.SubElement(rpr, qn("b"))
    ET.SubElement(rpr, qn("bCs"))
    ET.SubElement(rpr, qn("lang"))


def set_header_text(root: ET.Element, text: str, header_style_id: str | None) -> None:
    paragraph = root.find(".//w:p", NS)
    if paragraph is None:
        paragraph = ET.SubElement(root, qn("p"))
    clear_children(paragraph)
    ppr = ET.SubElement(paragraph, qn("pPr"))
    if header_style_id:
        p_style = ET.SubElement(ppr, qn("pStyle"))
        p_style.set(qn("val"), header_style_id)
    run = ET.SubElement(paragraph, qn("r"))
    run_pr = ET.SubElement(run, qn("rPr"))
    sz = ET.SubElement(run_pr, qn("sz"))
    sz.set(qn("val"), "18")
    sz_cs = ET.SubElement(run_pr, qn("szCs"))
    sz_cs.set(qn("val"), "18")
    text_node = ET.SubElement(run, qn("t"))
    text_node.text = text


def build_page_footer_root(footer_style_id: str | None) -> ET.Element:
    root = ET.Element(qn("ftr"))
    paragraph = ET.SubElement(root, qn("p"))
    ppr = ET.SubElement(paragraph, qn("pPr"))
    if footer_style_id:
        p_style = ET.SubElement(ppr, qn("pStyle"))
        p_style.set(qn("val"), footer_style_id)
    ind = ET.SubElement(ppr, qn("ind"))
    ind.set(qn("firstLine"), "360")
    jc = ET.SubElement(ppr, qn("jc"))
    jc.set(qn("val"), "center")

    for fld_type in ["begin", "separate", "end"]:
        run = ET.SubElement(paragraph, qn("r"))
        if fld_type == "begin":
            fld = ET.SubElement(run, qn("fldChar"))
            fld.set(qn("fldCharType"), "begin")
        elif fld_type == "separate":
            instr_run = ET.SubElement(paragraph, qn("r"))
            instr = ET.SubElement(instr_run, qn("instrText"))
            instr.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            instr.text = "PAGE   \\* MERGEFORMAT"

            fld = ET.SubElement(run, qn("fldChar"))
            fld.set(qn("fldCharType"), "separate")

            text_run = ET.SubElement(paragraph, qn("r"))
            text_run_pr = ET.SubElement(text_run, qn("rPr"))
            run_fonts = ET.SubElement(text_run_pr, qn("rFonts"))
            set_attrs(run_fonts, {"hint": "eastAsia", "ascii": "Times New Roman", "hAnsi": "Times New Roman", "eastAsia": "宋体", "cs": "Times New Roman"})
            run_lang = ET.SubElement(text_run_pr, qn("lang"))
            set_attrs(run_lang, {"val": "en-US", "eastAsia": "zh-CN"})
            text = ET.SubElement(text_run, qn("t"))
            text.text = "1"
        else:
            fld = ET.SubElement(run, qn("fldChar"))
            fld.set(qn("fldCharType"), "end")

    ET.SubElement(root, qn("p"))
    return root


def insert_section_break(body: ET.Element, before_index: int, sect_pr: ET.Element) -> None:
    paragraph = ET.Element(qn("p"))
    ppr = ET.SubElement(paragraph, qn("pPr"))
    ppr.append(copy.deepcopy(sect_pr))
    body.insert(before_index, paragraph)


def ensure_section_break_before(body: ET.Element, normalized_target_text: str, sect_pr: ET.Element) -> bool:
    body_children = list(body)
    target_index = None
    for index, node in enumerate(body_children):
        if node.tag == qn("p") and normalize_text(paragraph_text(node)) == normalized_target_text:
            target_index = index
            break

    if target_index is None:
        return False

    if target_index == 0 or body_children[target_index - 1].find("w:pPr/w:sectPr", NS) is None:
        insert_section_break(body, target_index, sect_pr)
    else:
        existing = body_children[target_index - 1].find("w:pPr/w:sectPr", NS)
        parent_ppr = body_children[target_index - 1].find("w:pPr", NS)
        if existing is not None and parent_ppr is not None:
            parent_ppr.remove(existing)
            parent_ppr.append(copy.deepcopy(sect_pr))

    return True


def make_section_pr(template: ET.Element, rel_ids: dict[str, str], *, header_default: str, header_even: str,
                    footer_default: str, footer_even: str, pg_fmt: str | None = None,
                    pg_start: str | None = None) -> ET.Element:
    sect_pr = copy.deepcopy(template)
    for child in list(sect_pr):
        local = child.tag.split("}", 1)[1]
        if local in {"headerReference", "footerReference", "titlePg", "pgNumType"}:
            sect_pr.remove(child)

    header_ref_default = ET.Element(qn("headerReference"))
    header_ref_default.set(f"{{{R_NS}}}id", rel_ids[header_default])
    header_ref_default.set(qn("type"), "default")
    sect_pr.insert(0, header_ref_default)

    footer_ref_default = ET.Element(qn("footerReference"))
    footer_ref_default.set(f"{{{R_NS}}}id", rel_ids[footer_default])
    footer_ref_default.set(qn("type"), "default")
    sect_pr.insert(1, footer_ref_default)

    header_ref_even = ET.Element(qn("headerReference"))
    header_ref_even.set(f"{{{R_NS}}}id", rel_ids[header_even])
    header_ref_even.set(qn("type"), "even")
    sect_pr.insert(2, header_ref_even)

    footer_ref_even = ET.Element(qn("footerReference"))
    footer_ref_even.set(f"{{{R_NS}}}id", rel_ids[footer_even])
    footer_ref_even.set(qn("type"), "even")
    sect_pr.insert(3, footer_ref_even)

    if pg_fmt is not None or pg_start is not None:
        pg_num_type = ET.Element(qn("pgNumType"))
        if pg_fmt is not None:
            pg_num_type.set(qn("fmt"), pg_fmt)
        if pg_start is not None:
            pg_num_type.set(qn("start"), pg_start)
        insert_at = 4
        for index, child in enumerate(list(sect_pr)):
            if child.tag.split("}", 1)[1] in {"pgSz", "pgMar"}:
                insert_at = index
                break
        sect_pr.insert(insert_at, pg_num_type)

    pg_mar = ensure_child(sect_pr, "pgMar")
    set_attrs(pg_mar, {
        "top": "1418",
        "right": "1418",
        "bottom": "1418",
        "left": "1701",
        "header": "851",
        "footer": "992",
        "gutter": "0",
    })
    cols = ensure_child(sect_pr, "cols")
    set_attrs(cols, {"space": "720", "num": "1"})

    return sect_pr


def set_update_fields(settings_root: ET.Element) -> None:
    node = settings_root.find("w:updateFields", NS)
    if node is None:
        node = ET.SubElement(settings_root, qn("updateFields"))
    node.set(qn("val"), "true")


def find_body_paragraph_index(body: ET.Element, normalized_target_text: str, occurrence: int = 1) -> int | None:
    seen = 0
    for index, node in enumerate(list(body)):
        if node.tag != qn("p"):
            continue
        if normalize_text(paragraph_text(node)) != normalized_target_text:
            continue
        seen += 1
        if seen == occurrence:
            return index
    return None


def extract_cover_fields(body: ET.Element, abstract_body_index: int | None) -> dict[str, str]:
    fields = {
        "school": "",
        "gradeLabel": FRONT_MATTER_DEFAULTS["gradeLabel"],
        "college": "",
        "major": "",
        "titleZh": "",
        "name": "",
        "className": "",
        "studentId": "",
        "advisor": "",
        "finishDate": "",
        "titleEn": "",
        "totalPages": "",
        "tableCount": "",
        "figureCount": "",
        "officeLine": FRONT_MATTER_DEFAULTS["officeLine"],
    }
    if abstract_body_index is None:
        return fields

    paragraph_texts = [
        paragraph_text(node).strip()
        for node in list(body)[:abstract_body_index]
        if node.tag == qn("p") and paragraph_text(node).strip()
    ]
    if paragraph_texts:
        fields["school"] = paragraph_texts[0]

    english_lines: list[str] = []
    title_candidates: list[str] = []
    for text in paragraph_texts:
        normalized = " ".join(text.split())
        compact = normalize_text(normalized)
        if re.match(r"^\d{4}级毕业（设计）论文$", compact):
            fields["gradeLabel"] = normalized
            continue
        if "教务处订制" in compact:
            fields["officeLine"] = normalized
            continue
        if compact == normalize_text(fields["school"]):
            continue
        if "系（院）" in text and "专业" in text:
            match = re.match(r"(.+?)\s*系（院）\s*(.+?)\s*专业$", text)
            if match:
                fields["college"] = match.group(1).strip()
                fields["major"] = match.group(2).strip()
            continue
        if compact.startswith("毕业设计（论文）题目"):
            value = re.sub(r"^毕业设计（论文）题目", "", compact, count=1)
            fields["titleZh"] = value
            title_candidates.append(value)
            continue
        if compact.startswith("题目：") or compact.startswith("题目:"):
            value = re.sub(r"^题目[:：]", "", compact, count=1)
            fields["titleZh"] = value
            title_candidates.append(value)
            continue
        if compact.startswith("学生姓名：") or compact.startswith("学生姓名:"):
            fields["name"] = re.sub(r"^学生姓名[:：]", "", compact, count=1)
            continue
        if compact.startswith("学生姓名"):
            fields["name"] = re.sub(r"^学生姓名", "", compact, count=1)
            continue
        if compact.startswith("班级：") or compact.startswith("班级:"):
            fields["className"] = re.sub(r"^班级[:：]", "", compact, count=1)
            continue
        if compact.startswith("班级"):
            fields["className"] = re.sub(r"^班级", "", compact, count=1)
            continue
        if compact.startswith("学号：") or compact.startswith("学号:"):
            fields["studentId"] = re.sub(r"^学号[:：]", "", compact, count=1)
            continue
        if compact.startswith("学号"):
            fields["studentId"] = re.sub(r"^学号", "", compact, count=1)
            continue
        if compact.startswith("指导教师：") or compact.startswith("指导教师:"):
            fields["advisor"] = re.sub(r"^指导教师[:：]", "", compact, count=1)
            continue
        if compact.startswith("指导教师"):
            fields["advisor"] = re.sub(r"^指导教师", "", compact, count=1)
            continue
        if compact.startswith("完成日期"):
            fields["finishDate"] = re.sub(r"^完成日期", "", normalized, count=1).strip()
            continue
        if compact.startswith("日期：") or compact.startswith("日期:"):
            fields["finishDate"] = re.sub(r"^日期[:：]", "", normalized, count=1).strip()
            continue
        if compact.startswith("总计毕业设计（论文）"):
            fields["totalPages"] = re.sub(r"\D+", "", compact)
            continue
        if compact.startswith("表格"):
            fields["tableCount"] = re.sub(r"\D+", "", compact)
            continue
        if compact.startswith("插图"):
            fields["figureCount"] = re.sub(r"\D+", "", compact)
            continue
        if re.search(r"[A-Za-z]{4,}", text):
            english_lines.append(normalized)
            continue
        if (
            compact
            and compact not in {normalize_text(fields["school"]), normalize_text(fields["officeLine"])}
            and "毕业设计（论文）" not in compact
            and "系（院）" not in normalized
            and "专业" not in normalized
            and "关键词" not in compact
        ):
            title_candidates.append(compact)

    if english_lines:
        fields["titleEn"] = " ".join(english_lines)
    if not fields["titleZh"] and title_candidates:
        fields["titleZh"] = max(title_candidates, key=len)

    return fields


def find_cover_template_docx(output_docx_path: str) -> Path | None:
    candidate = Path(__file__).resolve().with_name(COVER_TEMPLATE_DOCX)
    if candidate.exists():
        return candidate
    return None


def patch_front_cover_from_template(
    files: dict[str, bytes],
    document_root: ET.Element,
    rels_root: ET.Element,
    content_types_root: ET.Element,
    output_docx_path: str,
) -> None:
    template_path = find_cover_template_docx(output_docx_path)
    if template_path is None:
        return

    body = document_root.find("w:body", NS)
    if body is None:
        return

    current_abstract_index = find_body_paragraph_index(body, "摘要")
    if current_abstract_index is None:
        return

    fields = extract_cover_fields(body, current_abstract_index)

    with zipfile.ZipFile(template_path) as archive:
        template_document_root = ET.fromstring(archive.read("word/document.xml"))
        template_rels_root = ET.fromstring(archive.read("word/_rels/document.xml.rels"))
        template_body = template_document_root.find("w:body", NS)
        if template_body is None:
            return
        template_abstract_index = find_body_paragraph_index(template_body, "摘要")
        if template_abstract_index is None:
            return

        cover_nodes = [copy.deepcopy(node) for node in list(template_body)[:template_abstract_index]]
        cover_paragraphs = [node for node in cover_nodes if node.tag == qn("p")]
        if len(cover_paragraphs) < 46:
            return

        grade_match = re.match(r"^(\d{4})(.*)$", fields["gradeLabel"])
        grade_year = grade_match.group(1) if grade_match else "2022"
        grade_suffix = grade_match.group(2) if grade_match else "级毕业（设计）论文"
        title_head, title_tail = split_cover_title_tail(fields["titleZh"])
        year_text, month_text, day_text = parse_date_parts(fields["finishDate"])
        english_line1, english_line2 = split_english_title(fields["titleEn"])

        set_paragraph_single_run_text(cover_paragraphs[1], fields["school"])
        set_paragraph_run_texts(cover_paragraphs[2], [" ", grade_year[:-1], grade_year[-1], " ", grade_suffix])
        set_paragraph_run_texts(cover_paragraphs[4], ["     ", f" {fields['college']} ", "系（院）", " ", fields["major"], " ", "专业"])
        set_paragraph_run_texts(cover_paragraphs[7], ["题       目", "：", title_head, title_tail])
        set_paragraph_run_texts(cover_paragraphs[9], ["学 生 姓 名", "：", fields["name"], "                    "])
        set_paragraph_run_texts(cover_paragraphs[11], ["班       级", "：", fields["className"]])
        set_paragraph_run_texts(cover_paragraphs[13], ["学       号", "：", f"{fields['studentId']}                "])
        set_paragraph_run_texts(cover_paragraphs[15], ["指 导 教 师", "：", fields["advisor"], "                   "])
        set_paragraph_run_texts(
            cover_paragraphs[17],
            ["日       期", "：", f"  {year_text}  ", "年", f"  {month_text}  ", "月", f"   {day_text}   ", "日"],
        )
        set_paragraph_single_run_text(cover_paragraphs[23], fields["officeLine"])
        set_paragraph_single_run_text(cover_paragraphs[31], fields["titleZh"])
        set_paragraph_single_run_text(cover_paragraphs[33], english_line1)
        set_paragraph_single_run_text(cover_paragraphs[34], english_line2)
        set_paragraph_run_texts(cover_paragraphs[42], ["总计  毕业设计（论文）  ", " ", fields["totalPages"], "  ", "  页"])
        set_paragraph_run_texts(cover_paragraphs[43], ["  表           格   ", " ", f"{fields['tableCount']}  ", "  个"])
        set_paragraph_run_texts(cover_paragraphs[44], ["插           图   ", " ", fields["figureCount"], "  ", "  幅"])

        picture_paragraph = cover_paragraphs[25]
        imagedata = picture_paragraph.find(".//{urn:schemas-microsoft-com:vml}imagedata")
        if imagedata is not None:
            template_rel_id = imagedata.get(f"{{{R_NS}}}id")
            target = None
            for rel in template_rels_root:
                if rel.get("Id") == template_rel_id:
                    target = rel.get("Target")
                    break
            if target:
                source_part = f"word/{target}"
                suffix = Path(target).suffix.lstrip(".").lower() or "png"
                new_target = next_media_target(files, suffix)
                files[new_target] = archive.read(source_part)
                ensure_content_type_default(content_types_root, suffix, "image/png")
                new_rel_id = next_rel_id(rels_root)
                rels_root.append(
                    ET.Element(
                        f"{{{PKG_REL_NS}}}Relationship",
                        {
                            "Id": new_rel_id,
                            "Type": "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image",
                            "Target": new_target.replace("word/", "", 1),
                        },
                    )
                )
                imagedata.set(f"{{{R_NS}}}id", new_rel_id)

    current_children = list(body)
    abstract_child_index = None
    for index, node in enumerate(current_children):
        if node.tag == qn("p") and normalize_text(paragraph_text(node)) == "摘要":
            abstract_child_index = index
            break
    if abstract_child_index is None:
        return

    preserved_prefix = [
        copy.deepcopy(node)
        for node in current_children[:abstract_child_index]
        if is_toc_sdt(node) or node.tag != qn("p")
    ]

    for node in current_children[:abstract_child_index]:
        body.remove(node)

    insert_index = 0
    for node in preserved_prefix + cover_nodes:
        body.insert(insert_index, node)
        insert_index += 1


def set_paragraph_plain_text(paragraph: ET.Element, text: str) -> None:
    ppr = paragraph.find("w:pPr", NS)
    for child in list(paragraph):
        if child is not ppr:
            paragraph.remove(child)

    run = ET.SubElement(paragraph, qn("r"))
    text_node = ET.SubElement(run, qn("t"))
    preserve_space(text_node, text)
    text_node.text = text


def set_paragraph_single_run_text(paragraph: ET.Element, text: str) -> None:
    ppr = paragraph.find("w:pPr", NS)
    first_run = paragraph.find("w:r", NS)
    run_pr_template = None
    if first_run is not None:
        run_pr_template = first_run.find("w:rPr", NS)

    for child in list(paragraph):
        if child is not ppr:
            paragraph.remove(child)

    run = ET.SubElement(paragraph, qn("r"))
    if run_pr_template is not None:
        run.append(copy.deepcopy(run_pr_template))
    text_node = ET.SubElement(run, qn("t"))
    preserve_space(text_node, text)
    text_node.text = text


def set_paragraph_run_texts(paragraph: ET.Element, texts: list[str]) -> None:
    text_nodes = paragraph.findall(".//w:t", NS)
    for index, node in enumerate(text_nodes):
        text = texts[index] if index < len(texts) else ""
        preserve_space(node, text)
        node.text = text


def parse_date_parts(text: str) -> tuple[str, str, str]:
    parts = re.findall(r"\d+", text or "")
    if len(parts) >= 3:
        return parts[0], str(int(parts[1])), str(int(parts[2]))
    return "2026", "5", "20"


def split_cover_title_tail(text: str) -> tuple[str, str]:
    stripped = text.strip()
    if len(stripped) <= 12:
        return stripped, ""
    tail_len = 8 if len(stripped) >= 22 else max(4, len(stripped) // 3)
    return stripped[:-tail_len], stripped[-tail_len:]


def split_english_title(text: str) -> tuple[str, str]:
    stripped = " ".join(text.strip().split())
    if not stripped:
        return "", ""
    words = stripped.split(" ")
    if len(words) <= 2:
        return stripped, ""
    midpoint = len(stripped) // 2
    offsets = []
    cursor = 0
    for word in words[:-1]:
        cursor += len(word)
        offsets.append(cursor)
        cursor += 1
    split_at = min(offsets, key=lambda value: abs(value - midpoint))
    return stripped[:split_at].rstrip(), stripped[split_at + 1 :].lstrip()


def next_rel_id(rels_root: ET.Element) -> str:
    max_index = 0
    for rel in rels_root:
        rel_id = rel.get("Id", "")
        match = re.fullmatch(r"rId(\d+)", rel_id)
        if match:
            max_index = max(max_index, int(match.group(1)))
    return f"rId{max_index + 1}"


def next_media_target(files: dict[str, bytes], suffix: str) -> str:
    index = 1
    while True:
        candidate = f"word/media/image{index}.{suffix}"
        if candidate not in files:
            return candidate
        index += 1


def ensure_content_type_default(content_types_root: ET.Element, extension: str, content_type: str) -> None:
    namespace = {"ct": CT_NS}
    for node in content_types_root.findall("ct:Default", namespace):
        if node.get("Extension") == extension:
            node.set("ContentType", content_type)
            return
    ET.SubElement(
        content_types_root,
        f"{{{CT_NS}}}Default",
        {"Extension": extension, "ContentType": content_type},
    )


def make_cover_section_pr(template: ET.Element) -> ET.Element:
    sect_pr = copy.deepcopy(template)
    for child in list(sect_pr):
        local = child.tag.split("}", 1)[1]
        if local in {"headerReference", "footerReference", "titlePg", "pgNumType"}:
            sect_pr.remove(child)

    pg_mar = ensure_child(sect_pr, "pgMar")
    set_attrs(pg_mar, {
        "top": "1418",
        "right": "1418",
        "bottom": "1418",
        "left": "1701",
        "header": "851",
        "footer": "992",
        "gutter": "0",
    })
    cols = ensure_child(sect_pr, "cols")
    set_attrs(cols, {"space": "720", "num": "1"})
    return sect_pr


def find_layout_baseline_docx(output_docx_path: str) -> Path | None:
    output_dir = Path(output_docx_path).resolve().parent
    candidates = [
        item for item in output_dir.glob("*.toc1-fixed.docx")
        if not item.name.startswith("~$")
    ]
    if not candidates:
        return None
    candidates.sort(key=lambda item: item.stat().st_mtime, reverse=True)
    return candidates[0]


def transplant_reference_layout(document_root: ET.Element, baseline_docx_path: Path) -> None:
    with zipfile.ZipFile(baseline_docx_path) as archive:
        baseline_document_root = ET.fromstring(archive.read("word/document.xml"))

    body = document_root.find("w:body", NS)
    baseline_body = baseline_document_root.find("w:body", NS)
    if body is None or baseline_body is None:
        return

    current_abstract_index = find_body_paragraph_index(body, "摘要")
    current_first_chapter_index = find_body_paragraph_index(body, "第一章绪论")
    baseline_abstract_index = find_body_paragraph_index(baseline_body, "摘要")
    baseline_toc_index = find_body_paragraph_index(baseline_body, "目录")
    baseline_first_chapter_index = find_body_paragraph_index(baseline_body, "第一章绪论")
    if None in {current_abstract_index, current_first_chapter_index, baseline_abstract_index, baseline_toc_index, baseline_first_chapter_index}:
        return

    fields = extract_cover_fields(body, current_abstract_index)
    baseline_children = list(baseline_body)
    current_children = list(body)

    cover_children = [copy.deepcopy(node) for node in baseline_children[:baseline_abstract_index]]
    toc_start = max(0, baseline_toc_index - 2)
    toc_children = [copy.deepcopy(node) for node in baseline_children[toc_start:baseline_first_chapter_index]]
    abstract_children = [copy.deepcopy(node) for node in current_children[current_abstract_index:current_first_chapter_index]]
    body_children = [copy.deepcopy(node) for node in current_children[current_first_chapter_index:]]

    cover_paragraphs = [node for node in cover_children if node.tag == qn("p")]
    replacements = {
        0: fields["school"],
        1: "毕 业 设 计 (论 文)",
        3: f"  {fields['college']}  系（院） {fields['major']}专业",
        6: f"毕业设计（论文）题目  {fields['titleZh']}",
        11: f"     学生姓名              {fields['name']}               ",
        13: f"     班    级      {fields['className']}      ",
        15: f"     学    号             {fields['studentId']}             ",
        17: f"     指导教师             {fields['advisor']}          ",
        23: f"完成日期  {fields['finishDate']}",
        25: fields["titleZh"],
        27: fields["titleEn"],
        29: f"总计  毕业设计（论文）    {fields['totalPages']}  页",
        30: f"      表          格      {fields['tableCount']}  个",
        31: f"      插          图      {fields['figureCount']}   幅",
    }
    for index, text in replacements.items():
        if index < len(cover_paragraphs) and text:
            set_paragraph_plain_text(cover_paragraphs[index], text)

    for child in list(body):
        body.remove(child)
    for node in cover_children + abstract_children + toc_children + body_children:
        body.append(node)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("input_docx")
    parser.add_argument("output_docx")
    args = parser.parse_args()

    with zipfile.ZipFile(args.input_docx) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}

    document_root = ET.fromstring(files["word/document.xml"])
    styles_root = ET.fromstring(files["word/styles.xml"])
    settings_root = ET.fromstring(files["word/settings.xml"])
    rels_root = ET.fromstring(files["word/_rels/document.xml.rels"])
    content_types_root = ET.fromstring(files["[Content_Types].xml"])

    style_ids = {
        "toc 1": style_id_by_name(styles_root, "toc 1"),
        "toc 2": style_id_by_name(styles_root, "toc 2"),
        "toc 3": style_id_by_name(styles_root, "toc 3"),
        "Hyperlink": style_id_by_name(styles_root, "Hyperlink"),
        "header": style_id_by_name(styles_root, "header"),
        "footer": style_id_by_name(styles_root, "footer"),
    }

    rel_ids = {}
    for rel in rels_root:
        target = rel.get("Target")
        rel_id = rel.get("Id")
        if target and rel_id:
            rel_ids[target] = rel_id

    update_style(
        styles_root,
        "toc 1",
        tabs=[("right", "dot", "8777")],
    )
    update_style(
        styles_root,
        "toc 2",
        tabs=[("right", "dot", "8777")],
        ind={"left": "480", "leftChars": "200", "firstLine": "0", "firstLineChars": "0"},
    )
    update_style(
        styles_root,
        "toc 3",
        tabs=[("right", "dot", "8777")],
        ind={"left": "960", "leftChars": "400", "firstLine": "0", "firstLineChars": "0"},
        spacing={"line": "360", "lineRule": "auto"},
    )
    update_style(
        styles_root,
        "header",
        tabs=[("center", None, "4153"), ("right", None, "8306")],
        ind={"firstLine": "0", "firstLineChars": "0"},
        jc_val="center",
        font_size=("18", "18"),
        kern_val="2",
    )
    ensure_toc1_style_emphasis(styles_root)

    body = document_root.find("w:body", NS)
    if body is None:
        raise RuntimeError("Cannot locate document body.")
    layout_baseline_docx = find_layout_baseline_docx(args.output_docx)
    if layout_baseline_docx is not None:
        transplant_reference_layout(document_root, layout_baseline_docx)
        body = document_root.find("w:body", NS)
        if body is None:
            raise RuntimeError("Cannot locate document body after layout transplant.")
    patch_front_cover_from_template(files, document_root, rels_root, content_types_root, args.output_docx)
    body = document_root.find("w:body", NS)
    if body is None:
        raise RuntimeError("Cannot locate document body after cover patch.")
    materialize_toc_block(body)

    paragraphs = document_root.findall(".//w:body/w:p", NS)
    title_index = None
    abstract_index = None
    abstract_en_index = None
    first_chapter_index = None
    for index, paragraph in enumerate(paragraphs):
        normalized = normalize_text(paragraph_text(paragraph))
        if normalized == "摘要" and abstract_index is None:
            abstract_index = index
        if normalized == "Abstract" and abstract_en_index is None:
            abstract_en_index = index
        if normalized == "目录":
            title_index = index
            set_title_paragraph(paragraph)
        if normalized == "第一章绪论" and first_chapter_index is None:
            first_chapter_index = index

    if title_index is None or abstract_index is None or first_chapter_index is None:
        set_update_fields(settings_root)
        files["word/document.xml"] = ET.tostring(document_root, encoding="utf-8", xml_declaration=True)
        files["word/styles.xml"] = ET.tostring(styles_root, encoding="utf-8", xml_declaration=True)
        files["word/settings.xml"] = ET.tostring(settings_root, encoding="utf-8", xml_declaration=True)
        files["word/_rels/document.xml.rels"] = ET.tostring(rels_root, encoding="utf-8", xml_declaration=True)
        files["[Content_Types].xml"] = ET.tostring(content_types_root, encoding="utf-8", xml_declaration=True)
        with zipfile.ZipFile(args.output_docx, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, content in files.items():
                archive.writestr(name, content)
        print(f"Skipped TOC patch (no TOC title found): {args.output_docx}")
        return 0

    toc_end = len(paragraphs)
    for index in range(title_index + 1, len(paragraphs)):
        paragraph = paragraphs[index]
        has_field = paragraph.find(".//w:fldChar", NS) is not None
        normalized = normalize_text(paragraph_text(paragraph))
        if index > title_index + 1 and not has_field and normalized.startswith("第一章"):
            toc_end = index
            break

    for index in range(title_index + 1, toc_end):
        paragraph = paragraphs[index]
        level = toc_level_for_text(paragraph_text(paragraph))
        if level is None:
            continue
        apply_toc_paragraph_format(paragraph, level, style_ids)

    section_templates = document_root.findall(".//w:sectPr", NS)
    if len(section_templates) >= 2:
        front_template = section_templates[1]
    else:
        front_template = section_templates[0]
    body_template = section_templates[-1]

    for footer_part in ["word/footer4.xml", "word/footer5.xml", "word/footer6.xml", "word/footer7.xml"]:
        if footer_part in files:
            footer_root = build_page_footer_root(style_ids["footer"])
            files[footer_part] = ET.tostring(footer_root, encoding="utf-8", xml_declaration=True)

    cover_break_sect = make_cover_section_pr(front_template)
    zh_abstract_break_sect = make_section_pr(
        front_template,
        rel_ids,
        header_default="header1.xml",
        header_even="header2.xml",
        footer_default="footer4.xml",
        footer_even="footer5.xml",
        pg_fmt="upperRoman",
        pg_start="1",
    )
    en_abstract_break_sect = make_section_pr(
        front_template,
        rel_ids,
        header_default="header1.xml",
        header_even="header2.xml",
        footer_default="footer4.xml",
        footer_even="footer5.xml",
        pg_fmt="upperRoman",
    )
    toc_break_sect = make_section_pr(
        front_template,
        rel_ids,
        header_default="header4.xml",
        header_even="header5.xml",
        footer_default="footer4.xml",
        footer_even="footer5.xml",
        pg_fmt="upperRoman",
    )
    final_body_sect = make_section_pr(
        body_template,
        rel_ids,
        header_default="header6.xml",
        header_even="header7.xml",
        footer_default="footer6.xml",
        footer_even="footer7.xml",
        pg_start="1",
    )

    ensure_section_break_before(body, "摘要", cover_break_sect)
    if abstract_en_index is not None:
        ensure_section_break_before(body, "Abstract", zh_abstract_break_sect)
    ensure_section_break_before(body, "目录", en_abstract_break_sect)
    ensure_section_break_before(body, "第一章绪论", toc_break_sect)

    tail_sect = body.find("w:sectPr", NS)
    if tail_sect is not None:
        body.remove(tail_sect)
    body.append(final_body_sect)

    header_plan = {
        "word/header1.xml": "摘  要",
        "word/header2.xml": "摘  要",
        "word/header4.xml": "目录",
        "word/header5.xml": "目录",
        "word/header6.xml": "南昌工程学院本科毕业论文",
        "word/header7.xml": "南昌工程学院本科毕业论文",
    }
    for part, text in header_plan.items():
        if part not in files:
            continue
        root = ET.fromstring(files[part])
        set_header_text(root, text, style_ids["header"])
        files[part] = ET.tostring(root, encoding="utf-8", xml_declaration=True)

    set_update_fields(settings_root)

    files["word/document.xml"] = ET.tostring(document_root, encoding="utf-8", xml_declaration=True)
    files["word/styles.xml"] = ET.tostring(styles_root, encoding="utf-8", xml_declaration=True)
    files["word/settings.xml"] = ET.tostring(settings_root, encoding="utf-8", xml_declaration=True)
    files["word/_rels/document.xml.rels"] = ET.tostring(rels_root, encoding="utf-8", xml_declaration=True)
    files["[Content_Types].xml"] = ET.tostring(content_types_root, encoding="utf-8", xml_declaration=True)

    with zipfile.ZipFile(args.output_docx, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)

    print(f"Patched: {args.output_docx}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
