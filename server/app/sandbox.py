import asyncio
import json
import os
import shlex
import subprocess
from asyncio.subprocess import PIPE
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import markdown

from .config import get_settings
from .pdf_utils import export_pdf_reportlab


class SandboxPathError(ValueError):
    pass


@dataclass(frozen=True)
class SandboxPaths:
    root: Path
    src: Path
    build: Path


def sandbox_paths(storage_root: Path, task_id: int) -> SandboxPaths:
    root = storage_root / "sandboxes" / f"task_{task_id}"
    return SandboxPaths(root=root, src=root / "src", build=root / "build")


def ensure_sandbox(storage_root: Path, task_id: int) -> SandboxPaths:
    paths = sandbox_paths(storage_root, task_id)
    paths.src.mkdir(parents=True, exist_ok=True)
    paths.build.mkdir(parents=True, exist_ok=True)

    default_report = paths.src / "report.md"
    if not default_report.exists():
        default_report.write_text("# 巡检报告\n\n", encoding="utf-8")

    return paths


def _safe_rel_path(rel: str) -> str:
    rel = (rel or "").replace("\\", "/").lstrip("/")
    if not rel:
        raise SandboxPathError("Empty path")
    if ".." in rel.split("/"):
        raise SandboxPathError("Path traversal is not allowed")
    if ":" in rel:
        raise SandboxPathError("Invalid path")
    return rel


def resolve_in(base: Path, rel: str) -> Path:
    rel = _safe_rel_path(rel)
    p = (base / rel).resolve()
    base_resolved = base.resolve()
    if base_resolved not in p.parents and p != base_resolved:
        raise SandboxPathError("Path escapes sandbox")
    return p


def list_files(root: Path) -> list[str]:
    if not root.exists():
        return []
    out: list[str] = []
    for p in root.rglob("*"):
        if p.is_file():
            out.append(p.relative_to(root).as_posix())
    out.sort()
    return out


