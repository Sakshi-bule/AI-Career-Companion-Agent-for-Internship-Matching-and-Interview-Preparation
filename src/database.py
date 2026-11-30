import json
import sqlite3
from pathlib import Path
from src.schemas import CandidateProfile


class ProfileDatabase:
    def __init__(self, db_path: str = "data/career_companion.db") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_table()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_table(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS candidate_profiles (
                    candidate_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    email TEXT DEFAULT '',
                    preferred_role TEXT DEFAULT '',
                    preferred_location TEXT DEFAULT '',
                    resume_filename TEXT DEFAULT '',
                    raw_resume_text TEXT DEFAULT '',
                    skills_json TEXT DEFAULT '[]',
                    education_json TEXT DEFAULT '[]',
                    experience_json TEXT DEFAULT '[]',
                    projects_json TEXT DEFAULT '[]'
                )
                """
            )

    def save_profile(self, profile: CandidateProfile) -> CandidateProfile:
        data = profile.model_dump()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO candidate_profiles (
                    candidate_id, name, email, preferred_role, preferred_location,
                    resume_filename, raw_resume_text,
                    skills_json, education_json, experience_json, projects_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(candidate_id) DO UPDATE SET
                    name = excluded.name,
                    email = excluded.email,
                    preferred_role = excluded.preferred_role,
                    preferred_location = excluded.preferred_location,
                    resume_filename = excluded.resume_filename,
                    raw_resume_text = excluded.raw_resume_text,
                    skills_json = excluded.skills_json,
                    education_json = excluded.education_json,
                    experience_json = excluded.experience_json,
                    projects_json = excluded.projects_json
                """,
                (
                    data["candidate_id"],
                    data["name"],
                    data["email"],
                    data["preferred_role"],
                    data["preferred_location"],
                    data["resume_filename"],
                    data["raw_resume_text"],
                    json.dumps(data["skills"]),
                    json.dumps(data["education"]),
                    json.dumps(data["experience"]),
                    json.dumps(data["projects"]),
                ),
            )
        return profile

    def get_profile(self, candidate_id: str) -> CandidateProfile | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM candidate_profiles WHERE candidate_id = ?",
                (candidate_id,),
            ).fetchone()
        if not row:
            return None
        return self._row_to_profile(row)

    def list_profiles(self) -> list[CandidateProfile]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM candidate_profiles ORDER BY rowid DESC"
            ).fetchall()
        return [self._row_to_profile(row) for row in rows]

    def _row_to_profile(self, row: sqlite3.Row) -> CandidateProfile:
        return CandidateProfile(
            candidate_id=row["candidate_id"],
            name=row["name"],
            email=row["email"],
            preferred_role=row["preferred_role"],
            preferred_location=row["preferred_location"],
            resume_filename=row["resume_filename"],
            raw_resume_text=row["raw_resume_text"],
            skills=json.loads(row["skills_json"] or "[]"),
            education=json.loads(row["education_json"] or "[]"),
            experience=json.loads(row["experience_json"] or "[]"),
            projects=json.loads(row["projects_json"] or "[]"),
        )