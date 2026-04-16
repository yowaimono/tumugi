from datetime import datetime
import json
 
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, LargeBinary, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class Item(Base):
    __tablename__ = "items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(50), nullable=False, default="scan")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending")
    detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    title: Mapped[str | None] = mapped_column(String(300), nullable=True)
    category: Mapped[str | None] = mapped_column(String(50), nullable=True)
    division_code: Mapped[str | None] = mapped_column(String(12), nullable=True, index=True)
    lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    completion_images_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    assigned_to: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    last_reminded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    remind_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    patrol_started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    patrol_start_lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    patrol_start_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    patrol_ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    patrol_end_lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    patrol_end_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    patrol_reached: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    patrol_end_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    patrol_end_distance_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    patrol_track_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    tif_assets: Mapped[list["TifAsset"]] = relationship(back_populates="task")
    detections: Mapped[list["DetectionResult"]] = relationship(back_populates="task")
    reports: Mapped[list["Report"]] = relationship(back_populates="task")
    notifications: Mapped[list["Notification"]] = relationship(back_populates="task")

    @property
    def completion_images(self) -> list[str]:
        if not self.completion_images_json:
            return []
        try:
            arr = json.loads(self.completion_images_json)
        except Exception:
            return []
        if not isinstance(arr, list):
            return []
        out: list[str] = []
        for p in arr:
            if isinstance(p, str) and p:
                out.append(f"/static/{p.lstrip('/')}" )
        return out

    @property
    def patrol_track(self) -> list[dict]:
        if not self.patrol_track_json:
            return []
        try:
            arr = json.loads(self.patrol_track_json)
        except Exception:
            return []
        if not isinstance(arr, list):
            return []
        out: list[dict] = []
        for x in arr:
            if isinstance(x, dict):
                out.append(x)
        return out

    @property
    def overdue_state(self) -> str:
        if self.status in {"done", "succeeded"}:
            return "completed"
        if self.deadline_at is None:
            return "unset"
        if self.deadline_at < datetime.utcnow():
            return "overdue"
        return "normal"


class AiChatSession(Base):
    __tablename__ = "ai_chat_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False, default="新会话")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    messages: Mapped[list["AiChatMessage"]] = relationship(back_populates="session")


class AiChatMessage(Base):
    __tablename__ = "ai_chat_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("ai_chat_sessions.id"), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)

    session: Mapped[AiChatSession] = relationship(back_populates="messages")


class Feedback(Base):
    __tablename__ = "feedbacks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    images_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)

    @property
    def images(self) -> list[str]:
        if not self.images_json:
            return []
        try:
            arr = json.loads(self.images_json)
        except Exception:
            return []
        if not isinstance(arr, list):
            return []
        out: list[str] = []
        for p in arr:
            if isinstance(p, str) and p:
                out.append(f"/static/{p.lstrip('/')}" )
        return out


class TifAsset(Base):
    __tablename__ = "tif_assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id"), nullable=False, index=True)
    source: Mapped[str | None] = mapped_column(Text, nullable=True)
    local_path: Mapped[str] = mapped_column(Text, nullable=False)
    md5: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)

    task: Mapped[Task] = relationship(back_populates="tif_assets")


class AdministrativeDivision(Base):
    __tablename__ = "administrative_divisions"

    code: Mapped[str] = mapped_column(String(12), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    level: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    parent_code: Mapped[str | None] = mapped_column(String(12), nullable=True, index=True)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(50), nullable=False, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="chief", index=True)
    avatar_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    division_code: Mapped[str | None] = mapped_column(String(12), nullable=True, index=True)
    chief_level: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)

    @property
    def avatar_url(self) -> str | None:
        if not self.avatar_path:
            return None
        p = (self.avatar_path or "").strip()
        if not p:
            return None
        return f"/static/{p.lstrip('/')}"