def read_text_file(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write_text_file(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def render_markdown_to_html(*, md_text: str, base_href: str) -> str:
    body = markdown.markdown(md_text, extensions=["tables", "fenced_code"])

    css = """
:root{color-scheme:light dark}
body{font-family:system-ui,-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;line-height:1.6;margin:0;background:transparent}
.container{max-width:900px;margin:0 auto;padding:24px}
h1,h2,h3{margin-top:1.2em}
pre{overflow:auto;padding:12px;border-radius:10px;background:rgba(0,0,0,.06)}
code{font-family:ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace}
table{border-collapse:collapse;width:100%}
th,td{border:1px solid rgba(0,0,0,.15);padding:8px}
blockquote{margin:0;padding-left:12px;border-left:4px solid rgba(0,0,0,.2);opacity:.9}
"""

    return f"""<!doctype html>
<html lang=\"zh-CN\">
<head>
<meta charset=\"utf-8\"/>
<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"/>
<base href=\"{base_href}\"/>
<style>{css}</style>
</head>
<body>
<div class=\"container\">{body}</div>
</body>
</html>"""


def default_entry() -> str:
    return "src/report.md"


def build_output_for_entry(entry: str) -> str:
    entry = _safe_rel_path(entry)
    if not entry.startswith("src/") or not entry.endswith(".md"):
        raise SandboxPathError("Entry must be under src/ and end with .md")
    name = entry[len("src/") : -len(".md")]
    return f"build/{name}.html"


def render(
    *,
    storage_root: Path,
    task_id: int,
    entry: str,
) -> dict[str, Any]:
    paths = ensure_sandbox(storage_root, task_id)

    entry = _safe_rel_path(entry)
    src_path = resolve_in(paths.root, entry)
    if not src_path.exists() or not src_path.is_file():
        raise SandboxPathError("Entry not found")

    md_text = read_text_file(src_path)

    base_href = f"/static/sandboxes/task_{task_id}/src/"
    html = render_markdown_to_html(md_text=md_text, base_href=base_href)

    out_rel = build_output_for_entry(entry)
    out_path = resolve_in(paths.root, out_rel)
    write_text_file(out_path, html)

    return {
        "entry": entry,
        "output": out_rel,
        "output_url": f"/static/sandboxes/task_{task_id}/{out_rel}",
        "meta": json.dumps({"task_id": task_id, "entry": entry, "output": out_rel}, ensure_ascii=False),
    }


def build_pdf_output_for_entry(entry: str) -> str:
    entry = _safe_rel_path(entry)
    if not entry.startswith("src/") or not entry.endswith(".md"):
        raise SandboxPathError("Entry must be under src/ and end with .md")
    name = entry[len("src/") : -len(".md")]
    return f"build/{name}.pdf"


def _pandoc_bin() -> str:
    s = get_settings()
    return s.pandoc_bin or "pandoc"


def _pandoc_args_for_md_to_pdf(*, src_path: Path, out_path: Path, resource_root: Path) -> list[str]:
    s = get_settings()
    args: list[str] = [
        _pandoc_bin(),
        str(src_path),
        "-o",
        str(out_path),
        "--from=markdown",
        f"--resource-path={str(resource_root)}{os.pathsep}{str(resource_root / 'src')}",
    ]
    if s.pandoc_pdf_engine:
        args.append(f"--pdf-engine={s.pandoc_pdf_engine}")

    if s.pandoc_extra_args:
        args.extend(shlex.split(s.pandoc_extra_args))

    return args


def _pdf_backend() -> str:
    s = get_settings()
    return (s.pdf_backend or "reportlab").lower()


async def _export_pdf_with_pandoc(*, src_path: Path, pdf_path: Path, workdir: Path) -> None:
    args = _pandoc_args_for_md_to_pdf(src_path=src_path, out_path=pdf_path, resource_root=workdir)
    try:
        proc = await asyncio.create_subprocess_exec(
            *args,
            cwd=str(workdir),
            stdout=PIPE,
            stderr=PIPE,
        )
    except FileNotFoundError as e:
        raise SandboxPathError(f"Pandoc not found: {e}")
    except NotImplementedError:
        result = await asyncio.to_thread(
            subprocess.run,
            args,
            cwd=str(workdir),
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            msg = (result.stderr or result.stdout or "").strip() or "pandoc failed"
            raise SandboxPathError(f"Pandoc export failed: {msg}")
        return

    stdout_b, stderr_b = await proc.communicate()
    if proc.returncode != 0:
        stdout = (stdout_b or b"").decode("utf-8", errors="ignore")
        stderr = (stderr_b or b"").decode("utf-8", errors="ignore")
        msg = (stderr or stdout).strip() or "pandoc failed"
        raise SandboxPathError(f"Pandoc export failed: {msg}")


async def _export_pdf_reportlab(*, md_text: str, pdf_path: Path, title: str | None = None) -> None:
    try:
        await asyncio.to_thread(export_pdf_reportlab, md_text=md_text, pdf_path=pdf_path, title=title)
    except RuntimeError as e:
        raise SandboxPathError(str(e))


async def _export_pdf(*, md_text: str, pdf_path: Path, src_path: Path, workdir: Path, title: str | None = None) -> None:
    backend = _pdf_backend()
    if backend == "pandoc":
        await _export_pdf_with_pandoc(src_path=src_path, pdf_path=pdf_path, workdir=workdir)
        return
    await _export_pdf_reportlab(md_text=md_text, pdf_path=pdf_path, title=title)


async def export_pdf(
    *,
    storage_root: Path,
    task_id: int,
    entry: str,
    base_url: str,
) -> dict[str, Any]:
    rendered = render(storage_root=storage_root, task_id=task_id, entry=entry)

    pdf_rel = build_pdf_output_for_entry(entry)
    paths = ensure_sandbox(storage_root, task_id)
    pdf_path = resolve_in(paths.root, pdf_rel)
    pdf_path.parent.mkdir(parents=True, exist_ok=True)

    entry = _safe_rel_path(entry)
    src_path = resolve_in(paths.root, entry)
    if not src_path.exists() or not src_path.is_file():
        raise SandboxPathError("Entry not found")

    md_text = read_text_file(src_path)
    await _export_pdf(
        md_text=md_text,
        pdf_path=pdf_path,
        src_path=src_path,
        workdir=paths.root,
        title="巡检报告",
    )

    return {
        "entry": entry,
        "html_output": rendered["output"],
        "pdf_output": pdf_rel,
        "pdf_url": f"/static/sandboxes/task_{task_id}/{pdf_rel}",
    }
