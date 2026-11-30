import json
from pathlib import Path
import chromadb
from src.schemas import CandidateProfile, InternshipPosting


class InternshipRAG:
    def __init__(
        self,
        persist_dir: str = "data/chroma_db",
        collection_name: str = "internship_postings",
    ) -> None:
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=str(self.persist_dir))
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )
        self._jobs_by_id: dict[str, InternshipPosting] = {}

    def load_jobs(self, json_path: str | Path = "data/internships.json") -> list[InternshipPosting]:
        path = Path(json_path)
        if not path.exists():
            raise FileNotFoundError(f"Internship dataset not found: {path}")

        raw_items = json.loads(path.read_text(encoding="utf-8"))
        seen_ids: set[str] = set()
        jobs: list[InternshipPosting] = []

        for item in raw_items:
            posting = InternshipPosting(**item)
            if posting.job_id in seen_ids:
                continue
            seen_ids.add(posting.job_id)
            jobs.append(posting)
            self._jobs_by_id[posting.job_id] = posting

        return jobs

    def _job_to_chunks(self, job: InternshipPosting) -> list[tuple[str, str, dict]]:
        overview_text = (
            f"Role: {job.job_title} at {job.company} ({job.location}). "
            f"Description: {job.description} "
            f"Responsibilities: {'; '.join(job.responsibilities)}"
        ).strip()

        requirements_text = (
            f"Role: {job.job_title}. "
            f"Required Skills: {', '.join(job.required_skills)}. "
            f"Preferred Skills: {', '.join(job.preferred_skills)}. "
            f"Qualifications: {'; '.join(job.qualifications)}. "
            f"Experience: {job.experience_required}. "
            f"Education: {job.education_required}."
        ).strip()

        return [
            (
                f"{job.job_id}__overview",
                overview_text,
                {"job_id": job.job_id, "chunk_type": "overview"},
            ),
            (
                f"{job.job_id}__requirements",
                requirements_text,
                {"job_id": job.job_id, "chunk_type": "requirements"},
            ),
        ]

    def index_jobs(self, jobs: list[InternshipPosting]) -> int:
        if not jobs:
            return 0

        ids: list[str] = []
        documents: list[str] = []
        metadatas: list[dict] = []

        for job in jobs:
            self._jobs_by_id[job.job_id] = job
            for chunk_id, text, meta in self._job_to_chunks(job):
                ids.append(chunk_id)
                documents.append(text)
                metadatas.append(meta)

        self.collection.upsert(ids=ids, documents=documents, metadatas=metadatas)
        return len(jobs)

    def build_profile_query(self, profile: CandidateProfile) -> str:
        project_titles = [p.title for p in profile.projects]
        project_tech = [tech for p in profile.projects for tech in p.tech_stack]
        all_skills = list(dict.fromkeys(profile.skills + project_tech))

        parts = [
            f"Preferred role: {profile.preferred_role}" if profile.preferred_role else "",
            f"Preferred location: {profile.preferred_location}" if profile.preferred_location else "",
            f"Skills: {', '.join(all_skills)}" if all_skills else "",
            f"Projects: {', '.join(project_titles)}" if project_titles else "",
        ]
        return ". ".join(part for part in parts if part)

    def search(self, query: str, top_k: int = 5) -> list[tuple[InternshipPosting, float]]:
        total_chunks = self.collection.count()
        if total_chunks == 0 or not query.strip():
            return []

        n_results = min(max(top_k * 2, 4), total_chunks)
        results = self.collection.query(query_texts=[query], n_results=n_results)

        metadatas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]

        best_similarity_by_job: dict[str, float] = {}
        for meta, dist in zip(metadatas, distances):
            job_id = meta.get("job_id")
            if not job_id or job_id not in self._jobs_by_id:
                continue
            similarity = round(max(0.0, 1.0 - float(dist)), 4)
            if job_id not in best_similarity_by_job or similarity > best_similarity_by_job[job_id]:
                best_similarity_by_job[job_id] = similarity

        ranked = sorted(
            best_similarity_by_job.items(),
            key=lambda item: item[1],
            reverse=True,
        )[:top_k]

        return [(self._jobs_by_id[job_id], sim) for job_id, sim in ranked]

    def retrieve_for_profile(
        self, profile: CandidateProfile, top_k: int = 5
    ) -> list[tuple[InternshipPosting, float]]:
        query = self.build_profile_query(profile)
        return self.search(query=query, top_k=top_k)