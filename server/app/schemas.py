from datetime import datetime
from typing import Any

from pydantic import BaseModel


class ItemCreate(BaseModel):
    title: str


class ItemOut(BaseModel):
    id: int
    title: str

    model_config = {"from_attributes": True}


class AdministrativeDivisionOut(BaseModel):
    code: str
    name: str
    level: int
    parent_code: str | None = None

    model_config = {"from_attributes": True}


class LoginIn(BaseModel):
    username: str
    password: str


class RegisterIn(BaseModel):
    username: str
    password: str
    role: str | None = None


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    id: int
    username: str
    role: str
    division_code: str | None = None
    chief_level: int | None = None
    avatar_url: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class BootstrapAdminIn(BaseModel):
    username: str
    password: str


class AdminCreateChiefIn(BaseModel):
    username: str
    password: str
    division_code: str | None = None
    chief_level: int | None = None


class AdminCreateChiefOut(BaseModel):
    user: UserOut


class AdminChiefAccountOut(BaseModel):
    id: int
    username: str
    division_code: str | None = None
    chief_level: int | None = None
    division_name: str | None = None
    created_at: datetime


class AdminChiefsPageOut(BaseModel):
    items: list[AdminChiefAccountOut]
    total: int
    page: int
    page_size: int


class AdminResetPasswordIn(BaseModel):
    password: str


class AdminAssignChiefDivisionIn(BaseModel):
    division_code: str | None = None
    chief_level: int | None = None


class TaskCreate(BaseModel):
    kind: str = "scan"
    title: str | None = None
    category: str | None = None
    division_code: str | None = None
    lon: float | None = None
    lat: float | None = None
    assigned_to: int | None = None
    deadline_at: datetime | None = None


class TaskOut(BaseModel):
    id: int
    kind: str
    status: str
    detail: str | None
    title: str | None = None
    category: str | None = None
    division_code: str | None = None
    lon: float | None = None
    lat: float | None = None
    feedback: str | None = None
    completion_images: list[str] = []
    assigned_to: int | None = None
    deadline_at: datetime | None = None
    last_reminded_at: datetime | None = None
    remind_count: int = 0
    overdue_state: str | None = None
    patrol_started_at: datetime | None = None
    patrol_start_lon: float | None = None
    patrol_start_lat: float | None = None
    patrol_ended_at: datetime | None = None
    patrol_end_lon: float | None = None
    patrol_end_lat: float | None = None
    patrol_reached: bool | None = None
    patrol_end_reason: str | None = None
    patrol_end_distance_m: float | None = None
    patrol_track: list[dict] = []
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ChiefTaskAcceptOut(BaseModel):
    id: int
    status: str

    model_config = {"from_attributes": True}


class ChiefTaskCompleteIn(BaseModel):
    feedback: str = ""


class ChiefPatrolStartIn(BaseModel):
    lon: float
    lat: float


class ChiefPatrolEndIn(BaseModel):
    lon: float
    lat: float
    reason: str | None = None
    track: list[dict] = []


class ChiefDelegateTaskIn(BaseModel):
    division_code: str


class TifAssetOut(BaseModel):
    id: int
    task_id: int
    source: str | None
    local_path: str
    md5: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class NotificationOut(BaseModel):
    id: int
    user_id: int
    type: str
    title: str
    content: str
    images: list[str] = []
    task_id: int | None
    read: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class DetectionOut(BaseModel):
    id: int
    task_id: int
    category: str
    lon: float
    lat: float
    confidence: float | None
    detector_backend: str | None = None
    detector_model: str | None = None
    detector_meta: dict[str, Any] = {}
    review_status: str = "pending"
    review_comment: str | None = None
    reviewed_by: int | None = None
    reviewed_at: datetime | None = None
    reviewed_category: str | None = None
    reviewed_lon: float | None = None
    reviewed_lat: float | None = None
    effective_category: str | None = None
    effective_lon: float | None = None
    effective_lat: float | None = None
    image_path: str | None

    model_config = {"from_attributes": True}


class MockDetectRequest(BaseModel):
    count: int = 5
    min_lon: float = 110.0
    min_lat: float = 20.0
    max_lon: float = 120.0
    max_lat: float = 30.0


class DetectRequest(BaseModel):
    backend: str | None = None
    model: str | None = None
    count: int | None = None
    min_lon: float | None = None
    min_lat: float | None = None
    max_lon: float | None = None
    max_lat: float | None = None
    categories: list[str] | None = None
    prompt: str | None = None
    params: dict[str, Any] = {}


class DetectRunOut(BaseModel):
    backend: str
    model: str
    created_count: int
    dispatched_count: int
    detail: str
    detections: list[DetectionOut]


class DetectionReviewIn(BaseModel):
    review_status: str
    review_comment: str | None = None
    reviewed_category: str | None = None
    reviewed_lon: float | None = None
    reviewed_lat: float | None = None


class AdminTaskUpdateIn(BaseModel):
    deadline_at: datetime | None = None
    status: str | None = None
    assigned_to: int | None = None


class AdminTaskRemindIn(BaseModel):
    content: str | None = None


class AdminTaskAnalyticsOut(BaseModel):
    total_tasks: int
    overdue_tasks: int
    due_soon_tasks: int
    completed_today: int
    completion_rate: float
    avg_turnaround_hours: float | None = None
    status_counts: dict[str, int] = {}
    kind_counts: dict[str, int] = {}
    review_counts: dict[str, int] = {}
    report_template_counts: dict[str, int] = {}
    overdue_items: list[dict[str, Any]] = []
    pending_review_items: list[dict[str, Any]] = []
    reminder_items: list[dict[str, Any]] = []


