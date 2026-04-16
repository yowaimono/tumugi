from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
SERVER_DIR = ROOT / "server"
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from app.auth import hash_password  # noqa: E402
from app.config import get_settings  # noqa: E402


DEMO_ADMIN = "fbn_admin"
DEMO_CHIEF = "方柏霓"
DEMO_PASSWORD = "fbn123456"
DEMO_TASK_PREFIX = "【演示】"
DEMO_DOC_PREFIX = "【演示知识库】"
DEMO_CHAT_TITLE = "演示巡河问答"


@dataclass
class DemoUser:
    username: str
    role: str
    division_code: str | None
    chief_level: int | None
    avatar_name: str


def now_str(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def ensure_file(rel_path: str, content: str, *, binary: bool = False) -> str:
    root = Path(get_settings().resolved_storage_root)
    abs_path = root / rel_path
    abs_path.parent.mkdir(parents=True, exist_ok=True)
    if binary:
        abs_path.write_bytes(content.encode("utf-8"))
    else:
        abs_path.write_text(content, encoding="utf-8")
    return rel_path


def ensure_demo_asset_files() -> dict[str, str]:
    files: dict[str, str] = {}
    files["avatar_chief"] = ensure_file(
        "avatars/demo/fang-baini.svg",
        """<svg xmlns="http://www.w3.org/2000/svg" width="160" height="160">
<rect width="160" height="160" rx="24" fill="#d8f3dc"/>
<circle cx="80" cy="56" r="28" fill="#2d6a4f"/>
<path d="M34 134c9-25 29-38 46-38s37 13 46 38" fill="#40916c"/>
<text x="80" y="150" text-anchor="middle" font-size="18" fill="#1b4332">方柏霓</text>
</svg>""",
    )
    files["avatar_admin"] = ensure_file(
        "avatars/demo/fbn-admin.svg",
        """<svg xmlns="http://www.w3.org/2000/svg" width="160" height="160">
<rect width="160" height="160" rx="24" fill="#e0f2fe"/>
<circle cx="80" cy="56" r="28" fill="#0369a1"/>
<path d="M34 134c9-25 29-38 46-38s37 13 46 38" fill="#0284c7"/>
<text x="80" y="150" text-anchor="middle" font-size="18" fill="#0f172a">Admin</text>
</svg>""",
    )
    for index in range(1, 4):
        files[f"completion_{index}"] = ensure_file(
            f"completions/demo/rectification_{index}.txt",
            f"现场整改照片占位 #{index}\n时间：2026-04-07\n说明：保洁队已清运堆放物并设置警示牌。",
        )
    for index in range(1, 4):
        files[f"detection_{index}"] = ensure_file(
            f"detections/demo/demo_detection_{index}.json",
            json.dumps(
                {
                    "scene": "河道岸线巡检",
                    "evidence_no": index,
                    "camera": "无人机倾斜摄影",
                    "remark": "演示检测证据",
                },
                ensure_ascii=False,
                indent=2,
            ),
        )
    files["tif"] = ensure_file(
        "tif_assets/demo/demo_scan_area.tif.txt",
        "演示 TIFF 资源占位文件，用于管理端展示遥感源文件挂载关系。",
    )
    files["notice"] = ensure_file(
        "notifications/demo/flood_notice.txt",
        "受连续强降雨影响，请各级河长加强漫滩点位巡查频次。",
    )
    return files


def fetchone_id(cur: sqlite3.Cursor, sql: str, params: tuple) -> int | None:
    row = cur.execute(sql, params).fetchone()
    return int(row[0]) if row else None


def ensure_user(cur: sqlite3.Cursor, user: DemoUser, avatar_path: str) -> int:
    user_id = fetchone_id(cur, "select id from users where username = ?", (user.username,))
    payload = (
        hash_password(DEMO_PASSWORD),
        user.role,
        avatar_path,
        user.division_code,
        user.chief_level,
        now_str(datetime.utcnow()),
        user.username,
    )
    if user_id is None:
        cur.execute(
            """
            insert into users (username, password_hash, role, avatar_path, division_code, chief_level, created_at)
            values (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user.username,
                hash_password(DEMO_PASSWORD),
                user.role,
                avatar_path,
                user.division_code,
                user.chief_level,
                now_str(datetime.utcnow()),
            ),
        )
        return int(cur.lastrowid)
    cur.execute(
        """
        update users
        set password_hash=?, role=?, avatar_path=?, division_code=?, chief_level=?
        where username=?
        """,
        payload[:-1] + (payload[-1],),
    )
    return user_id


def cleanup_demo_rows(cur: sqlite3.Cursor) -> None:
    task_ids = [row[0] for row in cur.execute("select id from tasks where title like ?", (f"{DEMO_TASK_PREFIX}%",)).fetchall()]
    if task_ids:
        marks = ",".join("?" for _ in task_ids)
        cur.execute(f"delete from reports where task_id in ({marks})", task_ids)
        cur.execute(f"delete from detection_results where task_id in ({marks})", task_ids)
        cur.execute(f"delete from tif_assets where task_id in ({marks})", task_ids)
        cur.execute(f"delete from notifications where task_id in ({marks})", task_ids)
        cur.execute(f"delete from tasks where id in ({marks})", task_ids)

    doc_ids = [row[0] for row in cur.execute("select id from rag_documents where title like ?", (f"{DEMO_DOC_PREFIX}%",)).fetchall()]
    if doc_ids:
        marks = ",".join("?" for _ in doc_ids)
        cur.execute(f"delete from rag_chunks where document_id in ({marks})", doc_ids)
        cur.execute(f"delete from rag_documents where id in ({marks})", doc_ids)

    session_ids = [row[0] for row in cur.execute("select id from ai_chat_sessions where title = ?", (DEMO_CHAT_TITLE,)).fetchall()]
    if session_ids:
        marks = ",".join("?" for _ in session_ids)
        cur.execute(f"delete from ai_chat_messages where session_id in ({marks})", session_ids)
        cur.execute(f"delete from ai_chat_sessions where id in ({marks})", session_ids)

    demo_user_ids = [row[0] for row in cur.execute("select id from users where username in (?, ?)", (DEMO_ADMIN, DEMO_CHIEF)).fetchall()]
    if demo_user_ids:
        marks = ",".join("?" for _ in demo_user_ids)
        cur.execute(f"delete from feedbacks where user_id in ({marks})", demo_user_ids)
        cur.execute(f"delete from notifications where user_id in ({marks}) and task_id is null", demo_user_ids)


def create_task(
    cur: sqlite3.Cursor,
    *,
    title: str,
    kind: str,
    status: str,
    category: str,
    division_code: str | None,
    lon: float | None,
    lat: float | None,
    assigned_to: int | None,
    detail: str | None,
    created_at: datetime,
    updated_at: datetime,
    deadline_at: datetime | None = None,
    remind_count: int = 0,
    last_reminded_at: datetime | None = None,
    feedback: str | None = None,
    completion_images: list[str] | None = None,
    patrol_started_at: datetime | None = None,
    patrol_start_lon: float | None = None,
    patrol_start_lat: float | None = None,
    patrol_ended_at: datetime | None = None,
    patrol_end_lon: float | None = None,
    patrol_end_lat: float | None = None,
    patrol_reached: int | None = None,
    patrol_end_reason: str | None = None,
    patrol_end_distance_m: float | None = None,
    patrol_track: list[dict] | None = None,
) -> int:
    cur.execute(
        """
        insert into tasks (
            kind, status, detail, created_at, updated_at, title, category, division_code, lon, lat,
            feedback, completion_images_json, assigned_to, deadline_at, last_reminded_at, remind_count,
            patrol_started_at, patrol_start_lon, patrol_start_lat, patrol_ended_at, patrol_end_lon, patrol_end_lat,
            patrol_reached, patrol_end_reason, patrol_end_distance_m, patrol_track_json
        ) values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            kind,
            status,
            detail,
            now_str(created_at),
            now_str(updated_at),
            title,
            category,
            division_code,
            lon,
            lat,
            feedback,
            json.dumps(completion_images or [], ensure_ascii=False) if completion_images else None,
            assigned_to,
            now_str(deadline_at) if deadline_at else None,
            now_str(last_reminded_at) if last_reminded_at else None,
            remind_count,
            now_str(patrol_started_at) if patrol_started_at else None,
            patrol_start_lon,
            patrol_start_lat,
            now_str(patrol_ended_at) if patrol_ended_at else None,
            patrol_end_lon,
            patrol_end_lat,
            patrol_reached,
            patrol_end_reason,
            patrol_end_distance_m,
            json.dumps(patrol_track or [], ensure_ascii=False) if patrol_track else None,
        ),
    )
    return int(cur.lastrowid)


