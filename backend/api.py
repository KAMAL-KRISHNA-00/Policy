"""HTTP routes for the PolicyClash API."""
import json
import shutil
import uuid
from pathlib import Path
from threading import Thread

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from backend.conflicts import find_conflicts
from backend.extract import extract_folder
from backend.ingest import ingest_folder
from backend.retrieval import Answer, answer
from backend.rules import Resolution, RuleCheck, check_rules, import_rule_from_url, resolve
from backend.store import get_collection
from backend.agent import AgentAnswer, ask_agent
from backend.tools import PENDING_ACTIONS
from backend.config import RUNTIME_DIR

router = APIRouter()
DOC_DIR = RUNTIME_DIR / "docs"
MAX_UPLOAD = 20 * 1024 * 1024
JOBS: dict[str, dict] = {}
PENDING_RULES: dict[str, dict] = {}


class Health(BaseModel):
    status: str

class Document(BaseModel):
    source: str
    doc_type: str
    doc_title: str
    pages: int

class AskRequest(BaseModel):
    question: str
    doc_types: list[str] | None = None

class AnalyzeResponse(BaseModel):
    job_id: str
    status: str

class JobStatus(BaseModel):
    job_id: str
    status: str
    result: dict | None = None
    error: str | None = None

class ConflictListItem(BaseModel):
    id: str
    type: str
    severity: str
    source_a: str
    page_a: int
    source_b: str
    page_b: int
    explanation: str

class ConflictDetail(BaseModel):
    conflict: dict
    rule_check: RuleCheck
    resolution: Resolution

class RuleImportRequest(BaseModel):
    url: str
    doc_type: str

class RulePreview(BaseModel):
    preview_id: str
    preview: str
    source_url: str

class RuleConfirm(BaseModel):
    preview_id: str

class RuleImportResult(BaseModel):
    approved: bool
    source_url: str
    chunks_added: int = 0

class AgentRequest(BaseModel):
    question: str

class PendingAction(BaseModel):
    id: str
    task: str
    due: str
    status: str

class ActionResult(BaseModel):
    id: str
    status: str


def _safe_source(source: str) -> str:
    path = Path(source)
    if path.is_absolute() or ".." in path.parts or "/" in source or "\\" in source:
        raise HTTPException(400, "Invalid source name")
    return path.name


@router.get("/health", response_model=Health)
def health():
    return Health(status="ok")


@router.post("/upload", response_model=Document)
async def upload(file: UploadFile = File(...), doc_type: str = Form(...)):
    if not file.filename or Path(file.filename).suffix.lower() != ".pdf":
        raise HTTPException(400, "Only .pdf files are accepted")
    data = await file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "PDF exceeds 20 MB limit")
    if not data.startswith(b"%PDF"):
        raise HTTPException(400, "File content is not a PDF")
    DOC_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = f"{uuid.uuid4().hex}.pdf"
    path = DOC_DIR / safe_name
    path.write_bytes(data)
    try:
        from pypdf import PdfReader
        pages = len(PdfReader(str(path)).pages)
        ingest_folder(DOC_DIR, doc_type=doc_type)
    except Exception as exc:
        path.unlink(missing_ok=True)
        raise HTTPException(400, f"Could not ingest PDF: {type(exc).__name__}") from None
    return Document(source=safe_name, doc_type=doc_type, doc_title=safe_name, pages=pages)


@router.get("/documents", response_model=list[Document])
def documents():
    rows = get_collection("documents").get(include=["metadatas"])["metadatas"] or []
    unique = {row["source"]: row for row in rows if row.get("source")}
    return [Document(source=Path(s).name, doc_type=m.get("doc_type", ""),
                     doc_title=m.get("doc_title", Path(s).name), pages=0)
            for s, m in unique.items()]


@router.delete("/documents/{source:path}")
def delete_document(source: str):
    source = _safe_source(source)
    collection = get_collection("documents")
    found = collection.get(where={"source": source}, include=[])["ids"]
    if not found:
        raise HTTPException(404, "Document not found")
    collection.delete(ids=found)
    (DOC_DIR / source).unlink(missing_ok=True)
    return {"deleted": True, "source": source}


@router.post("/ask", response_model=Answer)
def ask_endpoint(request: AskRequest):
    result = answer(request.question, doc_types=request.doc_types)
    result.citations = [citation.model_copy(update={"file": Path(citation.file).name})
                        for citation in result.citations]
    return result


