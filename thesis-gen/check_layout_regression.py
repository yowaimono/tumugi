import argparse
import re
from pathlib import Path

from docx import Document


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("docx_path")
    args = parser.parse_args()

    doc = Document(str(Path(args.docx_path)))
    paragraphs = [(idx, p.style.name, p.text.replace("\t", "<TAB>").strip()) for idx, p in enumerate(doc.paragraphs)]

    failures: list[str] = []

    def first_index(text: str) -> int | None:
        for idx, _, paragraph_text in paragraphs:
            if paragraph_text == text:
                return idx
        return None

    def first_style(text: str) -> str | None:
        for _, style_name, paragraph_text in paragraphs:
            if paragraph_text == text:
                return style_name
        return None

    abstract_idx = first_index("Abstract")
    toc_idx = first_index("<TAB><TAB>目  录")
    chapter1_idx = first_index("第一章 绪论")

    paragraph_texts = [paragraph_text for _, _, paragraph_text in paragraphs]
    normalized_paragraph_texts = [" ".join(paragraph_text.split()) for paragraph_text in paragraph_texts]

    def has_regex(pattern: str) -> bool:
        compiled = re.compile(pattern)
        return any(compiled.search(text) for text in normalized_paragraph_texts)

    cover_regex_expectations = {
        r"南 昌 工 程 学 院": "cover school line aligned with reference thesis",
        r"\d{4}\s*级毕业（设计）论文": "cover grade line aligned with reference thesis",
        r"题\s*目[:：]\s*多模态技术赋能的河湖“四乱”遥感监测与智能报告生成系统": "cover topic label line aligned with reference thesis",
        r"学\s*生\s*姓\s*名[:：]\s*张燕海": "cover student line aligned with reference thesis",
        r"班\s*级[:：]\s*22数据科学与大数据技术01班": "cover class line aligned with reference thesis",
        r"学\s*号[:：]\s*2022102191": "cover student id line aligned with reference thesis",
        r"指\s*导\s*教\s*师[:：]\s*王文丰": "cover advisor line aligned with reference thesis",
        r"南 昌 工 程 学 院 教 务 处 订 制": "cover office line aligned with reference thesis",
    }
    for pattern, label in cover_regex_expectations.items():
        if not has_regex(pattern):
            failures.append(f"missing expected {label}: /{pattern}/")

    second_page_regex_expectations = {
        r"多模态技术赋能的河湖“四乱”遥感监测与智能报告生成系统": "second title page Chinese thesis title",
        r"Multimodal Technology-Enabled Remote Sensing Monitoring and Intelligent": "second title page English title line 1",
        r"Report Generation System for River and Lake [“\"]Four Disorders[”\"]": "second title page English title line 2",
        r"总计\s*毕业设计（论文）\s*72\s*页": "second title page total pages line",
        r"表\s*格\s*10\s*个": "second title page table count line",
        r"插\s*图\s*21\s*幅": "second title page figure count line",
    }
    for pattern, label in second_page_regex_expectations.items():
        if not has_regex(pattern):
            failures.append(f"missing expected {label}: /{pattern}/")

    if abstract_idx is None:
        failures.append("missing 'Abstract' paragraph")
    if toc_idx is None:
        failures.append("missing TOC title paragraph '<TAB><TAB>目  录'")
    if chapter1_idx is None:
        failures.append("missing '第一章 绪论' paragraph")

    abstract_style = first_style("Abstract")
    if abstract_style != "Heading 1":
        failures.append(f"'Abstract' style mismatch: {abstract_style!r}")

    chapter1_style = first_style("第一章 绪论")
    if chapter1_style != "Heading 1":
        failures.append(f"'第一章 绪论' style mismatch: {chapter1_style!r}")

    zh_abstract_idx = first_index("摘 要")
    if zh_abstract_idx is not None and zh_abstract_idx < 45:
        failures.append("Chinese abstract starts too early; cover does not match the two-page reference structure")

    if abstract_idx is not None and toc_idx is not None and toc_idx <= abstract_idx:
        failures.append("TOC title is not placed after Abstract")
    if toc_idx is not None and chapter1_idx is not None and toc_idx >= chapter1_idx:
        failures.append("TOC title is not placed before Chapter 1")

    if failures:
        print("Layout regression check failed:")
        for item in failures:
            print(f"- {item}")
        return 1

    print("Layout regression check passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
