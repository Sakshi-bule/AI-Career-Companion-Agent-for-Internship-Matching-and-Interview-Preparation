import json
from src.extractor import DEFAULT_MODEL, get_groq_client
from src.rag_pipeline import InternshipRAG
from src.schemas import CandidateProfile, InternshipMatch, InternshipPosting


class JobResumeMatcher:
    def __init__(self, rag: InternshipRAG, model: str = DEFAULT_MODEL) -> None:
        self.rag = rag
        self.model = model

    def _candidate_skill_set(self, profile: CandidateProfile) -> dict[str, str]:
        project_tech = [tech for p in profile.projects for tech in p.tech_stack]
        combined = profile.skills + project_tech
        return {s.strip().lower(): s.strip() for s in combined if s.strip()}

    def _skill_comparison(
        self, profile: CandidateProfile, job: InternshipPosting
    ) -> tuple[list[str], list[str], int]:
        cand_map = self._candidate_skill_set(profile)
        all_job_skills = list(dict.fromkeys(job.required_skills + job.preferred_skills))

        matched: list[str] = []
        missing: list[str] = []
        for skill in all_job_skills:
            if skill.strip().lower() in cand_map:
                matched.append(skill)
            else:
                missing.append(skill)

        req_total = max(len(job.required_skills), 1)
        req_matched = sum(
            1 for s in job.required_skills if s.strip().lower() in cand_map
        )
        pref_total = max(len(job.preferred_skills), 1)
        pref_matched = sum(
            1 for s in job.preferred_skills if s.strip().lower() in cand_map
        )

        baseline = int(round((req_matched / req_total) * 75 + (pref_matched / pref_total) * 25))
        return matched, missing, max(0, min(100, baseline))

    def _score_single_job(
        self,
        profile: CandidateProfile,
        job: InternshipPosting,
        semantic_similarity: float,
    ) -> tuple[int, list[str], list[str], str]:
        matched, missing, fallback_score = self._skill_comparison(profile, job)

        try:
            client = get_groq_client()
            system_prompt = (
                "You are an objective internship matching evaluator. Compare the candidate profile "
                "against the internship posting and return ONLY valid JSON with keys:\n"
                '{"match_score": int (0-100), "reasoning": "2-3 concise sentences citing concrete skills, projects, and any missing skills."}\n'
                "Base the score on required skills, preferred skills, relevant projects/experience, and education fit."
            )
            user_payload = {
                "candidate": {
                    "name": profile.name,
                    "preferred_role": profile.preferred_role,
                    "preferred_location": profile.preferred_location,
                    "skills": profile.skills,
                    "education": [e.model_dump() for e in profile.education],
                    "experience": [e.model_dump() for e in profile.experience],
                    "projects": [p.model_dump() for p in profile.projects],
                },
                "internship": job.model_dump(),
                "rag_similarity": semantic_similarity,
                "exact_matched_skills": matched,
                "missing_skills": missing,
            }

            response = client.chat.completions.create(
                model=self.model,
                temperature=0.1,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": json.dumps(user_payload)},
                ],
            )
            data = json.loads(response.choices[0].message.content or "{}")
            score = int(data.get("match_score", fallback_score))
            score = max(0, min(100, score))
            reasoning = str(data.get("reasoning", "")).strip()
            if not reasoning:
                reasoning = (
                    f"Matched {len(matched)} skills ({', '.join(matched) or 'none'}). "
                    f"Missing: {', '.join(missing) or 'none'}."
                )
            return score, matched, missing, reasoning
        except Exception:
            reasoning = (
                f"Matched skills: {', '.join(matched) or 'none'}. "
                f"Missing skills: {', '.join(missing) or 'none'}."
            )
            return fallback_score, matched, missing, reasoning

    def match_profile(
        self, profile: CandidateProfile, top_k: int = 5
    ) -> list[InternshipMatch]:
        retrieved = self.rag.retrieve_for_profile(profile, top_k=top_k)
        scored_items: list[tuple[InternshipPosting, int, list[str], list[str], str]] = []

        for job, sim in retrieved:
            score, matched, missing, reasoning = self._score_single_job(profile, job, sim)
            scored_items.append((job, score, matched, missing, reasoning))

        scored_items.sort(key=lambda item: item[1], reverse=True)

        matches: list[InternshipMatch] = []
        for idx, (job, score, matched, missing, reasoning) in enumerate(scored_items, start=1):
            matches.append(
                InternshipMatch(
                    rank=idx,
                    job_title=job.job_title,
                    company=job.company,
                    location=job.location,
                    match_score=score,
                    matched_skills=matched,
                    missing_skills=missing,
                    reasoning=reasoning,
                )
            )
        return matches