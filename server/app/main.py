import asyncio
from asyncio.subprocess import PIPE
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
import hashlib
import json
import logging
import os
from pathlib import Path
import random
import re
import shlex
import subprocess
from typing import Any, Sequence
from urllib.parse import urlencode

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import httpx
from sqlalchemy import and_, or_, select, text
from sqlalchemy.orm import aliased
from sqlalchemy.sql import func
from sqlalchemy.ext.asyncio import AsyncSession

from .db import AsyncSessionLocal, Base, engine, get_session
from .pdf_utils import export_pdf_reportlab
from .models import (
    AdministrativeDivision,
    AiChatMessage,
    AiChatSession,
    DetectionResult,
    Feedback,
    Item,
    Notification,
    RagChunk,
    RagDocument,
    Report,
    Task,
    TifAsset,
    User,
)
from .schemas import (
    AdminCreateChiefIn,
    AdminCreateChiefOut,
    AdminChiefAccountOut,
    AdminChiefsPageOut,
    AdminAssignChiefDivisionIn,
    AdminTaskAnalyticsOut,
    AdminTaskRemindIn,
    AdminTaskUpdateIn,
    AdminResetPasswordIn,
    AdministrativeDivisionOut,
    AgentReportIn,
    AgentReportOut,
    BootstrapAdminIn,
    ChiefTaskAcceptOut,
    ChiefTaskCompleteIn,
    ChiefPatrolStartIn,
    ChiefPatrolEndIn,
    ChiefDelegateTaskIn,
    DetectionBackendOut,
    DetectionModelInspectIn,
    DetectionModelInspectOut,
    DetectionCompareOut,
    DetectionCompareRequest,
    DetectRequest,
    DetectRunOut,
    DetectionOut,
    DetectionReviewIn,
    ItemCreate,
    ItemOut,
    LoginIn,
    NotificationOut,
    NotificationDetailOut,
    RegisterIn,
    MockDetectRequest,
    RagDocumentOut,
    RagDocumentsPageOut,
    RagSearchHitOut,
    RagSearchIn,
    RagStatsOut,
    SandboxFilesOut,
    SandboxInitOut,
    SandboxReadOut,
    SandboxExportPdfIn,
    SandboxExportPdfOut,
    SandboxRenderIn,
    SandboxRenderOut,
    SandboxWriteIn,
    SandboxWriteOut,
    SettingsOut,
    SettingsSaveOut,
    SettingsUpdate,
    TaskCreate,
    TaskOut,
    TifAssetOut,
    TokenOut,
    UnreadCountOut,
    UserOut,
    FeedbackOut,
    AdminFeedbackOut,
    AiChatMessageOut,
    AiChatSessionOut,
)
from .detection import (
    DetectionRequest as DetectionEngineRequest,
    DetectionRun,
    inspect_local_pt_checkpoint,
    run_detection,
    supported_detection_backends,
)
from .agent import Agent, Tool
from .auth import (
    create_access_token,
    decode_token,
    get_current_user,
    hash_password,
    require_admin,
    require_chief,
    verify_password,
)
from .config import clear_settings_cache, get_settings
from .mcp import McpManager
from .rag import (
    delete_document as delete_rag_document,
    ensure_rag_schema,
    hybrid_search,
    ingest_uploaded_document,
    rag_stats,
    reset_embedder,
    reindex_document,
    render_hits_context,
)
from .sandbox import (
    SandboxPathError,
    default_entry,
    ensure_sandbox,
    export_pdf,
    list_files,
    read_text_file,
    render,
    resolve_in,
    write_text_file,
)

logger = logging.getLogger("uvicorn.error")


def _storage_root() -> Path:
    settings = get_settings()
    return settings.resolved_storage_root


def _extract_tif_bbox(source_path: str | None) -> tuple[float, float, float, float] | None:
    if not source_path:
        return None
    try:
        import rasterio  # type: ignore
        from rasterio.warp import transform_bounds  # type: ignore
    except Exception:
        rasterio = None  # type: ignore
        transform_bounds = None  # type: ignore

    if rasterio is None:
        return None

    try:
        path = Path(source_path)
        if not path.exists():
            return None
        with rasterio.open(path) as ds:  # type: ignore
            if ds.crs is None:
                return None
            bounds = ds.bounds
            if ds.crs.to_epsg() == 4326:
                return (float(bounds.left), float(bounds.bottom), float(bounds.right), float(bounds.top))
            if transform_bounds is not None:
                converted = transform_bounds(ds.crs, "EPSG:4326", *bounds, densify_pts=21)
                return tuple(float(x) for x in converted)
    except Exception:
        return None
    return None


def _safe_detection_ext(value: str | None) -> str:
    ext = Path(value or ".txt").suffix.lower()
    if ext not in {".txt", ".md", ".json", ".svg"}:
        return ".txt"
    return ext or ".txt"


