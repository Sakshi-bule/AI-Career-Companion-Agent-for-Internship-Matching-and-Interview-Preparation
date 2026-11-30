import uuid
from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from src.database import ProfileDatabase
from src.extractor import extract_resume_fields
from src.matching_agent import JobResumeMatcher
from src.parser import extract_text_from_bytes
from src.rag_pipeline import InternshipRAG
from src.schemas import CandidateProfile

app = FastAPI(title="AI Career Companion Agent")
templates = Jinja2Templates(directory="templates")

db = ProfileDatabase(db_path="data/career_companion.db")
rag = InternshipRAG(persist_dir="data/chroma_db")
try:
    jobs = rag.load_jobs("data/internships.json")
    rag.index_jobs(jobs)
except Exception:
    jobs = []
matcher = JobResumeMatcher(rag)


def _infer_target_role(skills: list[str], projects: list[dict]) -> str:
    joined = " ".join(
        skills
        + [
            f"{p.get('title', '')} {p.get('description', '')}"
            for p in projects
            if isinstance(p, dict)
        ]
    ).lower()
    if any(k in joined for k in ["rag", "llm", "vector", "embedding", "langchain", "agent"]):
        return "AI / LLM & RAG Intern"
    if any(k in joined for k in ["opencv", "mobilenet", "cnn", "vision", "image"]):
        return "Computer Vision & ML Intern"
    if any(k in joined for k in ["lightgbm", "xgboost", "scikit", "pandas", "tensorflow", "pytorch"]):
        return "Data Science / ML Intern"
    if "sql" in joined:
        return "Data Analytics Intern"
    return "Software / AI Intern"


def _infer_preferred_location(raw_text: str) -> str:
    lower = raw_text.lower()
    cities = [
        city
        for city in ["pune", "mumbai", "bengaluru", "bangalore", "hyderabad", "chennai", "delhi", "remote"]
        if city in lower
    ]
    if cities:
        formatted = [c.title() if c != "remote" else "Remote" for c in dict.fromkeys(cities)]
        return " / ".join(formatted[:2])
    return "Remote / Hybrid"


def _get_active_profile(candidate_id: str | None = None) -> CandidateProfile | None:
    if not candidate_id:
        return None
    try:
        return db.get_profile(candidate_id)
    except Exception:
        return None


def _safe_list_profiles() -> list[CandidateProfile]:
    try:
        return db.list_profiles()
    except Exception:
        return []


def _render_dashboard(
    request: Request,
    active_tab: str = "overview",
    candidate_id: str | None = None,
    matches: list | None = None,
    status_message: str = "",
    error_message: str = "",
):
    profile = _get_active_profile(candidate_id)
    profiles = _safe_list_profiles()
    safe_matches = matches or []
    scores = [
        int(getattr(m, "match_score", 0) or 0)
        for m in safe_matches
    ]
    avg_score = round(sum(scores) / len(scores)) if scores else 0
    top_score = max(scores, default=0)

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "active_tab": active_tab,
            "profile": profile,
            "profiles": profiles,
            "total_jobs": len(jobs),
            "matches": safe_matches,
            "top_score": top_score,
            "avg_score": avg_score,
            "status_message": status_message,
            "error_message": error_message,
        },
    )


@app.get("/", response_class=HTMLResponse)
async def home(request: Request, tab: str = "overview", candidate_id: str | None = None):
    try:
        return _render_dashboard(request=request, active_tab=tab, candidate_id=candidate_id)
    except Exception as exc:
        return HTMLResponse(f"<h2>Render Error</h2><pre>{exc}</pre>", status_code=500)


@app.post("/upload-resume", response_class=HTMLResponse)
async def upload_resume(
    request: Request,
    resume_file: UploadFile = File(...),
):
    try:
        file_bytes = await resume_file.read()
        raw_text = extract_text_from_bytes(file_bytes, resume_file.filename or "resume.txt")
        extracted = extract_resume_fields(raw_text)

        inferred_role = _infer_target_role(extracted.get("skills", []), extracted.get("projects", []))
        inferred_location = _infer_preferred_location(raw_text)

        new_profile = CandidateProfile(
            candidate_id=str(uuid.uuid4())[:8],
            name=extracted.get("name") or "Candidate Profile",
            email=extracted.get("email") or "",
            preferred_role=inferred_role,
            preferred_location=inferred_location,
            resume_filename=resume_file.filename or "uploaded_resume",
            raw_resume_text=raw_text,
            skills=extracted.get("skills") or [],
            education=extracted.get("education") or [],
            experience=extracted.get("experience") or [],
            projects=extracted.get("projects") or [],
        )
        db.save_profile(new_profile)

        if not jobs:
            loaded = rag.load_jobs("data/internships.json")
            jobs.extend(loaded)
            rag.index_jobs(loaded)

        matches = matcher.match_profile(new_profile, top_k=5)

        return _render_dashboard(
            request=request,
            active_tab="matches",
            candidate_id=new_profile.candidate_id,
            matches=matches,
            status_message=f"Profile built for {new_profile.name} — auto-detected role '{inferred_role}' ({inferred_location}) and ranked {len(matches)} matches.",
        )
    except Exception as exc:
        return _render_dashboard(
            request=request,
            active_tab="overview",
            error_message=f"Upload/analysis error: {exc}",
        )


@app.post("/run-matching", response_class=HTMLResponse)
async def run_matching(
    request: Request,
    candidate_id: str = Form(...),
    top_k: int = Form(5),
):
    profile = db.get_profile(candidate_id)
    if not profile:
        return _render_dashboard(
            request=request,
            active_tab="overview",
            error_message="No candidate profile found. Upload a resume first.",
        )

    try:
        if not jobs:
            loaded = rag.load_jobs("data/internships.json")
            jobs.extend(loaded)
            rag.index_jobs(loaded)
        matches = matcher.match_profile(profile, top_k=max(1, min(top_k, 10)))
        return _render_dashboard(
            request=request,
            active_tab="matches",
            candidate_id=profile.candidate_id,
            matches=matches,
            status_message=f"Updated internship rankings for {profile.name} based on {len(profile.skills)} skills and {len(profile.projects)} projects.",
        )
    except Exception as exc:
        return _render_dashboard(
            request=request,
            active_tab="overview",
            candidate_id=profile.candidate_id,
            error_message=f"Matching error: {exc}",
        )