class DetectionPreviewOut(BaseModel):
    category: str
    lon: float
    lat: float
    confidence: float | None = None
    detector_backend: str | None = None
    detector_model: str | None = None


class DetectionCompareRequest(BaseModel):
    baseline_backend: str
    baseline_model: str | None = None
    baseline_params: dict[str, Any] = {}
    candidate_backend: str
    candidate_model: str | None = None
    candidate_params: dict[str, Any] = {}
    count: int | None = 5
    min_lon: float | None = None
    min_lat: float | None = None
    max_lon: float | None = None
    max_lat: float | None = None
    categories: list[str] | None = None
    prompt: str | None = None
    match_radius_m: float = 150.0


class DetectionCompareRunOut(BaseModel):
    backend: str
    model: str
    detection_count: int
    avg_confidence: float | None = None
    category_counts: dict[str, int] = {}
    sample_detections: list[DetectionPreviewOut] = []


class DetectionCompareOut(BaseModel):
    baseline: DetectionCompareRunOut
    candidate: DetectionCompareRunOut
    overlap_count: int
    overlap_ratio_baseline: float
    overlap_ratio_candidate: float
    match_radius_m: float
    conclusion: str


class DetectionBackendOut(BaseModel):
    name: str
    title: str
    description: str


class DetectionModelInspectIn(BaseModel):
    model_path: str


class DetectionModelInspectOut(BaseModel):
    model_path: str
    file_name: str
    file_size: int
    task: str | None = None
    nc: int | None = None
    names: dict[int, str] = {}
    custom_symbols: list[str] = []


class NotificationDetailOut(BaseModel):
    notification: NotificationOut
    task: TaskOut | None = None


class AgentReportOut(BaseModel):
    report_id: int
    task_id: int
    report_path: str
    report_url: str
    content_markdown: str
    highlighted_markdown: str | None = None
    template_name: str | None = None
    audit_status: str | None = None
    audit_score: int | None = None
    audit_findings: list[dict[str, Any]] = []
    evidence_refs: list[dict[str, Any]] = []


class AgentReportIn(BaseModel):
    template_name: str = "standard"
    highlight_citations: bool = True


class SettingsOut(BaseModel):
    llm_base_url: str
    llm_model: str
    llm_api_key_set: bool
    mcp_servers_json: str
    detection_backend: str
    detection_model: str
    detection_params_json: str
    rag_embedding_model: str
    rag_top_k: int


class SettingsUpdate(BaseModel):
    llm_base_url: str | None = None
    llm_model: str | None = None
    llm_api_key: str | None = None
    mcp_servers_json: str | None = None
    detection_backend: str | None = None
    detection_model: str | None = None
    detection_params_json: str | None = None
    rag_embedding_model: str | None = None
    rag_top_k: int | None = None


class SettingsSaveOut(BaseModel):
    settings: SettingsOut
    mcp_reloaded: bool
    mcp_error: str | None = None


class SandboxInitOut(BaseModel):
    task_id: int
    entry: str
    entry_url: str


class SandboxFilesOut(BaseModel):
    src: list[str]
    build: list[str]


class SandboxReadOut(BaseModel):
    path: str
    content: str


class SandboxWriteIn(BaseModel):
    content: str


class SandboxWriteOut(BaseModel):
    path: str


class SandboxRenderIn(BaseModel):
    entry: str | None = None


class SandboxRenderOut(BaseModel):
    entry: str
    output: str
    output_url: str


class SandboxExportPdfIn(BaseModel):
    entry: str | None = None


class SandboxExportPdfOut(BaseModel):
    entry: str
    html_output: str
    pdf_output: str
    pdf_url: str


class UnreadCountOut(BaseModel):
    count: int


class FeedbackOut(BaseModel):
    id: int
    user_id: int
    content: str
    images: list[str] = []
    created_at: datetime

    model_config = {"from_attributes": True}


class AdminFeedbackOut(BaseModel):
    id: int
    user_id: int
    username: str
    content: str
    images: list[str] = []
    created_at: datetime


class AiChatSessionOut(BaseModel):
    id: int
    title: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AiChatMessageOut(BaseModel):
    id: int
    role: str
    content: str
    created_at: datetime

    model_config = {"from_attributes": True}


class RagDocumentOut(BaseModel):
    id: int
    title: str
    category: str | None = None
    source_name: str | None = None
    file_path: str | None = None
    file_ext: str | None = None
    tags: list[str] = []
    status: str
    text_length: int
    chunk_count: int
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class RagDocumentsPageOut(BaseModel):
    items: list[RagDocumentOut]
    total: int
    page: int
    page_size: int


class RagStatsOut(BaseModel):
    document_count: int
    ready_count: int
    chunk_count: int
    embedding_backend: str
    embedding_model: str
    top_k: int


class RagSearchIn(BaseModel):
    query: str
    top_k: int = 6
    category: str | None = None


class RagSearchHitOut(BaseModel):
    chunk_id: int
    document_id: int
    title: str
    category: str | None = None
    tags: list[str] = []
    source_name: str | None = None
    heading: str | None = None
    chunk_index: int
    score: float
    dense_score: float
    sparse_score: float
    snippet: str