def _default_detection_evidence_text(*, backend: str, model: str, category: str, lon: float, lat: float, confidence: float | None, meta: dict | None) -> str:
    payload = {
        "backend": backend,
        "model": model,
        "category": category,
        "lon": lon,
        "lat": lat,
        "confidence": confidence,
        "meta": meta or {},
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


async def _persist_detection_run(
    session: AsyncSession,
    *,
    task: Task,
    run: DetectionRun,
    auto_dispatch: bool,
) -> tuple[list[DetectionResult], int]:
    storage_root = _storage_root()
    task_dir = storage_root / "detections" / f"task_{task.id}"
    task_dir.mkdir(parents=True, exist_ok=True)

    created: list[DetectionResult] = []
    dispatched = 0

    for index, point in enumerate(run.detections):
        rel_path = None
        content = point.evidence_text or _default_detection_evidence_text(
            backend=run.backend,
            model=run.model,
            category=point.category,
            lon=point.lon,
            lat=point.lat,
            confidence=point.confidence,
            meta=point.meta,
        )
        ext = _safe_detection_ext(point.evidence_ext)
        rel_path = f"detections/task_{task.id}/det_{task.id}_{index}{ext}"
        abs_path = storage_root / rel_path
        abs_path.parent.mkdir(parents=True, exist_ok=True)
        abs_path.write_text(content, encoding="utf-8")

        det = DetectionResult(
            task_id=task.id,
            category=point.category,
            lon=float(point.lon),
            lat=float(point.lat),
            confidence=(float(point.confidence) if point.confidence is not None else None),
            detector_backend=run.backend,
            detector_model=run.model,
            detector_meta_json=json.dumps(point.meta or {}, ensure_ascii=False, default=str),
            image_path=rel_path,
        )
        session.add(det)
        created.append(det)

        if not auto_dispatch:
            continue

        div = await _resolve_division_by_lonlat(session=session, lon=float(point.lon), lat=float(point.lat))
        chief = None
        if div is not None:
            chief = await _pick_chief_by_division(session, div.code)
        if chief is None:
            continue

        patrol_task = Task(
            kind="patrol",
            status="pending",
            title=f"疑似{point.category}，请现场核查",
            category=point.category,
            division_code=(div.code if div is not None else None),
            lon=float(point.lon),
            lat=float(point.lat),
            assigned_to=chief.id,
        )
        session.add(patrol_task)
        await session.flush()

        session.add(
            Notification(
                user_id=chief.id,
                type="task",
                title="新巡河任务",
                content=f"系统通过 {run.backend}/{run.model} 检测到疑似{point.category}，已生成巡河任务，请尽快核实并处理。",
                images_json=json.dumps([rel_path], ensure_ascii=False),
                task_id=patrol_task.id,
            )
        )
        dispatched += 1

    return created, dispatched


async def _latest_tif_source_for_task(session: AsyncSession, task_id: int) -> str | None:
    asset = (
        (await session.execute(
            select(TifAsset)
            .where(TifAsset.task_id == task_id)
            .order_by(TifAsset.id.desc())
            .limit(1)
        )).scalars().first()
    )
    if asset is None:
        return None
    return (asset.source or "").strip() or str(_storage_root() / asset.local_path)


async def _resolve_detection_bbox(
    session: AsyncSession,
    *,
    task: Task,
    min_lon: float | None,
    min_lat: float | None,
    max_lon: float | None,
    max_lat: float | None,
) -> tuple[float, float, float, float]:
    if None not in {min_lon, min_lat, max_lon, max_lat}:
        lo1, la1 = _normalize_lonlat(float(min_lon), float(min_lat))
        lo2, la2 = _normalize_lonlat(float(max_lon), float(max_lat))
        return min(lo1, lo2), min(la1, la2), max(lo1, lo2), max(la1, la2)

    source_path = await _latest_tif_source_for_task(session, task.id)
    tif_bbox = _extract_tif_bbox(source_path)
    if tif_bbox is not None:
        return tif_bbox

    if task.lon is not None and task.lat is not None:
        center_lon, center_lat = _normalize_lonlat(float(task.lon), float(task.lat))
        delta = 0.02
        return center_lon - delta, center_lat - delta, center_lon + delta, center_lat + delta

    return 110.0, 20.0, 120.0, 30.0


def _serialize_detection_result(det: DetectionResult) -> dict[str, Any]:
    return {
        "id": det.id,
        "task_id": det.task_id,
        "category": det.category,
        "lon": det.lon,
        "lat": det.lat,
        "confidence": det.confidence,
        "detector_backend": det.detector_backend,
        "detector_model": det.detector_model,
        "detector_meta": det.detector_meta,
        "review_status": det.review_status or "pending",
        "review_comment": det.review_comment,
        "reviewed_by": det.reviewed_by,
        "reviewed_at": det.reviewed_at,
        "reviewed_category": det.reviewed_category,
        "reviewed_lon": det.reviewed_lon,
        "reviewed_lat": det.reviewed_lat,
        "effective_category": det.effective_category,
        "effective_lon": det.effective_lon,
        "effective_lat": det.effective_lat,
        "image_path": det.image_path,
    }


def _serialize_detection_preview(*, category: str, lon: float, lat: float, confidence: float | None, backend: str | None, model: str | None) -> dict[str, Any]:
    return {
        "category": category,
        "lon": float(lon),
        "lat": float(lat),
        "confidence": (float(confidence) if confidence is not None else None),
        "detector_backend": backend,
        "detector_model": model,
    }


def _build_evidence_refs(*, detections: Sequence[DetectionResult], rag_hits: Sequence[Any]) -> list[dict[str, Any]]:
    refs: list[dict[str, Any]] = []
    for det in detections:
        if (det.review_status or "pending") == "rejected":
            continue
        refs.append(
            {
                "ref_id": f"det-{det.id}",
                "kind": "detection",
                "title": f"疑似点位 #{det.id} · {det.effective_category}",
                "summary": (
                    f"坐标=({det.effective_lon:.6f}, {det.effective_lat:.6f})，"
                    f"置信度={'' if det.confidence is None else round(float(det.confidence), 4)}，"
                    f"复核状态={det.review_status or 'pending'}"
                ),
                "source": f"{det.detector_backend or 'unknown'}/{det.detector_model or 'default'}",
                "url": (f"/static/{det.image_path.lstrip('/')}" if det.image_path else None),
                "score": float(det.confidence or 0.0),
            }
        )
        if len([item for item in refs if item.get("kind") == "detection"]) >= 6:
            break

    for hit in list(rag_hits)[:6]:
        refs.append(
            {
                "ref_id": f"rag-{getattr(hit, 'chunk_id', 'x')}",
                "kind": "knowledge",
                "title": getattr(hit, "title", "知识片段"),
                "summary": getattr(hit, "snippet", ""),
                "source": getattr(hit, "source_name", None) or getattr(hit, "heading", None) or getattr(hit, "category", None),
                "url": None,
                "score": float(getattr(hit, "score", 0.0) or 0.0),
                "tags": list(getattr(hit, "tags", []) or []),
            }
        )

    return refs


def _render_evidence_refs_markdown(refs: Sequence[dict[str, Any]]) -> str:
    if not refs:
        return ""
    lines = ["", "## 证据引用卡片", ""]
    for ref in refs:
        label = "检测证据" if ref.get("kind") == "detection" else "知识依据"
        source = f"；来源：{ref.get('source')}" if ref.get("source") else ""
        url = ref.get("url")
        link = f"；链接：{url}" if isinstance(url, str) and url else ""
        lines.append(f"- [{label}] {ref.get('title')}{source}{link}")
        summary = str(ref.get("summary") or "").strip()
        if summary:
            lines.append(f"  - 摘要：{summary}")
    return "\n".join(lines)


def _build_citation_badges(refs: Sequence[dict[str, Any]], *, kind: str, limit: int = 2) -> str:
    badges: list[str] = []
    for ref in refs:
        if ref.get("kind") != kind:
            continue
        ref_id = str(ref.get("ref_id") or "").strip()
        if not ref_id:
            continue
        badges.append(f"[引{ref_id}]")
        if len(badges) >= limit:
            break
    return " ".join(badges)


def _apply_report_template(*, task: Task, detections: Sequence[DetectionResult], content: str, template_name: str) -> str:
    template = (template_name or "standard").strip().lower()
    body = (content or "").strip()
    title = task.title or f"巡检任务 #{task.id}"
    active_detections = [det for det in detections if (det.review_status or "pending") != "rejected"]
    category_stats: dict[str, int] = {}
    for det in active_detections:
        key = det.effective_category or det.category
        category_stats[key] = category_stats.get(key, 0) + 1
    stats_text = "、".join([f"{k}{v}处" for k, v in category_stats.items()]) or "暂无有效疑似点位"
    base_meta = [
        f"- 任务编号：{task.id}",
        f"- 任务类型：{task.kind}",
        f"- 当前状态：{task.status}",
        f"- 行政区划：{task.division_code or '未绑定'}",
        f"- 截止时间：{task.deadline_at.isoformat(sep=' ', timespec='minutes') if task.deadline_at else '未设置'}",
        f"- 有效点位：{len(active_detections)}",
        f"- 分类统计：{stats_text}",
    ]
    if template == "brief":
        return "\n".join(
            [
                f"# 简版巡检纪要：{title}",
                "",
                "## 任务概况",
                *base_meta,
                "",
                "## 核心结论",
                body,
                "",
                "## 后续动作",
                "- 请结合重点点位优先整改并反馈闭环情况。",
                "- 如需正式汇报材料，可切换为正式模板补全文号式表述。",
            ]
        )
    if template == "compliance":
        return "\n".join(
            [
                f"# 合规模板报告：{title}",
                "",
                "## 一、任务概况",
                *base_meta,
                "",
                "## 二、问题研判",
                body,
                "",
                "## 三、责任落实",
                "- 建议明确责任区划、责任单位及整改时限。",
                "- 对人工复核后仍存疑的点位安排现场复查。",
                "",
                "## 四、整改建议",
                "- 对高风险点位建立台账并跟踪销号。",
                "- 对照知识库法规条款补齐处置依据。",
                "",
                "## 五、参考依据",
                "- 以下证据卡片和审校结果已附后。",
            ]
        )
    return "\n".join(
        [
            f"# 标准巡检报告：{title}",
            "",
            "## 任务概览",
            *base_meta,
            "",
            body,
        ]
    )


def _highlight_report_citations(content: str, refs: Sequence[dict[str, Any]]) -> str:
    body = (content or "").strip()
    if not body:
        return body
    knowledge_badges = _build_citation_badges(refs, kind="knowledge")
    detection_badges = _build_citation_badges(refs, kind="detection")
    replaced = body
    replacements = {
        "巡检摘要": f"巡检摘要 {detection_badges}".strip(),
        "重点点位": f"重点点位 {detection_badges}".strip(),
        "整改建议": f"整改建议 {knowledge_badges}".strip(),
        "参考依据": f"参考依据 {knowledge_badges}".strip(),
    }
    for key, value in replacements.items():
        if key in replaced:
            replaced = replaced.replace(key, value, 1)
    highlight_lines = ["", "## 引用高亮索引", ""]
    for ref in refs:
        ref_id = str(ref.get("ref_id") or "").strip()
        if not ref_id:
            continue
        highlight_lines.append(
            f"- [{ref_id}] {ref.get('title')}：{str(ref.get('summary') or '').strip() or '无摘要'}"
        )
    return replaced.rstrip() + "\n" + "\n".join(highlight_lines)


def _task_overdue_state(task: Task, *, now: datetime | None = None) -> str:
    current = now or datetime.utcnow()
    if task.status in {"done", "succeeded"}:
        return "completed"
    if task.deadline_at is None:
        return "unset"
    if task.deadline_at < current:
        return "overdue"
    if task.deadline_at <= current + timedelta(hours=24):
        return "due_soon"
    return "normal"


def _run_report_audit(
    *,
    task: Task,
    detections: Sequence[DetectionResult],
    content: str,
    evidence_refs: Sequence[dict[str, Any]],
) -> tuple[str, int, list[dict[str, Any]]]:
    findings: list[dict[str, Any]] = []
    score = 100

    def add_finding(code: str, level: str, message: str, suggestion: str) -> None:
        nonlocal score
        findings.append({"code": code, "level": level, "message": message, "suggestion": suggestion})
        if level == "warn":
            score -= 8
        elif level == "fail":
            score -= 18

    body = (content or "").strip()
    if len(body) >= 600:
        add_finding("length", "pass", "报告正文长度达到基本要求。", "保持摘要、建议与依据的结构化输出。")
    elif len(body) >= 260:
        add_finding("length", "warn", "报告正文偏短，信息密度一般。", "建议补充现场核验描述、责任主体和整改路径。")
    else:
        add_finding("length", "fail", "报告正文过短，难以支撑正式材料输出。", "建议补充巡检摘要、点位说明、依据和整改建议。")

    required_sections = ["巡检摘要", "整改建议", "参考依据"]
    missing = [section for section in required_sections if section not in body]
    if missing:
        add_finding("sections", "warn", f"缺少关键章节：{'、'.join(missing)}。", "建议补齐固定章节模板，提升报告规范性。")
    else:
        add_finding("sections", "pass", "关键章节完整。", "保持模板稳定，便于后续公文化输出。")

    active_detections = [det for det in detections if (det.review_status or "pending") != "rejected"]
    if active_detections:
        categories = {det.effective_category for det in active_detections}
        if str(len(active_detections)) in body or any(category in body for category in categories):
            add_finding("facts", "pass", "报告已体现点位数量或问题类别等事实。", "继续保持基于检测事实生成。")
        else:
            add_finding("facts", "warn", "报告对检测事实的显式引用较弱。", "建议增加点位数量、类别统计或重点点位清单。")

    knowledge_refs = [ref for ref in evidence_refs if ref.get("kind") == "knowledge"]
    detection_refs = [ref for ref in evidence_refs if ref.get("kind") == "detection"]
    if knowledge_refs:
        if "参考依据" in body or "法规" in body or "制度" in body:
            add_finding("knowledge", "pass", "报告已纳入知识依据。", "可继续细化到条款级引用。")
        else:
            add_finding("knowledge", "warn", "存在知识召回结果，但正文中的依据表述偏弱。", "建议显式列出法规或制度依据。")
    if not detection_refs:
        add_finding("evidence", "warn", "报告未关联到有效检测证据卡片。", "建议补充点位证据链接或截图编号。")
    else:
        add_finding("evidence", "pass", "检测证据卡片已建立。", "后续可叠加现场照片与整改前后对比图。")

    if task.assigned_to or task.division_code:
        if "责任" in body or "责任人" in body or "责任单位" in body:
            add_finding("responsibility", "pass", "报告体现了责任落实信息。", "建议继续绑定具体区划与人员。")
        else:
            add_finding("responsibility", "warn", "报告对责任主体的表述不充分。", "建议补充责任区划、责任人或责任单位说明。")

    score = max(0, min(100, score))
    if score >= 85:
        status = "pass"
    elif score >= 65:
        status = "warn"
    else:
        status = "fail"
    return status, score, findings


def _render_report_audit_markdown(status: str, score: int, findings: Sequence[dict[str, Any]]) -> str:
    lines = ["", "## 规则审校结果", "", f"- 审校状态：{status}", f"- 审校得分：{score}", ""]
    for item in findings:
        lines.append(f"- [{item.get('level')}] {item.get('message')}")
        suggestion = str(item.get("suggestion") or "").strip()
        if suggestion:
            lines.append(f"  - 建议：{suggestion}")
    return "\n".join(lines)


def _summarize_detection_run(run: DetectionRun) -> dict[str, Any]:
    confidences = [float(point.confidence) for point in run.detections if point.confidence is not None]
    counts: dict[str, int] = {}
    for point in run.detections:
        counts[point.category] = counts.get(point.category, 0) + 1
    return {
        "backend": run.backend,
        "model": run.model,
        "detection_count": len(run.detections),
        "avg_confidence": (round(sum(confidences) / len(confidences), 4) if confidences else None),
        "category_counts": counts,
        "sample_detections": [
            _serialize_detection_preview(
                category=point.category,
                lon=point.lon,
                lat=point.lat,
                confidence=point.confidence,
                backend=run.backend,
                model=run.model,
            )
            for point in run.detections[:6]
        ],
    }


def _compute_detection_overlap(*, baseline: DetectionRun, candidate: DetectionRun, match_radius_m: float) -> tuple[int, float, float]:
    radius = max(10.0, float(match_radius_m))
    used_candidate: set[int] = set()
    matches = 0

    for base_point in baseline.detections:
        best_index: int | None = None
        best_distance: float | None = None
        for index, cand_point in enumerate(candidate.detections):
            if index in used_candidate:
                continue
            if cand_point.category != base_point.category:
                continue
            distance = _haversine_m(
                lon1=float(base_point.lon),
                lat1=float(base_point.lat),
                lon2=float(cand_point.lon),
                lat2=float(cand_point.lat),
            )
            if distance > radius:
                continue
            if best_distance is None or distance < best_distance:
                best_distance = distance
                best_index = index
        if best_index is not None:
            used_candidate.add(best_index)
            matches += 1

    base_ratio = round(matches / len(baseline.detections), 4) if baseline.detections else 1.0
    candidate_ratio = round(matches / len(candidate.detections), 4) if candidate.detections else 1.0
    return matches, base_ratio, candidate_ratio


async def _pick_chief_by_division(session: AsyncSession, code: str) -> User | None:
    if not code:
        return None

    chief = (
        (await session.execute(
            select(User)
            .where(User.role == "chief", User.division_code == code)
            .order_by(User.id.asc())
            .limit(1)
        )).scalars().first()
    )
    if chief is not None:
        return chief

    cur = (
        (await session.execute(
            select(AdministrativeDivision).where(AdministrativeDivision.code == code)
        )).scalar_one_or_none()
    )
    while cur is not None and cur.parent_code:
        parent_code = cur.parent_code
        chief = (
            (await session.execute(
                select(User)
                .where(User.role == "chief", User.division_code == parent_code)
                .order_by(User.id.asc())
                .limit(1)
            )).scalars().first()
        )
        if chief is not None:
            return chief
        cur = (
            (await session.execute(
                select(AdministrativeDivision).where(AdministrativeDivision.code == parent_code)
            )).scalar_one_or_none()
        )
    return None


async def _resolve_division_by_lonlat(
    *,
    session: AsyncSession,
    lon: float,
    lat: float,
) -> AdministrativeDivision | None:
    settings = get_settings()
    if not settings.amap_key:
        logger.warning("amap_key not set; reverse geocode skipped")
        return None

    location = f"{round(float(lon), 6)},{round(float(lat), 6)}"
    params = {
        "key": settings.amap_key,
        "location": location,
        "radius": "200",
        "extensions": "all",
        "output": "JSON",
    }
    url = "https://restapi.amap.com/v3/geocode/regeo?" + urlencode(params)

    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=5.0)) as client:
            r = await client.get(url)
            r.raise_for_status()
            data = r.json()
    except Exception:
        logger.exception("amap reverse geocode request failed location=%s", location)
        return None

    if not isinstance(data, dict) or str(data.get("status")) != "1":
        logger.warning("amap reverse geocode status!=1 location=%s resp=%s", location, str(data)[:500])
        return None
    regeocode = data.get("regeocode")
    if not isinstance(regeocode, dict):
        return None
    ac = regeocode.get("addressComponent")
    if not isinstance(ac, dict):
        return None

    towncode = ac.get("towncode")
    adcode = ac.get("adcode")

    def _norm_name(s: str) -> str:
        s = (s or "").strip()
        if not s:
            return ""
        s = re.sub(r"[\s\-_/()（）【】\[\]{}<>《》·•，,。.!！？?：:;；]", "", s)
        for suf in [
            "村民委员会",
            "居民委员会",
            "村委会",
            "居委会",
            "社区居委会",
            "社区",
            "村",
            "屯",
        ]:
            if s.endswith(suf) and len(s) > len(suf):
                s = s[: -len(suf)]
        return s

    def _extract_name_candidates() -> list[str]:
        out: list[str] = []
        nb = ac.get("neighborhood")
        if isinstance(nb, dict) and isinstance(nb.get("name"), str):
            out.append(nb["name"])
        bd = ac.get("building")
        if isinstance(bd, dict) and isinstance(bd.get("name"), str):
            out.append(bd["name"])

        if isinstance(regeocode.get("formatted_address"), str):
            out.append(regeocode["formatted_address"])

        pois = regeocode.get("pois")
        if isinstance(pois, list):
            for p in pois[:20]:
                if isinstance(p, dict) and isinstance(p.get("name"), str):
                    out.append(p["name"])

        cleaned: list[str] = []
        seen: set[str] = set()
        for s in out:
            s = (s or "").strip()
            if not s:
                continue
            n = _norm_name(s)
            if n and n not in seen:
                seen.add(n)
                cleaned.append(n)
        return cleaned

    town_candidates: list[str] = []
    town9: str | None = None
    if isinstance(towncode, str) and towncode.strip():
        tc = towncode.strip()
        town_candidates.append(tc)
        if tc.isdigit() and len(tc) == 12 and tc.endswith("000"):
            town_candidates.append(tc[:-3])
            town9 = tc[:-3]
        elif tc.isdigit() and len(tc) == 9:
            town9 = tc

    town_div: AdministrativeDivision | None = None
    for c in town_candidates:
        town_div = (
            (await session.execute(
                select(AdministrativeDivision).where(AdministrativeDivision.code == c)
            )).scalar_one_or_none()
        )
        if town_div is not None:
            break

    if town9 is not None:
        names = _extract_name_candidates()
        for n in names:
            if not n:
                continue
            q = (
                (await session.execute(
                    select(AdministrativeDivision)
                    .where(
                        AdministrativeDivision.parent_code == town9,
                        AdministrativeDivision.level == 5,
                        AdministrativeDivision.name.like(f"%{n}%"),
                    )
                    .order_by(func.length(AdministrativeDivision.name).asc())
                    .limit(5)
                )).scalars().all()
            )
            if q:
                n0 = _norm_name(q[0].name)
                if n0 and (n0 == n or n in n0 or n0 in n):
                    return q[0]

    if town_div is not None:
        return town_div

    candidates: list[str] = []
    if isinstance(adcode, str) and adcode.strip():
        candidates.append(adcode.strip())

    for c in candidates:
        div = (
            (await session.execute(
                select(AdministrativeDivision).where(AdministrativeDivision.code == c)
            )).scalar_one_or_none()
        )
        if div is not None:
            return div

    logger.warning(
        "reverse geocode resolved code not found in DB location=%s towncode=%s adcode=%s",
        location,
        str(towncode),
        str(adcode),
    )
    return None


async def _mock_scan_job() -> None:
    async with AsyncSessionLocal() as session:
        settings = get_settings()
        if not settings.mock_tif_path:
            return

        scan_task = Task(
            kind="scan",
            status="running",
            detail=f"detection scan backend={settings.detection_backend} model={settings.detection_model} source={settings.mock_tif_path}",
        )
        session.add(scan_task)
        await session.flush()

        storage_root = _storage_root()
        tif_dir = storage_root / "tif_assets" / f"task_{scan_task.id}"
        tif_dir.mkdir(parents=True, exist_ok=True)

        placeholder = tif_dir / "source.txt"
        placeholder.write_text(
            f"mock_tif_path={settings.mock_tif_path}{os.linesep}",
            encoding="utf-8",
        )

        asset = TifAsset(
            task_id=scan_task.id,
            source=settings.mock_tif_path,
            local_path=f"tif_assets/task_{scan_task.id}/source.txt",
            md5=None,
        )
        session.add(asset)

        tif_bbox = _extract_tif_bbox(settings.mock_tif_path)
        if tif_bbox is not None:
            min_lon, min_lat, max_lon, max_lat = tif_bbox
        else:
            min_lon, min_lat, max_lon, max_lat = 110.0, 20.0, 120.0, 30.0

        try:
            run = await run_detection(
                DetectionEngineRequest(
                    task_id=scan_task.id,
                    source_path=settings.mock_tif_path,
                    min_lon=min_lon,
                    min_lat=min_lat,
                    max_lon=max_lon,
                    max_lat=max_lat,
                    count_min=int(settings.mock_scan_detections_min),
                    count_max=int(settings.mock_scan_detections_max),
                    issue_probability=float(settings.mock_scan_issue_probability),
                    mode="scheduled_scan",
                )
            )
        except HTTPException as e:
            scan_task.status = "failed"
            scan_task.detail = f"detection scan failed: {e.detail}"
            await session.commit()
            return
        except Exception as e:
            scan_task.status = "failed"
            scan_task.detail = f"detection scan failed: {e}"
            await session.commit()
            return

        if not run.detections:
            scan_task.status = "succeeded"
            scan_task.detail = f"detection scan backend={run.backend} model={run.model}: no issue"
            await session.commit()
            return

        created, dispatched = await _persist_detection_run(session, task=scan_task, run=run, auto_dispatch=True)
        scan_task.status = "succeeded"
        scan_task.detail = (
            f"detection scan backend={run.backend} model={run.model}: "
            f"bbox=({min_lon},{min_lat},{max_lon},{max_lat}), "
            f"created {len(created)} detections, dispatched {dispatched} patrol tasks"
        )
        await session.commit()


async def _pick_lowest_level_chief_in_scope(session: AsyncSession, scope_code: str) -> User | None:
    scope_code = (scope_code or "").strip()
    if not scope_code:
        return None

    chief = (
        (await session.execute(
            select(User)
            .where(
                User.role == "chief",
                User.division_code.is_not(None),
                User.division_code.like(f"{scope_code}%"),
            )
            .order_by(
                func.coalesce(User.chief_level, 0).desc(),
                func.length(User.division_code).desc(),
                User.id.asc(),
            )
            .limit(1)
        )).scalars().first()
    )
    return chief


async def _test_dispatch_job() -> None:
    settings = get_settings()
    if not settings.test_dispatch_enabled:
        return
    if settings.test_dispatch_lon is None or settings.test_dispatch_lat is None:
        raise RuntimeError("test dispatch enabled but lon/lat is not set")

    lon, lat = _normalize_lonlat(float(settings.test_dispatch_lon), float(settings.test_dispatch_lat))
    if abs(lon) > 180 or abs(lat) > 90:
        raise RuntimeError("test dispatch: invalid lon/lat")

    async with AsyncSessionLocal() as session:
        div = await _resolve_division_by_lonlat(session=session, lon=lon, lat=lat)
        if div is None:
            raise RuntimeError("test dispatch: division not found")

        chief = (
            (await session.execute(
                select(User)
                .where(User.role == "chief", User.division_code == div.code)
                .order_by(User.id.asc())
                .limit(1)
            )).scalars().first()
        )
        if chief is None:
            chief = await _pick_chief_by_division(session, div.code)
        if chief is None:
            raise RuntimeError("test dispatch: chief not found")

        task = Task(
            kind="patrol",
            status="pending",
            title=settings.test_dispatch_title,
            category=settings.test_dispatch_category,
            division_code=div.code,
            lon=lon,
            lat=lat,
            assigned_to=chief.id,
        )
        session.add(task)
        await session.flush()

        session.add(
            Notification(
                user_id=chief.id,
                type="task",
                title="新巡河任务",
                content=settings.test_dispatch_title or "系统生成了一个测试巡河任务，请尽快核实并处理。",
                task_id=task.id,
            )
        )

        await session.commit()
        logger.info(
            "test dispatch created task_id=%s assigned_to=%s division=%s lon=%s lat=%s",
            task.id,
            chief.username,
            div.code,
            lon,
            lat,
        )