def seed_demo_data() -> dict[str, str]:
    assets = ensure_demo_asset_files()
    db_path = Path(get_settings().resolved_db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cleanup_demo_rows(cur)

    admin_id = ensure_user(
        cur,
        DemoUser(DEMO_ADMIN, "admin", "360722", None, "fbn-admin.svg"),
        assets["avatar_admin"],
    )
    chief_id = ensure_user(
        cur,
        DemoUser(DEMO_CHIEF, "chief", "360722101", 4, "fang-baini.svg"),
        assets["avatar_chief"],
    )

    now = datetime.utcnow()

    scan_pending_id = create_task(
        cur,
        title=f"{DEMO_TASK_PREFIX}遥感疑似乱堆治理",
        kind="scan",
        status="succeeded",
        category="乱堆",
        division_code="360722101",
        lon=114.91231,
        lat=25.20218,
        assigned_to=None,
        detail="多模态巡检已完成，待人工复核并生成正式整改报告。",
        created_at=now - timedelta(days=3, hours=6),
        updated_at=now - timedelta(hours=7),
    )

    patrol_pending_id = create_task(
        cur,
        title=f"{DEMO_TASK_PREFIX}河岸堆放物现场核查",
        kind="patrol",
        status="pending",
        category="乱堆",
        division_code="360722101",
        lon=114.91302,
        lat=25.20166,
        assigned_to=chief_id,
        detail="请方柏霓现场核查堆放物是否占压行洪通道，并上传整改前照片。",
        created_at=now - timedelta(hours=22),
        updated_at=now - timedelta(hours=3),
        deadline_at=now + timedelta(hours=6),
        remind_count=1,
        last_reminded_at=now - timedelta(hours=2),
    )

    patrol_done_id = create_task(
        cur,
        title=f"{DEMO_TASK_PREFIX}排口整治复查",
        kind="patrol",
        status="done",
        category="排污",
        division_code="360722101",
        lon=114.91026,
        lat=25.20311,
        assigned_to=chief_id,
        detail="已完成复查，整改完成率高，建议归档。",
        created_at=now - timedelta(days=2, hours=4),
        updated_at=now - timedelta(days=1, hours=6),
        deadline_at=now - timedelta(days=1, hours=12),
        feedback="现场复查确认非法排口已封堵，周边垃圾已清运。",
        completion_images=[assets["completion_1"], assets["completion_2"], assets["completion_3"]],
        patrol_started_at=now - timedelta(days=1, hours=10),
        patrol_start_lon=114.91011,
        patrol_start_lat=25.20300,
        patrol_ended_at=now - timedelta(days=1, hours=9, minutes=12),
        patrol_end_lon=114.91023,
        patrol_end_lat=25.20308,
        patrol_reached=1,
        patrol_end_reason="正常完成",
        patrol_end_distance_m=18.6,
        patrol_track=[
            {"lon": 114.91011, "lat": 25.20300, "ts": now_str(now - timedelta(days=1, hours=10))},
            {"lon": 114.91018, "lat": 25.20305, "ts": now_str(now - timedelta(days=1, hours=9, minutes=34))},
            {"lon": 114.91023, "lat": 25.20308, "ts": now_str(now - timedelta(days=1, hours=9, minutes=12))},
        ],
    )

    accepted_id = create_task(
        cur,
        title=f"{DEMO_TASK_PREFIX}防汛值守巡查",
        kind="patrol",
        status="accepted",
        category="防汛",
        division_code="360722101",
        lon=114.91510,
        lat=25.20590,
        assigned_to=chief_id,
        detail="已接单，等待开始巡查。",
        created_at=now - timedelta(hours=9),
        updated_at=now - timedelta(hours=8, minutes=10),
        deadline_at=now + timedelta(hours=18),
    )

    failed_scan_id = create_task(
        cur,
        title=f"{DEMO_TASK_PREFIX}疑似乱建补扫任务",
        kind="scan",
        status="failed",
        category="乱建",
        division_code="360722101",
        lon=114.91880,
        lat=25.20640,
        assigned_to=None,
        detail="第三方模型服务超时，需重新发起补扫。",
        created_at=now - timedelta(days=1, hours=7),
        updated_at=now - timedelta(days=1, hours=6),
    )

    cur.execute(
        """
        insert into tif_assets (task_id, source, local_path, md5, created_at)
        values (?, ?, ?, ?, ?)
        """,
        (
            scan_pending_id,
            "demo_scan_area.tif",
            assets["tif"],
            "demo-md5-001",
            now_str(now - timedelta(days=3, hours=5)),
        ),
    )

    detections = [
        {
            "task_id": scan_pending_id,
            "category": "乱堆",
            "lon": 114.91240,
            "lat": 25.20211,
            "confidence": 0.91,
            "backend": "multimodal_llm",
            "model": "gemini-2.5-flash",
            "meta": {"source": "无人机航拍", "risk_level": "high"},
            "review_status": "corrected",
            "review_comment": "结合现场照片，坐标微调并确认类别为乱堆。",
            "reviewed_by": admin_id,
            "reviewed_at": now - timedelta(hours=5),
            "reviewed_category": "乱堆",
            "reviewed_lon": 114.91231,
            "reviewed_lat": 25.20218,
            "image_path": assets["detection_1"],
            "created_at": now - timedelta(days=3, hours=5),
        },
        {
            "task_id": scan_pending_id,
            "category": "乱建",
            "lon": 114.91288,
            "lat": 25.20155,
            "confidence": 0.83,
            "backend": "http_model",
            "model": "river-vision-v3",
            "meta": {"source": "岸线补拍", "risk_level": "medium"},
            "review_status": "pending",
            "review_comment": None,
            "reviewed_by": None,
            "reviewed_at": None,
            "reviewed_category": None,
            "reviewed_lon": None,
            "reviewed_lat": None,
            "image_path": assets["detection_2"],
            "created_at": now - timedelta(days=3, hours=4, minutes=40),
        },
        {
            "task_id": scan_pending_id,
            "category": "乱采",
            "lon": 114.91375,
            "lat": 25.20304,
            "confidence": 0.67,
            "backend": "mock",
            "model": "mock-random-v1",
            "meta": {"source": "历史缓存", "risk_level": "low"},
            "review_status": "rejected",
            "review_comment": "经人工核实为正常砂石堆场，不纳入整改。",
            "reviewed_by": admin_id,
            "reviewed_at": now - timedelta(hours=4, minutes=30),
            "reviewed_category": None,
            "reviewed_lon": None,
            "reviewed_lat": None,
            "image_path": assets["detection_3"],
            "created_at": now - timedelta(days=3, hours=4, minutes=10),
        },
    ]

    for item in detections:
        cur.execute(
            """
            insert into detection_results (
                task_id, category, lon, lat, confidence, detector_backend, detector_model, detector_meta_json,
                review_status, review_comment, reviewed_by, reviewed_at, reviewed_category, reviewed_lon, reviewed_lat,
                image_path, created_at
            ) values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item["task_id"],
                item["category"],
                item["lon"],
                item["lat"],
                item["confidence"],
                item["backend"],
                item["model"],
                json.dumps(item["meta"], ensure_ascii=False),
                item["review_status"],
                item["review_comment"],
                item["reviewed_by"],
                now_str(item["reviewed_at"]) if item["reviewed_at"] else None,
                item["reviewed_category"],
                item["reviewed_lon"],
                item["reviewed_lat"],
                item["image_path"],
                now_str(item["created_at"]),
            ),
        )

    evidence_refs = [
        {
            "ref_id": "det-demo-1",
            "kind": "detection",
            "title": "堆放物疑似侵占岸线",
            "summary": "复核后确认位于大塘埠镇圩堤外侧，需尽快清运。",
            "source": "multimodal_llm/gemini-2.5-flash",
            "url": f"/static/{assets['detection_1']}",
            "score": 0.91,
        },
        {
            "ref_id": "rag-demo-1",
            "kind": "knowledge",
            "title": "江西省河道管理条例摘录",
            "summary": "河道管理范围内不得堆放妨碍行洪的物料，发现后应责令限期清理。",
            "source": "法规条文库",
            "url": None,
            "score": 0.88,
        },
    ]
    report_body = """# 标准巡检报告：大塘埠镇岸线治理

## 巡检摘要 [引det-demo-1]
本次对信丰县大塘埠镇重点岸线开展巡检，发现 2 处需关注疑似问题，其中 1 处经人工复核确认为乱堆。

## 重点点位 [引det-demo-1]
- 点位 A：位于圩堤外侧，存在建筑垃圾和砂石混合堆放。
- 点位 B：待现场复核是否为临时施工材料。

## 整改建议 [引rag-demo-1]
- 由方柏霓牵头组织保洁和属地村委会在 24 小时内完成清运。
- 复核完成后更新整改前后照片，形成销号闭环。

## 参考依据 [引rag-demo-1]
- 江西省河道管理条例
"""
    cur.execute(
        """
        insert into reports (
            task_id, status, pdf_path, audit_status, audit_score, audit_findings_json, evidence_refs_json,
            template_name, highlighted_content_md, created_at
        ) values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            scan_pending_id,
            "succeeded",
            "reports/demo_governance_report.md",
            "pass",
            94,
            json.dumps(
                [
                    {"code": "sections", "level": "pass", "message": "关键章节完整。", "suggestion": "保持模板结构稳定。"},
                    {"code": "evidence", "level": "pass", "message": "证据链完整。", "suggestion": "后续补充整改后对比图。"},
                ],
                ensure_ascii=False,
            ),
            json.dumps(evidence_refs, ensure_ascii=False),
            "standard",
            report_body,
            now_str(now - timedelta(hours=3)),
        ),
    )
    ensure_file("reports/demo_governance_report.md", report_body)

    notifications = [
        (chief_id, "task", f"{DEMO_TASK_PREFIX}新巡河任务", "请尽快处理岸线堆放物核查任务。", patrol_pending_id, False),
        (chief_id, "task_reminder", f"{DEMO_TASK_PREFIX}任务催办", "任务即将到期，请在今日 18:00 前上传现场核查结果。", patrol_pending_id, False),
        (chief_id, "broadcast", f"{DEMO_TASK_PREFIX}防汛提醒", "预计今晚有强降雨，请关注低洼河段巡查。", None, False),
        (admin_id, "report", f"{DEMO_TASK_PREFIX}报告待签发", "大塘埠镇岸线治理报告已生成，请审核后签发。", scan_pending_id, False),
    ]
    for user_id, notif_type, title, content, task_id, read_flag in notifications:
        cur.execute(
            """
            insert into notifications (user_id, type, title, content, images_json, task_id, read, created_at)
            values (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                notif_type,
                title,
                content,
                json.dumps([assets["notice"]], ensure_ascii=False) if notif_type == "broadcast" else None,
                task_id,
                1 if read_flag else 0,
                now_str(now - timedelta(hours=6)),
            ),
        )

    cur.execute(
        """
        insert into feedbacks (user_id, content, images_json, created_at)
        values (?, ?, ?, ?)
        """,
        (
            chief_id,
            "大塘埠镇圩堤外侧夜间照明不足，建议在巡查重点路段增设警示灯。",
            json.dumps([assets["completion_1"]], ensure_ascii=False),
            now_str(now - timedelta(days=1, hours=2)),
        ),
    )

    cur.execute(
        """
        insert into ai_chat_sessions (user_id, title, created_at, updated_at)
        values (?, ?, ?, ?)
        """,
        (
            chief_id,
            DEMO_CHAT_TITLE,
            now_str(now - timedelta(hours=12)),
            now_str(now - timedelta(hours=11, minutes=20)),
        ),
    )
    session_id = int(cur.lastrowid)
    for role, content, delta in [
        ("user", "帮我总结一下大塘埠镇当前待办巡河任务。", timedelta(hours=12)),
        ("assistant", "当前共有 2 个待办任务，其中 1 个临近截止，请优先核查岸线堆放物点位。", timedelta(hours=11, minutes=50)),
        ("user", "生成一个适合上报的整改说明提纲。", timedelta(hours=11, minutes=30)),
        ("assistant", "可按问题概述、责任分工、整改措施、时限安排、复核结论五部分组织。", timedelta(hours=11, minutes=20)),
    ]:
        cur.execute(
            """
            insert into ai_chat_messages (session_id, role, content, created_at)
            values (?, ?, ?, ?)
            """,
            (session_id, role, content, now_str(now - delta)),
        )

    rag_docs = [
        (
            f"{DEMO_DOC_PREFIX}河道管理条例要点",
            "法规",
            "江西省河道管理条例（整理版）",
            "rag/demo_regulation.md",
            ["法规", "河道", "清障"],
            [
                "河道管理范围内不得堆放、倾倒妨碍行洪的物料，发现后应立即制止并责令限期清理。",
                "对拒不整改的，由属地水行政主管部门依法组织清障并追究责任。",
            ],
        ),
        (
            f"{DEMO_DOC_PREFIX}信丰县大塘埠镇重点河段台账",
            "台账",
            "大塘埠镇河段基础信息",
            "rag/demo_river_ledger.md",
            ["台账", "大塘埠镇", "巡查"],
            [
                "大塘埠镇重点巡查河段包含圩堤外侧、村道桥涵及低洼漫滩点，汛期应提高巡查频次。",
                "万星村委会附近河段曾出现堆放物侵占岸线情况，应纳入重点复查清单。",
            ],
        ),
    ]
    for title, category, source_name, file_path, tags, chunks in rag_docs:
        doc_content = "\n\n".join(chunks)
        ensure_file(file_path, doc_content)
        cur.execute(
            """
            insert into rag_documents (
                title, category, source_name, file_path, file_ext, tags_json, status,
                content_hash, text_length, chunk_count, error_message, created_at, updated_at
            ) values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                title,
                category,
                source_name,
                file_path,
                ".md",
                json.dumps(tags, ensure_ascii=False),
                "ready",
                f"demo-{abs(hash(title))}",
                len(doc_content),
                len(chunks),
                None,
                now_str(now - timedelta(days=2)),
                now_str(now - timedelta(days=1)),
            ),
        )
        doc_id = int(cur.lastrowid)
        for index, chunk in enumerate(chunks):
            cur.execute(
                """
                insert into rag_chunks (
                    document_id, chunk_index, heading, content, content_length, embedding_model, embedding_dim, embedding_blob, created_at
                ) values (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    doc_id,
                    index,
                    f"要点 {index + 1}",
                    chunk,
                    len(chunk),
                    "demo-embedding",
                    8,
                    None,
                    now_str(now - timedelta(days=2)),
                ),
            )

    conn.commit()
    conn.close()
    return {
        "admin_username": DEMO_ADMIN,
        "chief_username": DEMO_CHIEF,
        "password": DEMO_PASSWORD,
        "chief_task_title": f"{DEMO_TASK_PREFIX}河岸堆放物现场核查",
        "scan_task_title": f"{DEMO_TASK_PREFIX}遥感疑似乱堆治理",
    }


if __name__ == "__main__":
    result = seed_demo_data()
    print(json.dumps(result, ensure_ascii=False, indent=2))