class DetectionResult(Base):
    __tablename__ = "detection_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id"), nullable=False, index=True)

    category: Mapped[str] = mapped_column(String(50), nullable=False)
    lon: Mapped[float] = mapped_column(Float, nullable=False)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    detector_backend: Mapped[str | None] = mapped_column(String(60), nullable=True, index=True)
    detector_model: Mapped[str | None] = mapped_column(String(200), nullable=True)
    detector_meta_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    review_status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending", index=True)
    review_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    reviewed_category: Mapped[str | None] = mapped_column(String(50), nullable=True)
    reviewed_lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    reviewed_lat: Mapped[float | None] = mapped_column(Float, nullable=True)

    image_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)

    task: Mapped[Task] = relationship(back_populates="detections")

    @property
    def detector_meta(self) -> dict:
        if not self.detector_meta_json:
            return {}
        try:
            value = json.loads(self.detector_meta_json)
        except Exception:
            return {}
        return value if isinstance(value, dict) else {}

    @property
    def effective_category(self) -> str:
        if self.review_status == "rejected":
            return self.category
        value = (self.reviewed_category or "").strip()
        return value or self.category

    @property
    def effective_lon(self) -> float:
        if self.review_status == "rejected":
            return float(self.lon)
        return float(self.reviewed_lon) if self.reviewed_lon is not None else float(self.lon)

    @property
    def effective_lat(self) -> float:
        if self.review_status == "rejected":
            return float(self.lat)
        return float(self.reviewed_lat) if self.reviewed_lat is not None else float(self.lat)


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending")
    pdf_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    audit_status: Mapped[str | None] = mapped_column(String(30), nullable=True, index=True)
    audit_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    audit_findings_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_refs_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    template_name: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    highlighted_content_md: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)

    task: Mapped[Task] = relationship(back_populates="reports")

    @property
    def audit_findings(self) -> list[dict]:
        if not self.audit_findings_json:
            return []
        try:
            value = json.loads(self.audit_findings_json)
        except Exception:
            return []
        if not isinstance(value, list):
            return []
        return [item for item in value if isinstance(item, dict)]

    @property
    def evidence_refs(self) -> list[dict]:
        if not self.evidence_refs_json:
            return []
        try:
            value = json.loads(self.evidence_refs_json)
        except Exception:
            return []
        if not isinstance(value, list):
            return []
        return [item for item in value if isinstance(item, dict)]

    @property
    def highlighted_content(self) -> str | None:
        value = (self.highlighted_content_md or "").strip()
        return value or None


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    type: Mapped[str] = mapped_column(String(30), nullable=False, default="task")
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    images_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    task_id: Mapped[int | None] = mapped_column(ForeignKey("tasks.id"), nullable=True, index=True)
    read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)

    task: Mapped[Task | None] = relationship(back_populates="notifications")

    @property
    def images(self) -> list[str]:
        if not self.images_json:
            return []
        try:
            arr = json.loads(self.images_json)
        except Exception:
            return []
        if not isinstance(arr, list):
            return []
        out: list[str] = []
        for p in arr:
            if isinstance(p, str) and p:
                out.append(f"/static/{p.lstrip('/')}" )
        return out


class RagDocument(Base):
    __tablename__ = "rag_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    category: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    source_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    file_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    file_ext: Mapped[str | None] = mapped_column(String(20), nullable=True)
    tags_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="ready", index=True)
    content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    text_length: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    chunk_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    chunks: Mapped[list["RagChunk"]] = relationship(back_populates="document")

    @property
    def tags(self) -> list[str]:
        if not self.tags_json:
            return []
        try:
            arr = json.loads(self.tags_json)
        except Exception:
            return []
        if not isinstance(arr, list):
            return []
        out: list[str] = []
        for item in arr:
            if isinstance(item, str):
                value = item.strip()
                if value:
                    out.append(value)
        return out


class RagChunk(Base):
    __tablename__ = "rag_chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("rag_documents.id"), nullable=False, index=True)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    heading: Mapped[str | None] = mapped_column(String(300), nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_length: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    embedding_model: Mapped[str | None] = mapped_column(String(200), nullable=True)
    embedding_dim: Mapped[int | None] = mapped_column(Integer, nullable=True)
    embedding_blob: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)

    document: Mapped[RagDocument] = relationship(back_populates="chunks")