def _normalize_lonlat(lon: float, lat: float) -> tuple[float, float]:
    lon = float(lon)
    lat = float(lat)
    if abs(lat) > 90 and abs(lon) <= 90:
        lon, lat = lat, lon
    return lon, lat


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await ensure_rag_schema(conn)  # type: ignore[arg-type]
        for stmt in [
            "ALTER TABLE tasks ADD COLUMN title VARCHAR(300)",
            "ALTER TABLE tasks ADD COLUMN category VARCHAR(50)",
            "ALTER TABLE tasks ADD COLUMN division_code VARCHAR(12)",
            "ALTER TABLE tasks ADD COLUMN lon FLOAT",
            "ALTER TABLE tasks ADD COLUMN lat FLOAT",
            "ALTER TABLE tasks ADD COLUMN feedback TEXT",
            "ALTER TABLE tasks ADD COLUMN completion_images_json TEXT",
            "ALTER TABLE tasks ADD COLUMN assigned_to INTEGER REFERENCES users(id)",
            "ALTER TABLE tasks ADD COLUMN deadline_at DATETIME",
            "ALTER TABLE tasks ADD COLUMN last_reminded_at DATETIME",
            "ALTER TABLE tasks ADD COLUMN remind_count INTEGER DEFAULT 0",
            "ALTER TABLE tasks ADD COLUMN patrol_started_at DATETIME",
            "ALTER TABLE tasks ADD COLUMN patrol_start_lon FLOAT",
            "ALTER TABLE tasks ADD COLUMN patrol_start_lat FLOAT",
            "ALTER TABLE tasks ADD COLUMN patrol_ended_at DATETIME",
            "ALTER TABLE tasks ADD COLUMN patrol_end_lon FLOAT",
            "ALTER TABLE tasks ADD COLUMN patrol_end_lat FLOAT",
            "ALTER TABLE tasks ADD COLUMN patrol_reached BOOLEAN",
            "ALTER TABLE tasks ADD COLUMN patrol_end_reason TEXT",
            "ALTER TABLE tasks ADD COLUMN patrol_end_distance_m FLOAT",
            "ALTER TABLE tasks ADD COLUMN patrol_track_json TEXT",
            "ALTER TABLE detection_results ADD COLUMN detector_backend VARCHAR(60)",
            "ALTER TABLE detection_results ADD COLUMN detector_model VARCHAR(200)",
            "ALTER TABLE detection_results ADD COLUMN detector_meta_json TEXT",
            "ALTER TABLE detection_results ADD COLUMN review_status VARCHAR(30)",
            "ALTER TABLE detection_results ADD COLUMN review_comment TEXT",
            "ALTER TABLE detection_results ADD COLUMN reviewed_by INTEGER REFERENCES users(id)",
            "ALTER TABLE detection_results ADD COLUMN reviewed_at DATETIME",
            "ALTER TABLE detection_results ADD COLUMN reviewed_category VARCHAR(50)",
            "ALTER TABLE detection_results ADD COLUMN reviewed_lon FLOAT",
            "ALTER TABLE detection_results ADD COLUMN reviewed_lat FLOAT",
            "ALTER TABLE reports ADD COLUMN audit_status VARCHAR(30)",
            "ALTER TABLE reports ADD COLUMN audit_score INTEGER",
            "ALTER TABLE reports ADD COLUMN audit_findings_json TEXT",
            "ALTER TABLE reports ADD COLUMN evidence_refs_json TEXT",
            "ALTER TABLE reports ADD COLUMN template_name VARCHAR(40)",
            "ALTER TABLE reports ADD COLUMN highlighted_content_md TEXT",
            "ALTER TABLE notifications ADD COLUMN images_json TEXT",
            "ALTER TABLE users ADD COLUMN avatar_path TEXT",
            "ALTER TABLE users ADD COLUMN division_code VARCHAR(12)",
            "ALTER TABLE users ADD COLUMN chief_level INTEGER",
        ]:
            try:
                await conn.execute(text(stmt))
            except Exception:
                pass
        try:
            await conn.execute(text("UPDATE detection_results SET review_status = 'pending' WHERE review_status IS NULL OR review_status = ''"))
        except Exception:
            pass
        try:
            await conn.execute(text("UPDATE tasks SET remind_count = 0 WHERE remind_count IS NULL"))
        except Exception:
            pass

    _storage_root().mkdir(parents=True, exist_ok=True)

    settings = get_settings()
    mcp_manager: McpManager | None = None
    app.state.mcp_lock = asyncio.Lock()
    if settings.mcp_servers_json:
        specs = McpManager.parse_servers_json(settings.mcp_servers_json)
        if specs:
            mcp_manager = McpManager(specs)
            try:
                await mcp_manager.start()
                app.state.mcp_manager = mcp_manager
            except Exception:
                app.state.mcp_manager = None
                mcp_manager = None

    scheduler = AsyncIOScheduler()
    interval_seconds = max(10, int(get_settings().mock_scan_interval_seconds))
    scheduler.add_job(_mock_scan_job, "interval", seconds=interval_seconds)
    scheduler.start()
    app.state.scheduler = scheduler

    if get_settings().mock_scan_run_on_startup:
        await _mock_scan_job()

    if get_settings().test_dispatch_enabled:
        try:
            await _test_dispatch_job()
        except Exception:
            logger.exception("test dispatch failed")
    yield

    if mcp_manager is not None:
        await mcp_manager.close()

    scheduler.shutdown(wait=False)


app = FastAPI(title="tumugi", lifespan=lifespan)

_storage_root().mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(_storage_root())), name="static")

_settings = get_settings()
cors_origin_raw = _settings.cors_origin.strip()
allowed_origins: list[str] = []
allow_origin_regex: str | None = None
if cors_origin_raw == "*":
    allow_origin_regex = ".*"
else:
    allowed_origins = [origin.strip() for origin in cors_origin_raw.split(",") if origin.strip()]


def _env_path() -> Path:
    return get_settings().base_dir / ".env"


def _parse_env_lines(lines: list[str]) -> tuple[dict[str, str], list[str]]:
    mapping: dict[str, str] = {}
    keys_in_order: list[str] = []
    for line in lines:
        raw = line.rstrip("\n")
        stripped = raw.strip()
        if not stripped or stripped.startswith("#") or "=" not in raw:
            continue
        key, val = raw.split("=", 1)
        key = key.strip()
        if not key:
            continue
        mapping[key] = val
        keys_in_order.append(key)
    return mapping, keys_in_order


def _write_env(updated: dict[str, str]) -> None:
    path = _env_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    existing_lines: list[str] = []
    if path.exists():
        existing_lines = path.read_text(encoding="utf-8").splitlines(keepends=True)

    mapping, _ = _parse_env_lines(existing_lines)
    mapping.update(updated)

    keys_to_manage = [
        "TUMUGI_LLM_BASE_URL",
        "TUMUGI_LLM_MODEL",
        "TUMUGI_LLM_API_KEY",
        "TUMUGI_MCP_SERVERS_JSON",
        "TUMUGI_DETECTION_BACKEND",
        "TUMUGI_DETECTION_MODEL",
        "TUMUGI_DETECTION_PARAMS_JSON",
        "TUMUGI_RAG_EMBEDDING_MODEL",
        "TUMUGI_RAG_TOP_K",
    ]

    kept: list[str] = []
    seen: set[str] = set()
    for line in existing_lines:
        raw = line.rstrip("\n")
        stripped = raw.strip()
        if not stripped or stripped.startswith("#") or "=" not in raw:
            kept.append(line)
            continue
        key, _val = raw.split("=", 1)
        k = key.strip()
        if k in keys_to_manage:
            seen.add(k)
            kept.append(f"{k}={mapping.get(k, '')}\n")
        else:
            kept.append(line)

    if kept and not kept[-1].endswith("\n"):
        kept[-1] = kept[-1] + "\n"

    for k in keys_to_manage:
        if k in mapping and k not in seen:
            kept.append(f"{k}={mapping.get(k, '')}\n")

    path.write_text("".join(kept), encoding="utf-8")