def _run_analysis(job_id: str, folder: str):
    JOBS[job_id]["status"] = "running"
    try:
        extract_folder(folder)
        clauses = []
        cache = Path(folder) / "clauses.jsonl"
        for line in cache.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            clauses.extend(row.get("clauses", []))
        conflicts = find_conflicts([__import__("backend.schemas", fromlist=["Clause"]).Clause.model_validate(c) for c in clauses])
        (RUNTIME_DIR / "conflicts.json").write_text(json.dumps(conflicts, indent=2), encoding="utf-8")
        JOBS[job_id].update(status="completed", result={"conflicts": len(conflicts)})
    except Exception as exc:
        JOBS[job_id].update(status="failed", error=type(exc).__name__)


@router.post("/analyze", response_model=AnalyzeResponse, status_code=202)
def analyze(background: BackgroundTasks):
    job_id = uuid.uuid4().hex
    JOBS[job_id] = {"status": "queued", "result": None, "error": None}
    background.add_task(_run_analysis, job_id, str(DOC_DIR))
    return AnalyzeResponse(job_id=job_id, status="queued")


def _conflict_rows():
    path = RUNTIME_DIR / "conflicts.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


@router.get("/jobs/{job_id}", response_model=JobStatus)
def job_status(job_id: str):
    if job_id not in JOBS:
        raise HTTPException(404, "Job not found")
    return {"job_id": job_id, **JOBS[job_id]}


@router.get("/conflicts", response_model=list[ConflictListItem])
def list_conflicts(severity: str | None = None, type: str | None = None):
    rows = _conflict_rows()
    rows = [r for r in rows if (not severity or r.get("severity") == severity)
            and (not type or r.get("type") == type)]
    return [{"id": str(i), **row} for i, row in enumerate(rows, 1)]


@router.get("/conflicts/{conflict_id}", response_model=ConflictDetail)
def conflict_detail(conflict_id: str):
    row = next((r for i, r in enumerate(_conflict_rows(), 1) if str(i) == conflict_id), None)
    if row is None:
        raise HTTPException(404, "Conflict not found")
    clauses = {}
    cache = DOC_DIR / "clauses.jsonl"
    if cache.exists():
        for line in cache.read_text(encoding="utf-8").splitlines():
            clauses.update({item.get("clause_id"): item for item in json.loads(line).get("clauses", [])})
    a = clauses.get(row.get("clause_a_id"), {})
    b = clauses.get(row.get("clause_b_id"), {})
    safe_row = {**row, "source_a": Path(row.get("source_a", a.get("source", ""))).name,
                "source_b": Path(row.get("source_b", b.get("source", ""))).name,
                "quote_a": a.get("quote", ""), "quote_b": b.get("quote", "")}
    return {"conflict": safe_row, "rule_check": check_rules(row),
            "resolution": resolve(__import__("backend.conflicts", fromlist=["Conflict"]).Conflict.model_validate(row))}


@router.post("/rules/import-url", response_model=RulePreview)
def preview_rule(request: RuleImportRequest):
    result = import_rule_from_url(request.url, request.doc_type, approve=False)
    preview_id = uuid.uuid4().hex
    PENDING_RULES[preview_id] = request.model_dump()
    return RulePreview(preview_id=preview_id, preview=result["preview"], source_url=request.url)


@router.post("/rules/import-url/confirm", response_model=RuleImportResult)
def confirm_rule(request: RuleConfirm):
    pending = PENDING_RULES.pop(request.preview_id, None)
    if not pending:
        raise HTTPException(404, "Preview not found or already confirmed")
    return import_rule_from_url(pending["url"], pending["doc_type"], approve=True)


@router.post("/agent", response_model=AgentAnswer)
def agent_endpoint(request: AgentRequest):
    try:
        return ask_agent(request.question)
    except Exception as exc:
        raise HTTPException(502, f"Agent request failed: {type(exc).__name__}") from None


@router.get("/actions/pending", response_model=list[PendingAction])
def pending_actions():
    return list(PENDING_ACTIONS.values())


@router.post("/actions/{action_id}/approve", response_model=ActionResult)
def approve_action(action_id: str):
    action = PENDING_ACTIONS.pop(action_id, None)
    if not action:
        raise HTTPException(404, "Pending action not found")
    path = RUNTIME_DIR / "actions.json"
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    action["status"] = "approved"
    saved.append(action)
    path.write_text(json.dumps(saved, indent=2), encoding="utf-8")
    return ActionResult(id=action_id, status="approved")


@router.post("/actions/{action_id}/reject", response_model=ActionResult)
def reject_action(action_id: str):
    action = PENDING_ACTIONS.pop(action_id, None)
    if not action:
        raise HTTPException(404, "Pending action not found")
    return ActionResult(id=action_id, status="rejected")