def _settings_out() -> SettingsOut:
    s = get_settings()
    return SettingsOut(
        llm_base_url=s.llm_base_url,
        llm_model=s.llm_model,
        llm_api_key_set=bool(s.llm_api_key),
        mcp_servers_json=s.mcp_servers_json,
        detection_backend=s.detection_backend,
        detection_model=s.detection_model,
        detection_params_json=s.detection_params_json,
        rag_embedding_model=s.rag_embedding_model,
        rag_top_k=int(s.rag_top_k),
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_origin_regex=allow_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health() -> dict:
    return {"status": "ok"}


async def _get_user_by_username(session: AsyncSession, username: str) -> User | None:
    result = await session.execute(select(User).where(User.username == username))
    return result.scalar_one_or_none()


@app.post("/api/auth/login", response_model=TokenOut)
async def login(payload: LoginIn, session: AsyncSession = Depends(get_session)) -> TokenOut:
    user = await _get_user_by_username(session, payload.username)
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    token = create_access_token(subject=str(user.id), extra_claims={"role": user.role})
    return TokenOut(access_token=token)


@app.post("/api/auth/register", response_model=TokenOut)
async def register(payload: RegisterIn, session: AsyncSession = Depends(get_session)) -> TokenOut:
    username = payload.username.strip()
    if not username:
        raise HTTPException(status_code=400, detail="Invalid username")
    if len(payload.password) < 6:
        raise HTTPException(status_code=400, detail="Password too short")

    role = (payload.role or "chief").strip().lower()
    if role not in {"chief", "admin"}:
        raise HTTPException(status_code=400, detail="Invalid role")

    existing = await _get_user_by_username(session, username)
    if existing is not None:
        raise HTTPException(status_code=400, detail="Username already exists")

    if role == "admin":
        result = await session.execute(select(User).where(User.role == "admin"))
        if result.scalar_one_or_none() is not None:
            raise HTTPException(status_code=403, detail="Admin already exists")

    user = User(username=username, password_hash=hash_password(payload.password), role=role)
    session.add(user)
    await session.commit()
    await session.refresh(user)

    token = create_access_token(subject=str(user.id), extra_claims={"role": user.role})
    return TokenOut(access_token=token)


@app.post("/api/admin/auth/login", response_model=TokenOut)
async def admin_login(payload: LoginIn, session: AsyncSession = Depends(get_session)) -> TokenOut:
    user = await _get_user_by_username(session, payload.username)
    if user is None or user.role != "admin" or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    token = create_access_token(subject=str(user.id), extra_claims={"role": user.role})
    return TokenOut(access_token=token)


@app.get("/api/auth/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)) -> User:
    return user


@app.post("/api/chief/avatar", response_model=UserOut)
async def chief_upload_avatar(
    file: UploadFile = File(...),
    user: User = Depends(require_chief),
    session: AsyncSession = Depends(get_session),
) -> User:
    if not file:
        raise HTTPException(status_code=400, detail="Missing file")
    ct = (file.content_type or "").lower()
    if not ct.startswith("image/"):
        raise HTTPException(status_code=400, detail="Invalid file type")

    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty file")
    if len(data) > 2 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large")

    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
        suffix = ".jpg"

    storage_root = _storage_root()
    out_dir = storage_root / "avatars" / f"user_{user.id}"
    out_dir.mkdir(parents=True, exist_ok=True)
    key = hashlib.md5(f"avatar:{user.id}:{random.random()}".encode("utf-8")).hexdigest()[:12]
    name = f"avatar_{key}{suffix}"
    abs_path = out_dir / name
    abs_path.write_bytes(data)
    rel_path = f"avatars/user_{user.id}/{name}"

    db_user = (await session.execute(select(User).where(User.id == user.id))).scalar_one()
    db_user.avatar_path = rel_path
    session.add(db_user)
    await session.commit()
    await session.refresh(db_user)
    return db_user


@app.post("/api/admin/bootstrap", response_model=UserOut)
async def bootstrap_admin(payload: BootstrapAdminIn, session: AsyncSession = Depends(get_session)) -> User:
    result = await session.execute(select(User).where(User.role == "admin"))
    if result.scalar_one_or_none() is not None:
        raise HTTPException(status_code=403, detail="Admin already exists")

    existing_admin = await _get_user_by_username(session, payload.username)
    if existing_admin is not None:
        raise HTTPException(status_code=400, detail="Username already exists")
    user = User(username=payload.username, password_hash=hash_password(payload.password), role="admin")
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


@app.put("/api/admin/chiefs/{user_id}/assign-division", response_model=UserOut)
async def admin_assign_chief_division(
    user_id: int,
    payload: AdminAssignChiefDivisionIn,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
) -> User:
    user = (await session.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if user is None or user.role != "chief":
        raise HTTPException(status_code=404, detail="Chief not found")

    division = None
    if payload.division_code is not None:
        division = (
            (await session.execute(
                select(AdministrativeDivision).where(AdministrativeDivision.code == payload.division_code)
            )).scalar_one_or_none()
        )
        if division is None:
            raise HTTPException(status_code=404, detail="Division not found")

    user.division_code = payload.division_code
    if payload.chief_level is not None:
        user.chief_level = payload.chief_level
    elif division is not None:
        user.chief_level = int(division.level)
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


@app.get("/api/settings", response_model=SettingsOut)
async def get_settings_api(_admin: User = Depends(require_admin)) -> SettingsOut:
    return _settings_out()


@app.post("/api/settings", response_model=SettingsSaveOut)
async def update_settings_api(
    payload: SettingsUpdate,
    request: Request,
    _admin: User = Depends(require_admin),
) -> SettingsSaveOut:
    updates: dict[str, str] = {}
    if payload.llm_base_url is not None:
        if "\n" in payload.llm_base_url:
            raise HTTPException(status_code=400, detail="Invalid llm_base_url")
        updates["TUMUGI_LLM_BASE_URL"] = payload.llm_base_url
    if payload.llm_model is not None:
        if "\n" in payload.llm_model:
            raise HTTPException(status_code=400, detail="Invalid llm_model")
        updates["TUMUGI_LLM_MODEL"] = payload.llm_model
    if payload.llm_api_key is not None:
        if "\n" in payload.llm_api_key:
            raise HTTPException(status_code=400, detail="Invalid llm_api_key")
        updates["TUMUGI_LLM_API_KEY"] = payload.llm_api_key
    if payload.mcp_servers_json is not None:
        if "\n" in payload.mcp_servers_json:
            raise HTTPException(status_code=400, detail="Invalid mcp_servers_json")
        updates["TUMUGI_MCP_SERVERS_JSON"] = payload.mcp_servers_json
    if payload.detection_backend is not None:
        if "\n" in payload.detection_backend:
            raise HTTPException(status_code=400, detail="Invalid detection_backend")
        updates["TUMUGI_DETECTION_BACKEND"] = payload.detection_backend.strip()
    if payload.detection_model is not None:
        if "\n" in payload.detection_model:
            raise HTTPException(status_code=400, detail="Invalid detection_model")
        updates["TUMUGI_DETECTION_MODEL"] = payload.detection_model.strip()
    if payload.detection_params_json is not None:
        try:
            parsed = json.loads(payload.detection_params_json)
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Invalid detection_params_json: {e}") from e
        if not isinstance(parsed, dict):
            raise HTTPException(status_code=400, detail="detection_params_json must be a JSON object")
        updates["TUMUGI_DETECTION_PARAMS_JSON"] = json.dumps(parsed, ensure_ascii=False)
    if payload.rag_embedding_model is not None:
        if "\n" in payload.rag_embedding_model:
            raise HTTPException(status_code=400, detail="Invalid rag_embedding_model")
        updates["TUMUGI_RAG_EMBEDDING_MODEL"] = payload.rag_embedding_model.strip()
    if payload.rag_top_k is not None:
        top_k = int(payload.rag_top_k)
        if top_k < 1 or top_k > 12:
            raise HTTPException(status_code=400, detail="rag_top_k must be between 1 and 12")
        updates["TUMUGI_RAG_TOP_K"] = str(top_k)

    if updates:
        _write_env(updates)
        clear_settings_cache()
        if payload.rag_embedding_model is not None:
            reset_embedder()

    mcp_reloaded = False
    mcp_error: str | None = None
    if payload.mcp_servers_json is not None:
        lock: asyncio.Lock = getattr(request.app.state, "mcp_lock", asyncio.Lock())
        async with lock:
            old_mgr = getattr(request.app.state, "mcp_manager", None)
            if isinstance(old_mgr, McpManager):
                try:
                    await old_mgr.close()
                except Exception:
                    pass
                request.app.state.mcp_manager = None

            s = get_settings()
            specs = McpManager.parse_servers_json(s.mcp_servers_json)
            if specs:
                new_mgr = McpManager(specs)
                try:
                    await new_mgr.start()
                    request.app.state.mcp_manager = new_mgr
                    mcp_reloaded = True
                except Exception as e:
                    mcp_error = str(e)
                    request.app.state.mcp_manager = None
            else:
                mcp_reloaded = True

    return SettingsSaveOut(settings=_settings_out(), mcp_reloaded=mcp_reloaded, mcp_error=mcp_error)


@app.get("/api/admin/rag/stats", response_model=RagStatsOut)
async def admin_rag_stats(
    _admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> RagStatsOut:
    return RagStatsOut(**(await rag_stats(session)))


@app.get("/api/admin/rag/documents", response_model=RagDocumentsPageOut)
async def admin_list_rag_documents(
    page: int = 1,
    page_size: int = 20,
    q: str | None = None,
    category: str | None = None,
    _admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> RagDocumentsPageOut:
    page = max(1, int(page))
    page_size = max(1, min(int(page_size), 100))

    stmt = select(RagDocument)
    count_stmt = select(func.count(RagDocument.id))
    if q:
        like = f"%{q.strip()}%"
        cond = or_(RagDocument.title.like(like), RagDocument.source_name.like(like))
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)
    if category:
        stmt = stmt.where(RagDocument.category == category)
        count_stmt = count_stmt.where(RagDocument.category == category)

    total = int((await session.execute(count_stmt)).scalar() or 0)
    stmt = stmt.order_by(RagDocument.updated_at.desc(), RagDocument.id.desc()).offset((page - 1) * page_size).limit(page_size)
    items = list((await session.execute(stmt)).scalars().all())
    return RagDocumentsPageOut(items=items, total=total, page=page, page_size=page_size)


@app.post("/api/admin/rag/documents", response_model=RagDocumentOut)
async def admin_upload_rag_document(
    file: UploadFile = File(...),
    title: str | None = Form(None),
    category: str | None = Form(None),
    tags: str | None = Form(None),
    _admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> RagDocument:
    return await ingest_uploaded_document(session, file=file, title=title, category=category, tags_raw=tags)


@app.post("/api/admin/rag/documents/{doc_id}/reindex", response_model=RagDocumentOut)
async def admin_reindex_rag_document(
    doc_id: int,
    _admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> RagDocument:
    document = (await session.execute(select(RagDocument).where(RagDocument.id == doc_id))).scalar_one_or_none()
    if document is None:
        raise HTTPException(status_code=404, detail="RAG document not found")
    return await reindex_document(session, document)


@app.delete("/api/admin/rag/documents/{doc_id}")
async def admin_delete_rag_document(
    doc_id: int,
    _admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> dict:
    document = (await session.execute(select(RagDocument).where(RagDocument.id == doc_id))).scalar_one_or_none()
    if document is None:
        raise HTTPException(status_code=404, detail="RAG document not found")
    await delete_rag_document(session, document)
    return {"ok": True}


@app.post("/api/admin/rag/search", response_model=list[RagSearchHitOut])
async def admin_rag_search(
    payload: RagSearchIn,
    _admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> list[RagSearchHitOut]:
    hits = await hybrid_search(session, query=payload.query, top_k=payload.top_k, category=payload.category)
    return [RagSearchHitOut(**hit.__dict__) for hit in hits]


@app.get("/api/chief/division", response_model=AdministrativeDivisionOut)
async def chief_division(
    user: User = Depends(require_chief),
    session: AsyncSession = Depends(get_session),
) -> AdministrativeDivision:
    if not user.division_code:
        raise HTTPException(status_code=400, detail="No division assigned")
    division = (
        (await session.execute(
            select(AdministrativeDivision).where(AdministrativeDivision.code == user.division_code)
        )).scalar_one_or_none()
    )
    if division is None:
        raise HTTPException(status_code=404, detail="Division not found")
    return division


@app.get("/api/admin/divisions", response_model=list[AdministrativeDivisionOut])
async def admin_list_divisions(
    parent_code: str | None = None,
    level: int | None = None,
    q: str | None = None,
    limit: int = 200,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
) -> Sequence[AdministrativeDivision]:
    limit = max(1, min(2000, int(limit)))
    stmt = select(AdministrativeDivision)
    if parent_code is not None:
        stmt = stmt.where(AdministrativeDivision.parent_code == parent_code)
    elif level is None:
        level = 1

    if level is not None:
        stmt = stmt.where(AdministrativeDivision.level == int(level))
    if q is not None and q.strip():
        keyword = f"%{q.strip()}%"
        stmt = stmt.where(AdministrativeDivision.name.like(keyword))
    stmt = stmt.order_by(AdministrativeDivision.code.asc()).limit(limit)
    result = await session.execute(stmt)
    return list(result.scalars().all())


@app.get("/api/chief/villages", response_model=list[AdministrativeDivisionOut])
async def chief_search_villages(
    q: str | None = None,
    limit: int = 50,
    user: User = Depends(require_chief),
    session: AsyncSession = Depends(get_session),
) -> Sequence[AdministrativeDivision]:
    limit = max(1, min(200, int(limit)))
    scope = (user.division_code or "").strip()
    if not scope:
        return []

    stmt = select(AdministrativeDivision).where(
        AdministrativeDivision.level == 5,
        AdministrativeDivision.code.like(f"{scope}%"),
    )
    if q is not None and q.strip():
        keyword = f"%{q.strip()}%"
        stmt = stmt.where(AdministrativeDivision.name.like(keyword))

    stmt = stmt.order_by(AdministrativeDivision.code.asc()).limit(limit)
    result = await session.execute(stmt)
    return list(result.scalars().all())


@app.get("/api/geo/reverse-division")
async def geo_reverse_division(
    lon: float,
    lat: float,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
) -> dict:
    div = await _resolve_division_by_lonlat(session=session, lon=lon, lat=lat)
    if div is None:
        raise HTTPException(status_code=404, detail="Division not found")
    return {
        "code": div.code,
        "name": div.name,
        "level": div.level,
        "parent_code": div.parent_code,
    }


@app.get("/api/admin/test-dispatch/preview")
async def admin_test_dispatch_preview(
    lon: float,
    lat: float,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
) -> dict:
    nlon, nlat = _normalize_lonlat(lon, lat)
    if abs(nlon) > 180 or abs(nlat) > 90:
        raise HTTPException(status_code=400, detail="invalid lon/lat")

    div = await _resolve_division_by_lonlat(session=session, lon=nlon, lat=nlat)
    if div is None:
        return {
            "ok": False,
            "lon": nlon,
            "lat": nlat,
            "division": None,
            "chief": None,
            "reason": "division not found (check amap_key/quota/network and local administrative_divisions data)",
        }

    chief = (
        (await session.execute(
            select(User)
            .where(User.role == "chief", User.division_code == div.code)
            .order_by(User.id.asc())
            .limit(1)
        )).scalars().first()
    )
    if chief is None:
        chief = await _pick_chief_by_division(session, div.code)

    return {
        "ok": True,
        "lon": nlon,
        "lat": nlat,
        "division": {
            "code": div.code,
            "name": div.name,
            "level": div.level,
            "parent_code": div.parent_code,
        },
        "chief": (
            {
                "id": chief.id,
                "username": chief.username,
                "division_code": chief.division_code,
                "chief_level": chief.chief_level,
            }
            if chief is not None
            else None
        ),
    }


@app.post("/api/admin/test-dispatch/run", response_model=TaskOut)
async def admin_test_dispatch_run(
    payload: TaskCreate,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
) -> Task:
    if payload.lon is None or payload.lat is None:
        raise HTTPException(status_code=400, detail="lon/lat required")

    nlon, nlat = _normalize_lonlat(float(payload.lon), float(payload.lat))
    if abs(nlon) > 180 or abs(nlat) > 90:
        raise HTTPException(status_code=400, detail="invalid lon/lat")

    div = await _resolve_division_by_lonlat(session=session, lon=nlon, lat=nlat)
    if div is None:
        raise HTTPException(status_code=404, detail="Division not found")

    chief = (
        (await session.execute(
            select(User)
            .where(User.role == "chief", User.division_code == div.code)
            .order_by(User.id.asc())
            .limit(1)
        )).scalars().first()
    )
    if chief is None:
        chief = await _pick_chief_by_division(session, div.code)
    if chief is None:
        raise HTTPException(status_code=404, detail="Chief not found")

    task = Task(
        kind=payload.kind or "patrol",
        status="pending",
        title=payload.title,
        category=payload.category,
        division_code=div.code,
        lon=nlon,
        lat=nlat,
        assigned_to=chief.id,
    )
    session.add(task)
    await session.flush()

    session.add(
        Notification(
            user_id=chief.id,
            type="task",
            title="新巡河任务",
            content=payload.title or "系统生成了一个测试巡河任务，请尽快核实并处理。",
            task_id=task.id,
        )
    )

    await session.commit()
    await session.refresh(task)
    return task


def _haversine_m(*, lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    import math

    r = 6371000.0
    p1 = math.radians(float(lat1))
    p2 = math.radians(float(lat2))
    dlat = math.radians(float(lat2) - float(lat1))
    dlon = math.radians(float(lon2) - float(lon1))
    a = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlon / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return float(r * c)


PATROL_END_REASON_OPTIONS = {
    "道路不通",
    "天气原因",
    "定位漂移",
    "现场封控/无法进入",
    "其他",
}


@app.post("/api/chief/tasks/{task_id}/patrol/start", response_model=TaskOut)
async def chief_patrol_start(
    task_id: int,
    payload: ChiefPatrolStartIn,
    user: User = Depends(require_chief),
    session: AsyncSession = Depends(get_session),
) -> Task:
    task = (
        await session.execute(select(Task).where(Task.id == task_id, Task.assigned_to == user.id))
    ).scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.kind != "patrol":
        raise HTTPException(status_code=400, detail="Only patrol task can start patrol")
    if task.status != "accepted":
        raise HTTPException(status_code=400, detail="Task is not accepted")
    if task.patrol_started_at is not None:
        raise HTTPException(status_code=400, detail="Patrol already started")

    now = datetime.utcnow()
    task.patrol_started_at = now
    task.patrol_start_lon = float(payload.lon)
    task.patrol_start_lat = float(payload.lat)
    task.patrol_track_json = json.dumps(
        [{"lon": float(payload.lon), "lat": float(payload.lat), "ts": now.isoformat() + "Z"}],
        ensure_ascii=False,
    )
    await session.commit()
    await session.refresh(task)
    return task


@app.post("/api/chief/tasks/{task_id}/patrol/end", response_model=TaskOut)
async def chief_patrol_end(
    task_id: int,
    payload: ChiefPatrolEndIn,
    user: User = Depends(require_chief),
    session: AsyncSession = Depends(get_session),
) -> Task:
    task = (
        await session.execute(select(Task).where(Task.id == task_id, Task.assigned_to == user.id))
    ).scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.kind != "patrol":
        raise HTTPException(status_code=400, detail="Only patrol task can end patrol")
    if task.status != "accepted":
        raise HTTPException(status_code=400, detail="Task is not accepted")
    if task.patrol_started_at is None:
        raise HTTPException(status_code=400, detail="Patrol not started")
    if task.patrol_ended_at is not None:
        raise HTTPException(status_code=400, detail="Patrol already ended")

    now = datetime.utcnow()
    end_lon = float(payload.lon)
    end_lat = float(payload.lat)

    dist_m: float | None = None
    reached: bool | None = None
    radius_m = 120.0
    if task.lon is not None and task.lat is not None:
        dist_m = _haversine_m(lon1=end_lon, lat1=end_lat, lon2=float(task.lon), lat2=float(task.lat))
        reached = dist_m <= radius_m

    reason = (payload.reason or "").strip()
    if reason and reason not in PATROL_END_REASON_OPTIONS:
        raise HTTPException(status_code=400, detail="无效原因选项")

    if reached is False and not reason:
        raise HTTPException(status_code=400, detail="未到达目标范围，请选择/填写原因")

    task.patrol_ended_at = now
    task.patrol_end_lon = end_lon
    task.patrol_end_lat = end_lat
    task.patrol_reached = reached
    task.patrol_end_reason = reason or None
    task.patrol_end_distance_m = dist_m

    if payload.track is not None:
        task.patrol_track_json = json.dumps(payload.track, ensure_ascii=False)

    await session.commit()
    await session.refresh(task)
    return task


@app.get("/api/admin/tasks/page")
async def admin_list_tasks_page(
    page: int = 1,
    page_size: int = 50,
    q: str | None = None,
    kind: str | None = None,
    status: str | None = None,
    assigned_to: int | None = None,
    division_code: str | None = None,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
) -> dict:
    page = max(1, int(page))
    page_size = max(1, min(200, int(page_size)))

    Assignee = aliased(User)
    Div = aliased(AdministrativeDivision)

    stmt = (
        select(Task, Assignee.username, Div.name)
        .select_from(Task)
        .outerjoin(Assignee, Assignee.id == Task.assigned_to)
        .outerjoin(Div, Div.code == Task.division_code)
    )
    count_stmt = (
        select(func.count(Task.id))
        .select_from(Task)
        .outerjoin(Assignee, Assignee.id == Task.assigned_to)
        .outerjoin(Div, Div.code == Task.division_code)
    )

    if q is not None and q.strip():
        keyword = f"%{q.strip()}%"
        # Try to parse as task ID for exact match
        try:
            task_id = int(q.strip())
            stmt = stmt.where(
                or_(
                    Task.id == task_id,
                    Task.title.like(keyword),
                    Task.category.like(keyword),
                    Task.detail.like(keyword),
                    Assignee.username.like(keyword),
                    Div.name.like(keyword),
                )
            )
            count_stmt = count_stmt.where(
                or_(
                    Task.id == task_id,
                    Task.title.like(keyword),
                    Task.category.like(keyword),
                    Task.detail.like(keyword),
                    Assignee.username.like(keyword),
                    Div.name.like(keyword),
                )
            )
        except ValueError:
            stmt = stmt.where(
                or_(
                    Task.title.like(keyword),
                    Task.category.like(keyword),
                    Task.detail.like(keyword),
                    Assignee.username.like(keyword),
                    Div.name.like(keyword),
                )
            )
            count_stmt = count_stmt.where(
                or_(
                    Task.title.like(keyword),
                    Task.category.like(keyword),
                    Task.detail.like(keyword),
                    Assignee.username.like(keyword),
                    Div.name.like(keyword),
                )
            )

    if kind is not None and kind.strip():
        k = kind.strip()
        stmt = stmt.where(Task.kind == k)
        count_stmt = count_stmt.where(Task.kind == k)

    if status is not None and status.strip():
        s = status.strip()
        stmt = stmt.where(Task.status == s)
        count_stmt = count_stmt.where(Task.status == s)

    if assigned_to is not None:
        aid = int(assigned_to)
        stmt = stmt.where(Task.assigned_to == aid)
        count_stmt = count_stmt.where(Task.assigned_to == aid)

    if division_code is not None and division_code.strip():
        dc = division_code.strip()
        stmt = stmt.where(Task.division_code == dc)
        count_stmt = count_stmt.where(Task.division_code == dc)

    total = int((await session.execute(count_stmt)).scalar_one() or 0)

    stmt = (
        stmt.order_by(Task.id.desc())
        .limit(page_size)
        .offset((page - 1) * page_size)
    )
    result = await session.execute(stmt)

    items: list[dict] = []
    for t, uname, dname in result.all():
        items.append(
            {
                "id": t.id,
                "kind": t.kind,
                "status": t.status,
                "detail": t.detail,
                "title": t.title,
                "category": t.category,
                "division_code": t.division_code,
                "division_name": dname,
                "lon": t.lon,
                "lat": t.lat,
                "feedback": t.feedback,
                "completion_images": t.completion_images,
                "assigned_to": t.assigned_to,
                "assigned_username": uname,
                "deadline_at": t.deadline_at,
                "last_reminded_at": t.last_reminded_at,
                "remind_count": t.remind_count or 0,
                "overdue_state": _task_overdue_state(t),
                "created_at": t.created_at,
                "updated_at": t.updated_at,
            }
        )

    return {"items": items, "total": total, "page": page, "page_size": page_size}


@app.get("/api/admin/tasks/analytics", response_model=AdminTaskAnalyticsOut)
async def admin_task_analytics(
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
) -> AdminTaskAnalyticsOut:
    tasks = list((await session.execute(select(Task).order_by(Task.updated_at.desc()))).scalars().all())
    reports = list((await session.execute(select(Report))).scalars().all())
    detections = list((await session.execute(select(DetectionResult))).scalars().all())
    now = datetime.utcnow()
    start_today = now.replace(hour=0, minute=0, second=0, microsecond=0)

    status_counts: dict[str, int] = {}
    kind_counts: dict[str, int] = {}
    review_counts: dict[str, int] = {}
    template_counts: dict[str, int] = {}
    overdue_items: list[dict[str, Any]] = []
    reminder_items: list[dict[str, Any]] = []
    pending_review_items: list[dict[str, Any]] = []
    turnaround_hours: list[float] = []
    completed_today = 0
    overdue_tasks = 0
    due_soon_tasks = 0
    completed_tasks = 0

    for task in tasks:
        status_key = (task.status or "unknown").strip() or "unknown"
        kind_key = (task.kind or "unknown").strip() or "unknown"
        status_counts[status_key] = status_counts.get(status_key, 0) + 1
        kind_counts[kind_key] = kind_counts.get(kind_key, 0) + 1

        overdue_state = _task_overdue_state(task, now=now)
        if overdue_state == "overdue":
            overdue_tasks += 1
            overdue_items.append(
                {
                    "id": task.id,
                    "title": task.title or f"任务 #{task.id}",
                    "status": task.status,
                    "deadline_at": task.deadline_at,
                    "assigned_to": task.assigned_to,
                    "remind_count": task.remind_count or 0,
                }
            )
        elif overdue_state == "due_soon":
            due_soon_tasks += 1
            reminder_items.append(
                {
                    "id": task.id,
                    "title": task.title or f"任务 #{task.id}",
                    "status": task.status,
                    "deadline_at": task.deadline_at,
                    "last_reminded_at": task.last_reminded_at,
                    "remind_count": task.remind_count or 0,
                }
            )

        if task.status in {"done", "succeeded"}:
            completed_tasks += 1
            if task.updated_at >= start_today:
                completed_today += 1
            turnaround_hours.append(max(0.0, (task.updated_at - task.created_at).total_seconds() / 3600))

    for det in detections:
        key = (det.review_status or "pending").strip() or "pending"
        review_counts[key] = review_counts.get(key, 0) + 1
        if key == "pending" and len(pending_review_items) < 8:
            pending_review_items.append(
                {
                    "id": det.id,
                    "task_id": det.task_id,
                    "category": det.category,
                    "confidence": det.confidence,
                    "created_at": det.created_at,
                }
            )

    for report in reports:
        key = (report.template_name or "standard").strip() or "standard"
        template_counts[key] = template_counts.get(key, 0) + 1

    total_tasks = len(tasks)
    completion_rate = round((completed_tasks / total_tasks) * 100, 2) if total_tasks else 0.0
    avg_turnaround = round(sum(turnaround_hours) / len(turnaround_hours), 2) if turnaround_hours else None
    overdue_items.sort(key=lambda item: item.get("deadline_at") or datetime.max)
    reminder_items.sort(key=lambda item: item.get("deadline_at") or datetime.max)

    return AdminTaskAnalyticsOut(
        total_tasks=total_tasks,
        overdue_tasks=overdue_tasks,
        due_soon_tasks=due_soon_tasks,
        completed_today=completed_today,
        completion_rate=completion_rate,
        avg_turnaround_hours=avg_turnaround,
        status_counts=status_counts,
        kind_counts=kind_counts,
        review_counts=review_counts,
        report_template_counts=template_counts,
        overdue_items=overdue_items[:8],
        pending_review_items=pending_review_items[:8],
        reminder_items=reminder_items[:8],
    )


@app.patch("/api/admin/tasks/{task_id}", response_model=TaskOut)
async def admin_update_task(
    task_id: int,
    payload: AdminTaskUpdateIn,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
) -> Task:
    task = (await session.execute(select(Task).where(Task.id == task_id))).scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    if payload.deadline_at is not None:
        task.deadline_at = payload.deadline_at
    if payload.status is not None and payload.status.strip():
        task.status = payload.status.strip()
    if payload.assigned_to is not None:
        task.assigned_to = int(payload.assigned_to)
    session.add(task)
    await session.commit()
    await session.refresh(task)
    return task


@app.post("/api/admin/tasks/{task_id}/remind")
async def admin_remind_task(
    task_id: int,
    payload: AdminTaskRemindIn,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
) -> dict[str, Any]:
    task = (await session.execute(select(Task).where(Task.id == task_id))).scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.assigned_to is None:
        raise HTTPException(status_code=400, detail="Task has no assignee")
    chief = (await session.execute(select(User).where(User.id == task.assigned_to, User.role == "chief"))).scalar_one_or_none()
    if chief is None:
        raise HTTPException(status_code=404, detail="Chief not found")
    task.remind_count = int(task.remind_count or 0) + 1
    task.last_reminded_at = datetime.utcnow()
    title = f"任务催办：{task.title or f'任务 #{task.id}'}"
    deadline_text = task.deadline_at.isoformat(sep=' ', timespec='minutes') if task.deadline_at else "未设置"
    content = (payload.content or "").strip() or f"请尽快处理任务 #{task.id}，当前状态为 {task.status}，截止时间 {deadline_text}。"
    session.add(task)
    session.add(Notification(user_id=chief.id, type="task_reminder", title=title, content=content, task_id=task.id))
    await session.commit()
    return {"ok": True, "task_id": task.id, "remind_count": task.remind_count, "last_reminded_at": task.last_reminded_at}


@app.post("/api/tasks/{task_id}/sandbox", response_model=SandboxInitOut)
async def init_sandbox(task_id: int) -> SandboxInitOut:
    paths = ensure_sandbox(_storage_root(), task_id)
    entry = default_entry()
    entry_url = f"/static/sandboxes/task_{task_id}/{entry}"
    _ = paths
    return SandboxInitOut(task_id=task_id, entry=entry, entry_url=entry_url)


@app.get("/api/tasks/{task_id}/sandbox/files", response_model=SandboxFilesOut)
async def sandbox_files(task_id: int) -> SandboxFilesOut:
    paths = ensure_sandbox(_storage_root(), task_id)
    return SandboxFilesOut(src=list_files(paths.src), build=list_files(paths.build))


@app.get("/api/tasks/{task_id}/sandbox/file", response_model=SandboxReadOut)
async def sandbox_read_file(task_id: int, path: str) -> SandboxReadOut:
    try:
        paths = ensure_sandbox(_storage_root(), task_id)
        rel = path
        if not rel.startswith("src/"):
            raise SandboxPathError("Only src/ files are readable")
        abs_path = resolve_in(paths.root, rel)
        if not abs_path.exists() or not abs_path.is_file():
            raise HTTPException(status_code=404, detail="File not found")
        content = read_text_file(abs_path)
        return SandboxReadOut(path=rel, content=content)
    except SandboxPathError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/tasks/{task_id}/sandbox/export-pdf", response_model=SandboxExportPdfOut)
async def sandbox_export_pdf(task_id: int, payload: SandboxExportPdfIn, request: Request) -> SandboxExportPdfOut:
    try:
        entry = payload.entry or default_entry()
        out = await export_pdf(
            storage_root=_storage_root(),
            task_id=task_id,
            entry=entry,
            base_url=str(request.base_url).rstrip("/"),
        )
        return SandboxExportPdfOut(
            entry=out["entry"],
            html_output=out["html_output"],
            pdf_output=out["pdf_output"],
            pdf_url=out["pdf_url"],
        )
    except SandboxPathError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.put("/api/tasks/{task_id}/sandbox/file", response_model=SandboxWriteOut)
async def sandbox_write_file(task_id: int, path: str, payload: SandboxWriteIn) -> SandboxWriteOut:
    try:
        paths = ensure_sandbox(_storage_root(), task_id)
        rel = path
        if not rel.startswith("src/") or not rel.endswith(".md"):
            raise SandboxPathError("Only src/*.md files are writable")
        abs_path = resolve_in(paths.root, rel)
        write_text_file(abs_path, payload.content)
        return SandboxWriteOut(path=rel)
    except SandboxPathError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/tasks/{task_id}/sandbox/render", response_model=SandboxRenderOut)
async def sandbox_render(task_id: int, payload: SandboxRenderIn) -> SandboxRenderOut:
    try:
        entry = payload.entry or default_entry()
        out = render(storage_root=_storage_root(), task_id=task_id, entry=entry)
        return SandboxRenderOut(entry=out["entry"], output=out["output"], output_url=out["output_url"])
    except SandboxPathError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/items", response_model=ItemOut)
async def create_item(payload: ItemCreate, session: AsyncSession = Depends(get_session)) -> Item:
    item = Item(title=payload.title)
    session.add(item)
    await session.commit()
    await session.refresh(item)
    return item


@app.get("/api/items", response_model=list[ItemOut])
async def list_items(session: AsyncSession = Depends(get_session)) -> Sequence[Item]:
    result = await session.execute(select(Item).order_by(Item.id.desc()))
    return list(result.scalars().all())


@app.get("/api/chief/notifications/unread-count", response_model=UnreadCountOut)
async def chief_unread_count(
    user: User = Depends(require_chief),
    session: AsyncSession = Depends(get_session),
) -> UnreadCountOut:
    result = await session.execute(
        select(Notification)
        .where(Notification.user_id == user.id, Notification.read == False)
    )
    return UnreadCountOut(count=len(list(result.scalars().all())))


@app.get("/api/chief/notifications/{notification_id}", response_model=NotificationDetailOut)
async def chief_get_notification_detail(
    notification_id: int,
    user: User = Depends(require_chief),
    session: AsyncSession = Depends(get_session),
) -> NotificationDetailOut:
    notif = (
        await session.execute(
            select(Notification).where(Notification.id == notification_id, Notification.user_id == user.id)
        )
    ).scalar_one_or_none()
    if notif is None:
        raise HTTPException(status_code=404, detail="Notification not found")

    task: Task | None = None
    if notif.task_id is not None:
        task = (
            await session.execute(
                select(Task).where(Task.id == notif.task_id, Task.assigned_to == user.id)
            )
        ).scalar_one_or_none()

    return NotificationDetailOut(notification=notif, task=task)


@app.post("/api/tasks", response_model=TaskOut)
async def create_task(payload: TaskCreate, session: AsyncSession = Depends(get_session)) -> Task:
    task = Task(
        kind=payload.kind,
        status="pending",
        title=payload.title,
        category=payload.category,
        lon=payload.lon,
        lat=payload.lat,
        assigned_to=payload.assigned_to,
        deadline_at=payload.deadline_at,
    )
    session.add(task)
    await session.commit()
    await session.refresh(task)
    return task


@app.post("/api/chief/notifications/broadcast")
async def chief_broadcast_notification(
    title: str = Form(...),
    content: str = Form(""),
    files: list[UploadFile] = File(default_factory=list),
    user: User = Depends(require_chief),
    session: AsyncSession = Depends(get_session),
) -> dict:
    scope = (user.division_code or "").strip()
    if not scope:
        raise HTTPException(status_code=400, detail="division_code not set")

    is_lowest_level = False
    if user.chief_level is not None:
        try:
            is_lowest_level = int(user.chief_level) >= 5
        except Exception:
            is_lowest_level = False
    else:
        # Best-effort fallback: village code is typically 12 digits.
        if len(scope) >= 12:
            is_lowest_level = True

    if is_lowest_level:
        raise HTTPException(status_code=403, detail="lowest level chief cannot broadcast")

    recipients = (
        (await session.execute(
            select(User)
            .where(
                User.role == "chief",
                User.division_code.is_not(None),
                User.division_code.like(f"{scope}%"),
                User.division_code != scope,
            )
        )).scalars().all()
    )
    if not recipients:
        return {"ok": True, "count": 0}

    storage_root = _storage_root()
    batch = f"chief_broadcast_{int(random.random() * 1_000_000)}"
    out_dir = storage_root / "notifications" / batch
    out_dir.mkdir(parents=True, exist_ok=True)

    rel_paths: list[str] = []
    for i, f in enumerate(files[:20]):
        suffix = Path(f.filename or "").suffix
        if not suffix:
            suffix = ".jpg"
        name = f"img_{int(random.random() * 1_000_000)}_{i}{suffix}"
        abs_path = out_dir / name
        data = await f.read()
        abs_path.write_bytes(data)
        rel_paths.append(f"notifications/{batch}/{name}")

    images_json = json.dumps(rel_paths, ensure_ascii=False) if rel_paths else None

    for u in recipients:
        session.add(
            Notification(
                user_id=u.id,
                type="broadcast",
                title=title,
                content=content,
                images_json=images_json,
                task_id=None,
            )
        )

    await session.commit()
    return {"ok": True, "count": len(recipients)}


@app.post("/api/admin/notifications/broadcast")
async def admin_broadcast_notification(
    title: str = Form(...),
    content: str = Form(""),
    files: list[UploadFile] = File(default_factory=list),
    _admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> dict:
    chiefs = (await session.execute(select(User).where(User.role == "chief"))).scalars().all()
    if not chiefs:
        return {"ok": True, "count": 0}

    storage_root = _storage_root()
    batch = f"broadcast_{int(random.random() * 1_000_000)}"
    out_dir = storage_root / "notifications" / batch
    out_dir.mkdir(parents=True, exist_ok=True)

    rel_paths: list[str] = []
    for i, f in enumerate(files[:20]):
        suffix = Path(f.filename or "").suffix
        if not suffix:
            suffix = ".jpg"
        name = f"img_{int(random.random() * 1_000_000)}_{i}{suffix}"
        abs_path = out_dir / name
        data = await f.read()
        abs_path.write_bytes(data)
        rel_paths.append(f"notifications/{batch}/{name}")

    images_json = json.dumps(rel_paths, ensure_ascii=False) if rel_paths else None
    for u in chiefs:
        session.add(
            Notification(
                user_id=u.id,
                type="broadcast",
                title=title,
                content=content,
                images_json=images_json,
                task_id=None,
            )
        )

    await session.commit()
    return {"ok": True, "count": len(chiefs)}


@app.post("/api/chief/tasks/{task_id}/complete-with-images", response_model=TaskOut)
async def chief_complete_task_with_images(
    task_id: int,
    feedback: str = Form(""),
    files: list[UploadFile] = File(default_factory=list),
    user: User = Depends(require_chief),
    session: AsyncSession = Depends(get_session),
) -> Task:
    task = (
        await session.execute(select(Task).where(Task.id == task_id, Task.assigned_to == user.id))
    ).scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.status != "accepted":
        raise HTTPException(status_code=400, detail="Task is not accepted")
    if task.kind == "patrol":
        if task.patrol_started_at is None:
            raise HTTPException(status_code=400, detail="请先开始巡河")
        if task.patrol_ended_at is None:
            raise HTTPException(status_code=400, detail="请先结束巡河")
    if not files:
        raise HTTPException(status_code=400, detail="At least one image is required")

    storage_root = _storage_root()
    out_dir = storage_root / "completions" / f"task_{task_id}"
    out_dir.mkdir(parents=True, exist_ok=True)

    rel_paths: list[str] = []
    for i, f in enumerate(files[:20]):
        suffix = Path(f.filename or "").suffix
        if not suffix:
            suffix = ".jpg"
        name = f"img_{task_id}_{int(random.random() * 1_000_000)}_{i}{suffix}"
        abs_path = out_dir / name
        data = await f.read()
        abs_path.write_bytes(data)
        rel_paths.append(f"completions/task_{task_id}/{name}")

    task.status = "done"
    task.feedback = feedback
    task.completion_images_json = json.dumps(rel_paths, ensure_ascii=False)
    session.add(task)
    await session.commit()
    await session.refresh(task)
    return task


@app.get("/api/tasks", response_model=list[TaskOut])
async def list_tasks(limit: int = 50, session: AsyncSession = Depends(get_session)) -> Sequence[Task]:
    result = await session.execute(select(Task).order_by(Task.id.desc()).limit(limit))
    return list(result.scalars().all())


@app.get("/api/tasks/{task_id}", response_model=TaskOut)
async def get_task(task_id: int, session: AsyncSession = Depends(get_session)) -> Task:
    result = await session.execute(select(Task).where(Task.id == task_id))
    task = result.scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task




@app.post("/api/chief/feedback", response_model=FeedbackOut)
async def chief_submit_feedback(
    content: str = Form(...),
    files: list[UploadFile] = File(default_factory=list),
    user: User = Depends(require_chief),
    session: AsyncSession = Depends(get_session),
) -> Feedback:
    text = (content or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Invalid content")

    storage_root = _storage_root()
    batch = hashlib.md5(f"fb:{user.id}:{random.random()}".encode("utf-8")).hexdigest()[:10]
    out_dir = storage_root / "feedbacks" / f"user_{user.id}" / batch
    out_dir.mkdir(parents=True, exist_ok=True)

    rel_paths: list[str] = []
    for i, f in enumerate(files[:20]):
        suffix = Path(f.filename or "").suffix
        if not suffix:
            suffix = ".jpg"
        name = f"fb_{i}{suffix}".lower()
        data = await f.read()
        (out_dir / name).write_bytes(data)
        rel_paths.append(f"feedbacks/user_{user.id}/{batch}/{name}")

    images_json = json.dumps(rel_paths, ensure_ascii=False) if rel_paths else None
    item = Feedback(user_id=user.id, content=text, images_json=images_json)
    session.add(item)
    await session.commit()
    await session.refresh(item)
    return item


@app.get("/api/admin/feedbacks", response_model=list[AdminFeedbackOut])
async def admin_list_feedbacks(
    limit: int = 100,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
) -> list[AdminFeedbackOut]:
    limit = max(1, min(int(limit or 100), 500))
    result = await session.execute(
        select(Feedback, User)
        .join(User, Feedback.user_id == User.id)
        .order_by(Feedback.id.desc())
        .limit(limit)
    )
    out: list[AdminFeedbackOut] = []
    for fb, u in result.all():
        out.append(
            AdminFeedbackOut(
                id=fb.id,
                user_id=fb.user_id,
                username=u.username,
                content=fb.content,
                images=fb.images,
                created_at=fb.created_at,
            )
        )
    return out


@app.get("/api/admin/chiefs/page", response_model=AdminChiefsPageOut)
async def admin_list_chiefs_page(
    page: int = 1,
    page_size: int = 50,
    q: str | None = None,
    division_code: str | None = None,
    chief_level: int | None = None,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
) -> AdminChiefsPageOut:
    page = max(1, int(page))
    page_size = max(1, min(200, int(page_size)))

    Div = aliased(AdministrativeDivision)

    stmt = (
        select(User, Div.name)
        .select_from(User)
        .outerjoin(Div, Div.code == User.division_code)
        .where(User.role == "chief")
    )
    count_stmt = (
        select(func.count(func.distinct(User.id)))
        .select_from(User)
        .outerjoin(Div, Div.code == User.division_code)
        .where(User.role == "chief")
    )

    if q is not None and q.strip():
        keyword = f"%{q.strip()}%"
        stmt = stmt.where(or_(User.username.like(keyword), Div.name.like(keyword)))
        count_stmt = count_stmt.where(or_(User.username.like(keyword), Div.name.like(keyword)))

    if division_code is not None and division_code.strip():
        dc = division_code.strip()
        stmt = stmt.where(User.division_code == dc)
        count_stmt = count_stmt.where(User.division_code == dc)

    if chief_level is not None:
        lvl = int(chief_level)
        stmt = stmt.where(User.chief_level == lvl)
        count_stmt = count_stmt.where(User.chief_level == lvl)

    total = (await session.execute(count_stmt)).scalar_one()

    stmt = (
        stmt.order_by(User.id.desc())
        .limit(page_size)
        .offset((page - 1) * page_size)
    )

    result = await session.execute(stmt)

    items: list[AdminChiefAccountOut] = []
    for user, division_name in result.all():
        items.append(
            AdminChiefAccountOut(
                id=user.id,
                username=user.username,
                division_code=user.division_code,
                chief_level=user.chief_level,
                division_name=division_name,
                created_at=user.created_at,
            )
        )

    return AdminChiefsPageOut(items=items, total=int(total), page=page, page_size=page_size)


@app.get("/api/chief/ai/sessions", response_model=list[AiChatSessionOut])
async def chief_list_ai_sessions(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_chief),
) -> list[AiChatSession]:
    result = await session.execute(
        select(AiChatSession)
        .where(AiChatSession.user_id == user.id)
        .order_by(AiChatSession.updated_at.desc(), AiChatSession.id.desc())
        .limit(200)
    )
    return list(result.scalars().all())


@app.post("/api/chief/ai/sessions", response_model=AiChatSessionOut)
async def chief_create_ai_session(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_chief),
) -> AiChatSession:
    item = AiChatSession(user_id=user.id, title="新会话")
    session.add(item)
    await session.commit()
    await session.refresh(item)
    return item


@app.get("/api/chief/ai/sessions/{session_id}/messages", response_model=list[AiChatMessageOut])
async def chief_list_ai_messages(
    session_id: int,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_chief),
) -> list[AiChatMessage]:
    sess = (
        await session.execute(
            select(AiChatSession).where(AiChatSession.id == session_id, AiChatSession.user_id == user.id)
        )
    ).scalar_one_or_none()
    if sess is None:
        raise HTTPException(status_code=404, detail="Session not found")
    result = await session.execute(
        select(AiChatMessage)
        .where(AiChatMessage.session_id == session_id)
        .order_by(AiChatMessage.id.asc())
        .limit(2000)
    )
    return list(result.scalars().all())


@app.websocket("/ws/chief/ai-chat")
async def chief_ai_chat_ws(websocket: WebSocket) -> None:
    await websocket.accept()
    token = websocket.query_params.get("token") or ""
    session_id_raw = websocket.query_params.get("session_id") or ""
    if not token:
        await websocket.send_text(json.dumps({"type": "error", "message": "Missing token"}, ensure_ascii=False))
        await websocket.close(code=4401)
        return

    try:
        session_id = int(session_id_raw)
    except Exception:
        session_id = 0
    if session_id <= 0:
        await websocket.send_text(json.dumps({"type": "error", "message": "Missing session_id"}, ensure_ascii=False))
        await websocket.close(code=4400)
        return

    async with AsyncSessionLocal() as session:
        try:
            payload = decode_token(token)
            sub = payload.get("sub")
            user_id = int(sub) if isinstance(sub, str) and sub else 0
        except Exception:
            await websocket.send_text(json.dumps({"type": "error", "message": "Invalid token"}, ensure_ascii=False))
            await websocket.close(code=4401)
            return

        user = (await session.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
        if user is None or user.role != "chief":
            await websocket.send_text(json.dumps({"type": "error", "message": "Unauthorized"}, ensure_ascii=False))
            await websocket.close(code=4403)
            return

        sess = (
            await session.execute(
                select(AiChatSession).where(AiChatSession.id == session_id, AiChatSession.user_id == user.id)
            )
        ).scalar_one_or_none()
        if sess is None:
            await websocket.send_text(json.dumps({"type": "error", "message": "Session not found"}, ensure_ascii=False))
            await websocket.close(code=4404)
            return

        system_prompt = (
            "你是巡检AI助手，面向河湖巡检任务。"
            "回答要简短、可执行，必要时用条目列出：处置建议、拍照要点、风险提示。"
        )

        messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]

        hist = await session.execute(
            select(AiChatMessage)
            .where(AiChatMessage.session_id == session_id)
            .order_by(AiChatMessage.id.desc())
            .limit(40)
        )
        hist_msgs = list(reversed(list(hist.scalars().all())))
        for m in hist_msgs:
            if m.role in ("user", "assistant"):
                messages.append({"role": m.role, "content": m.content})

        agent = Agent(max_steps=6)

        async def tool_chief_profile(_: dict) -> str:
            data = {
                "user_id": user.id,
                "username": user.username,
                "role": user.role,
                "division_code": user.division_code,
                "chief_level": user.chief_level,
                "avatar_url": user.avatar_url,
            }
            return json.dumps(data, ensure_ascii=False)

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
                raise RuntimeError(f"Pandoc not found: {e}")
            except NotImplementedError:
                # Some Windows event loops don't support asyncio subprocesses; fallback to blocking run.
                result = await asyncio.to_thread(
                    subprocess.run,
                    args,
                    cwd=str(workdir),
                    capture_output=True,
                    text=True,
                )
                if result.returncode != 0:
                    msg = (result.stderr or result.stdout or "").strip() or "pandoc failed"
                    raise RuntimeError(f"Pandoc export failed: {msg}")
                return

            stdout_b, stderr_b = await proc.communicate()
            if proc.returncode != 0:
                stdout = (stdout_b or b"").decode("utf-8", errors="ignore")
                stderr = (stderr_b or b"").decode("utf-8", errors="ignore")
                msg = (stderr or stdout).strip() or "pandoc failed"
                raise RuntimeError(f"Pandoc export failed: {msg}")

        async def _export_pdf(
            *,
            md_text: str,
            title: str,
            src_path: Path,
            pdf_path: Path,
            workdir: Path,
        ) -> None:
            backend = _pdf_backend()
            if backend == "pandoc":
                await _export_pdf_with_pandoc(src_path=src_path, pdf_path=pdf_path, workdir=workdir)
                return
            await asyncio.to_thread(
                export_pdf_reportlab,
                md_text=md_text,
                pdf_path=pdf_path,
                title=title,
            )

        async def tool_generate_pdf(args: dict) -> str:
            title = args.get("title")
            md_text = (
                args.get("markdown")
                or args.get("md")
                or args.get("content")
                or args.get("text")
                or args.get("value")
            )
            if not isinstance(title, str) or not title.strip():
                title = "巡检材料"

            if isinstance(md_text, str) and md_text.strip().startswith("{") and "markdown" not in args:
                # Some models may pass a JSON string as the raw 'value'. Try decoding once.
                try:
                    parsed = json.loads(md_text)
                    if isinstance(parsed, dict):
                        if not isinstance(title, str) or not title.strip() or title == "巡检材料":
                            t = parsed.get("title")
                            if isinstance(t, str) and t.strip():
                                title = t
                        m = parsed.get("markdown") or parsed.get("md") or parsed.get("content")
                        if isinstance(m, str) and m.strip():
                            md_text = m
                except Exception:
                    pass

            if not isinstance(md_text, str) or not md_text.strip():
                # Fallback: auto-generate a simple markdown when LLM tool call is malformed.
                prof_raw = await tool_chief_profile({})
                try:
                    prof = json.loads(prof_raw)
                except Exception:
                    prof = {}

                username = str(prof.get("username") or "")
                division_code = str(prof.get("division_code") or "")
                chief_level = str(prof.get("chief_level") or "")
                role = str(prof.get("role") or "chief")

                if title == "巡检材料":
                    title = "自我介绍"

                lines: list[str] = []
                lines.append(f"# {title}")
                lines.append("")
                lines.append("## 基本信息")
                lines.append("")
                lines.append(f"- 用户名：{username or '-'}")
                lines.append(f"- 角色：{role}")
                lines.append(f"- 行政区划编码：{division_code or '-'}")
                lines.append(f"- 级别：{chief_level or '-'}")
                lines.append("")
                lines.append("## 工作简介")
                lines.append("")
                lines.append("负责本责任河段（湖段）日常巡查、问题上报与跟踪整改，协同相关部门推进河湖环境治理与长效管护。")
                lines.append("")
                lines.append("## 工作承诺")
                lines.append("")
                lines.append("- 发现问题及时上报，跟进闭环")
                lines.append("- 巡查过程确保人身安全，规范取证")
                lines.append("- 加强与属地、主管部门联动")
                lines.append("")
                lines.append(f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
                md_text = "\n".join(lines)

            storage_root = _storage_root()
            out_dir = storage_root / "ai_pdfs" / f"session_{session_id}"
            out_dir.mkdir(parents=True, exist_ok=True)
            key = hashlib.md5(f"ai_pdf:{session_id}:{random.random()}".encode("utf-8")).hexdigest()[:12]
            safe = "".join([c for c in title.strip() if c.isalnum() or c in ("_", "-", " ")]).strip().replace(" ", "_")
            safe = safe[:30] if safe else "pdf"
            md_path = out_dir / f"{safe}_{key}.md"
            pdf_path = out_dir / f"{safe}_{key}.pdf"
            md_path.write_text(md_text, encoding="utf-8")
            await _export_pdf(
                md_text=md_text,
                title=title,
                src_path=md_path,
                pdf_path=pdf_path,
                workdir=out_dir,
            )
            rel_pdf = f"ai_pdfs/session_{session_id}/{pdf_path.name}"
            url = f"/static/{rel_pdf}"
            return json.dumps({"title": title, "pdf_url": url}, ensure_ascii=False)

        async def tool_search_knowledge(args: dict) -> str:
            query = args.get("query") or args.get("question") or args.get("keyword") or args.get("value") or ""
            category = args.get("category")
            top_k = args.get("top_k") or args.get("limit") or get_settings().rag_top_k
            if not isinstance(query, str) or not query.strip():
                return json.dumps([], ensure_ascii=False)
            hits = await hybrid_search(session, query=query, top_k=int(top_k), category=category if isinstance(category, str) else None)
            return json.dumps([
                {
                    "title": hit.title,
                    "category": hit.category,
                    "heading": hit.heading,
                    "snippet": hit.snippet,
                    "score": hit.score,
                    "source_name": hit.source_name,
                }
                for hit in hits
            ], ensure_ascii=False)

        tools = [
            Tool(name="get_chief_profile_summary", description="Get current chief profile summary JSON.", handler=tool_chief_profile),
            Tool(name="search_knowledge", description="Search local RAG knowledge base. Input JSON: {query, category?, top_k?}. Returns relevant policy, rule, and reservoir snippets.", handler=tool_search_knowledge),
            Tool(name="generate_pdf", description="Generate a PDF from markdown. Input JSON: {title, markdown}. Returns {title,pdf_url}.", handler=tool_generate_pdf),
        ]

        def _looks_like_pdf_request(text: str) -> bool:
            t = (text or "").lower()
            return ("pdf" in t) or ("生成" in text and "pdf" in t) or ("导出" in text and "pdf" in t) or ("生成pdf" in t) or ("导出pdf" in t)

        try:
            while True:
                raw = await websocket.receive_text()
                try:
                    data = json.loads(raw)
                except Exception:
                    await websocket.send_text(json.dumps({"type": "error", "message": "Invalid message"}, ensure_ascii=False))
                    continue

                typ = data.get("type")
                if typ == "reset":
                    messages = [{"role": "system", "content": system_prompt}]
                    await websocket.send_text(json.dumps({"type": "done"}, ensure_ascii=False))
                    continue

                if typ != "user":
                    await websocket.send_text(json.dumps({"type": "error", "message": "Invalid type"}, ensure_ascii=False))
                    continue

                content = data.get("content")
                if not isinstance(content, str) or not content.strip():
                    await websocket.send_text(json.dumps({"type": "error", "message": "Empty content"}, ensure_ascii=False))
                    continue

                user_text = content.strip()
                messages.append({"role": "user", "content": user_text})

                session.add(AiChatMessage(session_id=session_id, role="user", content=user_text))
                if sess.title == "新会话":
                    t = user_text.replace("\n", " ").strip()
                    if len(t) > 20:
                        t = t[:20] + "…"
                    if t:
                        sess.title = t
                        session.add(sess)
                sess.updated_at = datetime.utcnow()
                session.add(sess)
                await session.commit()

                buf: list[str] = []
                try:
                    initial_hits = await hybrid_search(session, query=user_text, top_k=min(4, int(get_settings().rag_top_k or 6)))
                    initial_context = render_hits_context(initial_hits, max_chars=1200)
                    if _looks_like_pdf_request(user_text):
                        transcript_lines: list[str] = []
                        for m in messages[1:][-14:]:
                            r = m.get("role")
                            c = (m.get("content") or "").strip()
                            if r in ("user", "assistant") and c:
                                transcript_lines.append(f"{r}: {c}")
                        transcript = "\n".join(transcript_lines)
                        user_prompt = (transcript + "\n\n" if transcript else "") + user_text

                        system_prompt_for_tools = (
                            system_prompt
                            + "\n\n"
                            + "When user requests to generate or export PDF, you should generate a markdown document and call generate_pdf tool. "
                            + "Then provide the PDF link in Final using markdown link syntax so user can preview."
                            + "\n\n"
                            + "IMPORTANT: Action Input must be a valid JSON object. If markdown has multiple lines, encode newlines as \\n inside the JSON string. "
                            + "Call generate_pdf with keys: {title: string, markdown: string}."
                        )
                        if initial_context:
                            system_prompt_for_tools += (
                                "\n\n以下是本地知识库的初始召回结果，请优先参考；如不够再调用 search_knowledge 工具继续检索：\n"
                                + initial_context
                            )

                        out: str | None = None
                        try:
                            out = await agent.run_react(
                                system_prompt=system_prompt_for_tools,
                                user_prompt=user_prompt,
                                tools=tools,
                            )
                        except Exception:
                            out = None

                        # If LLM tool call fails or doesn't include pdf link, generate PDF on server side.
                        if not out:
                            obs = await tool_generate_pdf({"title": "自我介绍"})
                            try:
                                payload = json.loads(obs)
                            except Exception:
                                payload = {}
                            pdf_url = payload.get("pdf_url")
                            if isinstance(pdf_url, str) and pdf_url:
                                out = f"已生成 PDF：[点击预览]({pdf_url})"
                            else:
                                out = "生成 PDF 失败（服务异常）"

                        if "/static/" not in out and "pdf" not in out.lower():
                            # Treat out as markdown content and export it to PDF.
                            obs = await tool_generate_pdf({"title": "巡检材料", "markdown": out})
                            try:
                                payload = json.loads(obs)
                            except Exception:
                                payload = {}
                            pdf_url = payload.get("pdf_url")
                            if isinstance(pdf_url, str) and pdf_url:
                                out = out.rstrip() + f"\n\n已生成 PDF：[点击预览]({pdf_url})"

                        for i in range(0, len(out), 80):
                            chunk = out[i : i + 80]
                            buf.append(chunk)
                            await websocket.send_text(json.dumps({"type": "delta", "content": chunk}, ensure_ascii=False))
                    else:
                        model_messages = list(messages[:-1])
                        if initial_context:
                            model_messages.append({
                                "role": "system",
                                "content": "回答时优先参考本地知识库，若知识库不足再基于常识补充。以下为初始召回结果：\n" + initial_context,
                            })
                        model_messages.append(messages[-1])
                        async for chunk in agent.chat_stream(model_messages):
                            buf.append(chunk)
                            await websocket.send_text(json.dumps({"type": "delta", "content": chunk}, ensure_ascii=False))
                except Exception as e:
                    msg = (str(e) or "").strip() or type(e).__name__
                    await websocket.send_text(json.dumps({"type": "error", "message": msg}, ensure_ascii=False))
                    continue

                full = "".join(buf).strip()
                messages.append({"role": "assistant", "content": full or ""})

                session.add(AiChatMessage(session_id=session_id, role="assistant", content=full or ""))
                sess.updated_at = datetime.utcnow()
                session.add(sess)
                await session.commit()

                if len(messages) > 30:
                    messages = [messages[0]] + messages[-29:]
                await websocket.send_text(json.dumps({"type": "done"}, ensure_ascii=False))
        except WebSocketDisconnect:
            return


@app.post("/api/admin/chiefs", response_model=AdminCreateChiefOut)
async def admin_create_chief(
    payload: AdminCreateChiefIn,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
) -> AdminCreateChiefOut:
    existing = await _get_user_by_username(session, payload.username)
    if existing is not None:
        raise HTTPException(status_code=400, detail="Username already exists")

    division = None
    if payload.division_code is not None and payload.division_code.strip():
        division = (
            (await session.execute(
                select(AdministrativeDivision).where(AdministrativeDivision.code == payload.division_code.strip())
            )).scalar_one_or_none()
        )
        if division is None:
            raise HTTPException(status_code=404, detail="Division not found")

    user = User(
        username=payload.username,
        password_hash=hash_password(payload.password),
        role="chief",
        division_code=(payload.division_code.strip() if payload.division_code is not None else None),
        chief_level=(payload.chief_level if payload.chief_level is not None else (int(division.level) if division is not None else None)),
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)

    return AdminCreateChiefOut(user=user)


@app.get("/api/admin/chiefs", response_model=list[AdminChiefAccountOut])
async def admin_list_chiefs(
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
) -> list[AdminChiefAccountOut]:
    result = await session.execute(
        select(User)
        .where(User.role == "chief")
        .order_by(User.id.desc())
    )

    out: list[AdminChiefAccountOut] = []
    for user in result.scalars().all():
        division_name = None
        if user.division_code:
            div = (
                (await session.execute(
                    select(AdministrativeDivision).where(AdministrativeDivision.code == user.division_code)
                )).scalar_one_or_none()
            )
            if div is not None:
                division_name = div.name
        out.append(
            AdminChiefAccountOut(
                id=user.id,
                username=user.username,
                division_code=user.division_code,
                chief_level=user.chief_level,
                division_name=division_name,
                created_at=user.created_at,
            )
        )
    return out


@app.post("/api/admin/chiefs/{user_id}/reset-password", response_model=UserOut)
async def admin_reset_chief_password(
    user_id: int,
    payload: AdminResetPasswordIn,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
) -> User:
    if len(payload.password) < 6:
        raise HTTPException(status_code=400, detail="Password too short")

    user = (await session.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if user is None or user.role != "chief":
        raise HTTPException(status_code=404, detail="Chief not found")

    user.password_hash = hash_password(payload.password)
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


@app.get("/api/detections", response_model=list[DetectionOut])
async def list_detections(task_id: int, session: AsyncSession = Depends(get_session)) -> Sequence[DetectionResult]:
    result = await session.execute(
        select(DetectionResult).where(DetectionResult.task_id == task_id).order_by(DetectionResult.id.desc())
    )
    return list(result.scalars().all())


@app.get("/api/admin/detection/backends", response_model=list[DetectionBackendOut])
async def admin_detection_backends(_admin: User = Depends(require_admin)) -> list[DetectionBackendOut]:
    return [DetectionBackendOut(**item) for item in supported_detection_backends()]


@app.post("/api/admin/detection/inspect-local-pt", response_model=DetectionModelInspectOut)
async def admin_inspect_local_detection_model(
    payload: DetectionModelInspectIn,
    _admin: User = Depends(require_admin),
) -> DetectionModelInspectOut:
    return DetectionModelInspectOut(**inspect_local_pt_checkpoint(payload.model_path))


@app.patch("/api/admin/detections/{detection_id}/review", response_model=DetectionOut)
async def admin_review_detection(
    detection_id: int,
    payload: DetectionReviewIn,
    admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> DetectionResult:
    det = (await session.execute(select(DetectionResult).where(DetectionResult.id == detection_id))).scalar_one_or_none()
    if det is None:
        raise HTTPException(status_code=404, detail="Detection not found")

    status = (payload.review_status or "").strip().lower()
    if status not in {"pending", "approved", "rejected", "corrected"}:
        raise HTTPException(status_code=400, detail="review_status must be one of pending/approved/rejected/corrected")

    reviewed_category = (payload.reviewed_category or "").strip() or None
    if reviewed_category and "\n" in reviewed_category:
        raise HTTPException(status_code=400, detail="Invalid reviewed_category")

    if (payload.reviewed_lon is None) ^ (payload.reviewed_lat is None):
        raise HTTPException(status_code=400, detail="reviewed_lon and reviewed_lat must be provided together")

    if status == "pending":
        det.review_status = "pending"
        det.review_comment = None
        det.reviewed_by = None
        det.reviewed_at = None
        det.reviewed_category = None
        det.reviewed_lon = None
        det.reviewed_lat = None
    else:
        det.review_status = status
        det.review_comment = (payload.review_comment or "").strip() or None
        det.reviewed_by = admin.id
        det.reviewed_at = datetime.utcnow()
        if status == "corrected":
            det.reviewed_category = reviewed_category
            if payload.reviewed_lon is not None and payload.reviewed_lat is not None:
                corrected_lon, corrected_lat = _normalize_lonlat(float(payload.reviewed_lon), float(payload.reviewed_lat))
                det.reviewed_lon = corrected_lon
                det.reviewed_lat = corrected_lat
            else:
                det.reviewed_lon = None
                det.reviewed_lat = None
        else:
            det.reviewed_category = None
            det.reviewed_lon = None
            det.reviewed_lat = None

    await session.commit()
    await session.refresh(det)
    return det


@app.post("/api/admin/tasks/{task_id}/detect-compare", response_model=DetectionCompareOut)
async def admin_compare_detection_backends(
    task_id: int,
    payload: DetectionCompareRequest,
    _admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> DetectionCompareOut:
    task = (await session.execute(select(Task).where(Task.id == task_id))).scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")

    min_lon, min_lat, max_lon, max_lat = await _resolve_detection_bbox(
        session,
        task=task,
        min_lon=payload.min_lon,
        min_lat=payload.min_lat,
        max_lon=payload.max_lon,
        max_lat=payload.max_lat,
    )
    source_path = await _latest_tif_source_for_task(session, task.id)

    baseline_run = await run_detection(
        DetectionEngineRequest(
            task_id=task.id,
            source_path=source_path,
            min_lon=min_lon,
            min_lat=min_lat,
            max_lon=max_lon,
            max_lat=max_lat,
            count=(int(payload.count) if payload.count is not None else None),
            categories=list(payload.categories or []),
            backend=payload.baseline_backend,
            model=payload.baseline_model,
            prompt=payload.prompt,
            params=dict(payload.baseline_params or {}),
            mode="compare_baseline",
        )
    )
    candidate_run = await run_detection(
        DetectionEngineRequest(
            task_id=task.id,
            source_path=source_path,
            min_lon=min_lon,
            min_lat=min_lat,
            max_lon=max_lon,
            max_lat=max_lat,
            count=(int(payload.count) if payload.count is not None else None),
            categories=list(payload.categories or []),
            backend=payload.candidate_backend,
            model=payload.candidate_model,
            prompt=payload.prompt,
            params=dict(payload.candidate_params or {}),
            mode="compare_candidate",
        )
    )

    overlap_count, overlap_ratio_baseline, overlap_ratio_candidate = _compute_detection_overlap(
        baseline=baseline_run,
        candidate=candidate_run,
        match_radius_m=float(payload.match_radius_m or 150.0),
    )
    baseline_summary = _summarize_detection_run(baseline_run)
    candidate_summary = _summarize_detection_run(candidate_run)
    conclusion = (
        f"基线后端 {baseline_run.backend}/{baseline_run.model} 产生 {baseline_summary['detection_count']} 个点位，"
        f"候选后端 {candidate_run.backend}/{candidate_run.model} 产生 {candidate_summary['detection_count']} 个点位，"
        f"在 {float(payload.match_radius_m or 150.0):.0f} 米阈值下重合 {overlap_count} 处。"
    )
    return DetectionCompareOut(
        baseline=baseline_summary,
        candidate=candidate_summary,
        overlap_count=overlap_count,
        overlap_ratio_baseline=overlap_ratio_baseline,
        overlap_ratio_candidate=overlap_ratio_candidate,
        match_radius_m=float(payload.match_radius_m or 150.0),
        conclusion=conclusion,
    )


async def _run_detection_for_task(
    *,
    task: Task,
    payload: DetectRequest,
    session: AsyncSession,
    force_backend: str | None = None,
) -> DetectRunOut:
    source_path = await _latest_tif_source_for_task(session, task.id)
    min_lon, min_lat, max_lon, max_lat = await _resolve_detection_bbox(
        session,
        task=task,
        min_lon=payload.min_lon,
        min_lat=payload.min_lat,
        max_lon=payload.max_lon,
        max_lat=payload.max_lat,
    )
    run = await run_detection(
        DetectionEngineRequest(
            task_id=task.id,
            source_path=source_path,
            min_lon=min_lon,
            min_lat=min_lat,
            max_lon=max_lon,
            max_lat=max_lat,
            count=(int(payload.count) if payload.count is not None else None),
            categories=list(payload.categories or []),
            backend=(force_backend or payload.backend),
            model=payload.model,
            prompt=payload.prompt,
            params=dict(payload.params or {}),
            mode="manual_api",
        )
    )
    created, dispatched = await _persist_detection_run(session, task=task, run=run, auto_dispatch=True)
    task.status = "succeeded"
    task.detail = (
        f"detection backend={run.backend} model={run.model} "
        f"created {len(created)} detections, dispatched {dispatched} patrol tasks"
    )
    await session.commit()
    for det in created:
        await session.refresh(det)
    return DetectRunOut(
        backend=run.backend,
        model=run.model,
        created_count=len(created),
        dispatched_count=dispatched,
        detail=task.detail or run.summary,
        detections=created,
    )


@app.post("/api/tasks/{task_id}/detect", response_model=DetectRunOut)
async def detect_task(
    task_id: int, payload: DetectRequest, session: AsyncSession = Depends(get_session)
) -> DetectRunOut:
    task = (await session.execute(select(Task).where(Task.id == task_id))).scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return await _run_detection_for_task(task=task, payload=payload, session=session)


@app.post("/api/tasks/{task_id}/mock-detect", response_model=list[DetectionOut])
async def mock_detect(
    task_id: int, payload: MockDetectRequest, session: AsyncSession = Depends(get_session)
) -> Sequence[DetectionResult]:
    task = (await session.execute(select(Task).where(Task.id == task_id))).scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")

    run = await _run_detection_for_task(
        task=task,
        payload=DetectRequest(
            backend="mock",
            model="mock-random-v1",
            count=payload.count,
            min_lon=payload.min_lon,
            min_lat=payload.min_lat,
            max_lon=payload.max_lon,
            max_lat=payload.max_lat,
        ),
        session=session,
        force_backend="mock",
    )
    return run.detections


@app.post("/api/tasks/{task_id}/agent-report", response_model=AgentReportOut)
async def agent_report(
    task_id: int,
    request: Request,
    payload: AgentReportIn | None = None,
    session: AsyncSession = Depends(get_session),
) -> AgentReportOut:
    task = (await session.execute(select(Task).where(Task.id == task_id))).scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")

    detections = list(
        (await session.execute(select(DetectionResult).where(DetectionResult.task_id == task_id))).scalars().all()
    )
    agent = Agent(max_steps=6)

    async def tool_task(_: dict) -> str:
        return json.dumps(
            {
                "id": task.id,
                "kind": task.kind,
                "status": task.status,
                "detail": task.detail,
                "title": task.title,
                "category": task.category,
                "division_code": task.division_code,
                "assigned_to": task.assigned_to,
                "lon": task.lon,
                "lat": task.lat,
            },
            ensure_ascii=False,
        )

    async def tool_detections(_: dict) -> str:
        data = [_serialize_detection_result(d) for d in detections if (d.review_status or "pending") != "rejected"]
        return json.dumps(data, ensure_ascii=False)

    async def tool_search_knowledge(args: dict) -> str:
        query = args.get("query") or args.get("question") or args.get("keyword") or args.get("value") or ""
        category = args.get("category")
        top_k = args.get("top_k") or args.get("limit") or get_settings().rag_top_k
        if not isinstance(query, str) or not query.strip():
            return json.dumps([], ensure_ascii=False)
        hits = await hybrid_search(session, query=query, top_k=int(top_k), category=category if isinstance(category, str) else None)
        return json.dumps([
            {
                "title": hit.title,
                "category": hit.category,
                "heading": hit.heading,
                "snippet": hit.snippet,
                "score": hit.score,
                "source_name": hit.source_name,
            }
            for hit in hits
        ], ensure_ascii=False)

    tools = [
        Tool(name="get_task", description="Get current task JSON.", handler=tool_task),
        Tool(name="get_detections", description="Get detections JSON for current task.", handler=tool_detections),
        Tool(name="search_knowledge", description="Search local RAG knowledge base. Input JSON: {query, category?, top_k?}. Returns grounded snippets from reservoir info, regulations, and platform rules.", handler=tool_search_knowledge),
    ]

    mgr = getattr(request.app.state, "mcp_manager", None)
    if isinstance(mgr, McpManager):
        tools.extend(mgr.to_agent_tools())

    task_dict = {"id": task.id, "kind": task.kind, "status": task.status, "detail": task.detail}
    det_dicts = [
        {
            "id": d.id,
            "task_id": d.task_id,
            "category": d.effective_category,
            "lon": d.effective_lon,
            "lat": d.effective_lat,
            "confidence": d.confidence,
            "image_path": d.image_path,
            "review_status": d.review_status or "pending",
        }
        for d in detections
        if (d.review_status or "pending") != "rejected"
    ]
    rag_query = " ".join(
        [
            task.title or "",
            task.category or "",
            "河湖巡检 整改建议 法规 制度 平台规则 水库信息",
            " ".join(sorted({str(d.get('category') or '') for d in det_dicts if d.get('category')})),
        ]
    ).strip()
    rag_hits = await hybrid_search(session, query=rag_query, top_k=min(5, int(get_settings().rag_top_k or 6)))
    rag_context = render_hits_context(rag_hits, max_chars=1600)
    report_options = payload or AgentReportIn()
    template_name = (report_options.template_name or "standard").strip().lower()

    if agent._llm_enabled():
        system_prompt = "你是水利监督执法领域的专业助手。请以正式、公文风、Markdown 结构化输出巡检报告。优先依据任务事实和本地知识库内容作答，不得编造法规条款。"
        if rag_context:
            system_prompt += "\n\n以下是本地知识库的初始召回结果，请优先参考；如信息不足，可继续调用 search_knowledge 工具补充：\n" + rag_context
        user_prompt = (
            f"为任务 task_id={task_id} 生成巡检报告。\n"
            "你可以调用工具获取 task/detections 数据，并检索本地知识库。\n"
            "报告至少包含：巡检摘要、违规点位统计、重点点位清单、责任人关联、整改建议、参考依据。\n"
            f"本次报告模板为 {template_name}。\n"
            "如果检测结果存在人工复核字段，请优先采用复核后的有效类别和坐标。"
        )
        try:
            content = await agent.run_react(system_prompt=system_prompt, user_prompt=user_prompt, tools=tools)
        except Exception as e:
            # Fallback to template report if LLM fails
            content = Agent.fallback_report(task=task_dict, detections=det_dicts)
    else:
        content = Agent.fallback_report(task=task_dict, detections=det_dicts)

    content = _apply_report_template(task=task, detections=detections, content=content, template_name=template_name)

    evidence_refs = _build_evidence_refs(detections=detections, rag_hits=rag_hits)
    evidence_markdown = _render_evidence_refs_markdown(evidence_refs)
    if evidence_markdown:
        content = content.rstrip() + "\n" + evidence_markdown

    audit_status, audit_score, audit_findings = _run_report_audit(
        task=task,
        detections=detections,
        content=content,
        evidence_refs=evidence_refs,
    )
    content = content.rstrip() + "\n" + _render_report_audit_markdown(audit_status, audit_score, audit_findings)
    highlighted_markdown = _highlight_report_citations(content, evidence_refs) if report_options.highlight_citations else None

    storage_root = _storage_root()
    reports_dir = storage_root / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)

    filename = f"task_{task_id}_{int(random.random() * 1_000_000)}.md"
    rel_path = f"reports/{filename}"
    abs_path = storage_root / rel_path
    abs_path.write_text(highlighted_markdown or content, encoding="utf-8")

    report = Report(
        task_id=task_id,
        status="succeeded",
        pdf_path=rel_path,
        audit_status=audit_status,
        audit_score=audit_score,
        audit_findings_json=json.dumps(audit_findings, ensure_ascii=False, default=str),
        evidence_refs_json=json.dumps(evidence_refs, ensure_ascii=False, default=str),
        template_name=template_name,
        highlighted_content_md=highlighted_markdown,
    )
    session.add(report)
    await session.commit()
    await session.refresh(report)

    return AgentReportOut(
        report_id=report.id,
        task_id=task_id,
        report_path=rel_path,
        report_url=f"/static/{rel_path}",
        content_markdown=content,
        highlighted_markdown=highlighted_markdown,
        template_name=template_name,
        audit_status=audit_status,
        audit_score=audit_score,
        audit_findings=audit_findings,
        evidence_refs=evidence_refs,
    )


# --------------- TifAsset endpoints ---------------


@app.post("/api/tasks/{task_id}/tif-assets", response_model=TifAssetOut)
async def upload_tif_asset(
    task_id: int,
    file: UploadFile = File(...),
    session: AsyncSession = Depends(get_session),
) -> TifAsset:
    task = (await session.execute(select(Task).where(Task.id == task_id))).scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")

    storage_root = _storage_root()
    tif_dir = storage_root / "tif_assets" / f"task_{task_id}"
    tif_dir.mkdir(parents=True, exist_ok=True)

    filename = file.filename or f"upload_{task_id}.tif"
    dest = tif_dir / filename
    data = await file.read()

    md5 = hashlib.md5(data).hexdigest()
    dest.write_bytes(data)

    rel_path = f"tif_assets/task_{task_id}/{filename}"
    asset = TifAsset(
        task_id=task_id,
        source=file.filename,
        local_path=rel_path,
        md5=md5,
    )
    session.add(asset)
    await session.commit()
    await session.refresh(asset)
    return asset


@app.get("/api/tasks/{task_id}/tif-assets", response_model=list[TifAssetOut])
async def list_tif_assets(
    task_id: int,
    session: AsyncSession = Depends(get_session),
) -> Sequence[TifAsset]:
    result = await session.execute(
        select(TifAsset).where(TifAsset.task_id == task_id).order_by(TifAsset.id.desc())
    )
    return list(result.scalars().all())


@app.delete("/api/tif-assets/{asset_id}")
async def delete_tif_asset(
    asset_id: int,
    session: AsyncSession = Depends(get_session),
) -> dict:
    asset = (await session.execute(select(TifAsset).where(TifAsset.id == asset_id))).scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail="TifAsset not found")

    storage_root = _storage_root()
    abs_path = storage_root / asset.local_path
    if abs_path.exists():
        abs_path.unlink()

    await session.delete(asset)
    await session.commit()
    return {"ok": True}


# --------------- Chief task endpoints ---------------


@app.get("/api/chief/tasks", response_model=list[TaskOut])
async def chief_list_tasks(
    user: User = Depends(require_chief),
    session: AsyncSession = Depends(get_session),
) -> Sequence[Task]:
    result = await session.execute(
        select(Task)
        .where(Task.assigned_to == user.id)
        .order_by(Task.id.desc())
        .limit(100)
    )
    return list(result.scalars().all())


@app.get("/api/chief/tasks/{task_id}", response_model=TaskOut)
async def chief_get_task(
    task_id: int,
    user: User = Depends(require_chief),
    session: AsyncSession = Depends(get_session),
) -> Task:
    task = (await session.execute(
        select(Task).where(Task.id == task_id, Task.assigned_to == user.id)
    )).scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@app.post("/api/chief/tasks/{task_id}/accept", response_model=TaskOut)
async def chief_accept_task(
    task_id: int,
    user: User = Depends(require_chief),
    session: AsyncSession = Depends(get_session),
) -> Task:
    task = (await session.execute(
        select(Task).where(Task.id == task_id, Task.assigned_to == user.id)
    )).scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.status != "pending":
        raise HTTPException(status_code=400, detail="Task is not pending")
    task.status = "accepted"
    await session.commit()
    await session.refresh(task)
    return task


@app.post("/api/chief/tasks/{task_id}/complete", response_model=TaskOut)
async def chief_complete_task(
    task_id: int,
    payload: ChiefTaskCompleteIn,
    user: User = Depends(require_chief),
    session: AsyncSession = Depends(get_session),
) -> Task:
    raise HTTPException(
        status_code=400,
        detail="请使用 /api/chief/tasks/{task_id}/complete-with-images 上传现场图片后完成任务",
    )


@app.get("/api/chief/divisions", response_model=list[AdministrativeDivisionOut])
async def chief_list_divisions(
    parent_code: str | None = None,
    limit: int = 200,
    user: User = Depends(require_chief),
    session: AsyncSession = Depends(get_session),
) -> Sequence[AdministrativeDivision]:
    limit = max(1, min(2000, int(limit)))
    scope = (user.division_code or "").strip()
    if not scope:
        return []

    pc = (parent_code or "").strip() or scope
    if not pc.startswith(scope):
        raise HTTPException(status_code=403, detail="Out of scope")

    stmt = (
        select(AdministrativeDivision)
        .where(AdministrativeDivision.parent_code == pc)
        .order_by(AdministrativeDivision.code.asc())
        .limit(limit)
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


@app.post("/api/chief/tasks/{task_id}/delegate", response_model=TaskOut)
async def chief_delegate_task(
    task_id: int,
    payload: ChiefDelegateTaskIn,
    user: User = Depends(require_chief),
    session: AsyncSession = Depends(get_session),
) -> Task:
    task = (
        await session.execute(select(Task).where(Task.id == task_id, Task.assigned_to == user.id))
    ).scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.status == "done":
        raise HTTPException(status_code=400, detail="Task is already done")

    if int(getattr(user, "chief_level", 0) or 0) >= 5:
        raise HTTPException(status_code=403, detail="lowest level chief cannot delegate")

    code = (payload.division_code or "").strip()
    if not code:
        raise HTTPException(status_code=400, detail="division_code required")

    scope = (user.division_code or "").strip()
    if not scope or not code.startswith(scope):
        raise HTTPException(status_code=403, detail="Out of scope")

    div = (
        (await session.execute(select(AdministrativeDivision).where(AdministrativeDivision.code == code))).scalar_one_or_none()
    )
    if div is None:
        raise HTTPException(status_code=404, detail="Division not found")
    if int(div.level) != 5:
        raise HTTPException(status_code=400, detail="Only village-level division is allowed")

    target = (
        (await session.execute(
            select(User)
            .where(User.role == "chief", User.division_code == code)
            .order_by(User.id.asc())
            .limit(1)
        )).scalars().first()
    )
    if target is None:
        raise HTTPException(status_code=404, detail="Target chief not found")

    task.assigned_to = target.id
    task.status = "pending"
    await session.flush()

    session.add(
        Notification(
            user_id=target.id,
            type="task",
            title="新巡河任务（委派）",
            content=task.title or "上级委派了一个巡河任务，请尽快核实并处理。",
            task_id=task.id,
        )
    )

    await session.commit()
    await session.refresh(task)
    return task


# --------------- Notification endpoints ---------------


@app.get("/api/chief/notifications", response_model=list[NotificationOut])
async def chief_list_notifications(
    user: User = Depends(require_chief),
    session: AsyncSession = Depends(get_session),
) -> Sequence[Notification]:
    result = await session.execute(
        select(Notification)
        .where(Notification.user_id == user.id)
        .order_by(Notification.id.desc())
        .limit(200)
    )
    return list(result.scalars().all())


@app.post("/api/chief/notifications/{notification_id}/read", response_model=NotificationOut)
async def chief_read_notification(
    notification_id: int,
    user: User = Depends(require_chief),
    session: AsyncSession = Depends(get_session),
) -> Notification:
    notif = (await session.execute(
        select(Notification).where(Notification.id == notification_id, Notification.user_id == user.id)
    )).scalar_one_or_none()
    if notif is None:
        raise HTTPException(status_code=404, detail="Notification not found")
    notif.read = True
    await session.commit()
    await session.refresh(notif)
    return notif


@app.post("/api/chief/notifications/read-all")
async def chief_read_all_notifications(
    user: User = Depends(require_chief),
    session: AsyncSession = Depends(get_session),
) -> dict:
    result = await session.execute(
        select(Notification).where(Notification.user_id == user.id, Notification.read == False)
    )
    for notif in result.scalars().all():
        notif.read = True
    await session.commit()
    return {"ok": True}


@app.delete("/api/chief/notifications")
async def chief_clear_notifications(
    user: User = Depends(require_chief),
    session: AsyncSession = Depends(get_session),
) -> dict:
    result = await session.execute(select(Notification).where(Notification.user_id == user.id))
    for notif in result.scalars().all():
        await session.delete(notif)
    await session.commit()
    return {"ok": True}


# --------------- Admin: dispatch task to chief ---------------


@app.post("/api/admin/dispatch-task", response_model=TaskOut)
async def admin_dispatch_task(
    payload: TaskCreate,
    _admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> Task:
    assigned_to = payload.assigned_to
    division_code = (payload.division_code or "").strip() or None

    # If division_code is not provided, try reverse geocoding from lon/lat.
    if division_code is None and payload.lon is not None and payload.lat is not None:
        div = await _resolve_division_by_lonlat(session=session, lon=float(payload.lon), lat=float(payload.lat))
        if div is not None:
            division_code = div.code

    async def _auto_pick_chief_by_division(code: str) -> int | None:
        q = (
            (await session.execute(
                select(User)
                .where(User.role == "chief", User.division_code == code)
                .order_by(User.id.asc())
                .limit(1)
            )).scalars().first()
        )
        if q is not None:
            return q.id

        # climb up the division tree until we find an assigned chief
        cur = (
            (await session.execute(
                select(AdministrativeDivision).where(AdministrativeDivision.code == code)
            )).scalar_one_or_none()
        )
        while cur is not None and cur.parent_code:
            parent_code = cur.parent_code
            q = (
                (await session.execute(
                    select(User)
                    .where(User.role == "chief", User.division_code == parent_code)
                    .order_by(User.id.asc())
                    .limit(1)
                )).scalars().first()
            )
            if q is not None:
                return q.id
            cur = (
                (await session.execute(
                    select(AdministrativeDivision).where(AdministrativeDivision.code == parent_code)
                )).scalar_one_or_none()
            )
        return None

    if assigned_to is None and division_code is not None:
        assigned_to = await _auto_pick_chief_by_division(division_code)

    task = Task(
        kind=payload.kind or "patrol",
        status="pending",
        title=payload.title,
        category=payload.category,
        division_code=division_code,
        lon=payload.lon,
        lat=payload.lat,
        assigned_to=assigned_to,
    )
    session.add(task)
    await session.flush()

    if assigned_to:
        notif = Notification(
            user_id=assigned_to,
            type="task",
            title="新巡河任务",
            content=payload.title or "系统检测到疑似'四乱'，已生成巡河任务，请尽快核实并处理。",
            task_id=task.id,
        )
        session.add(notif)

    await session.commit()
    await session.refresh(task)
    return task
