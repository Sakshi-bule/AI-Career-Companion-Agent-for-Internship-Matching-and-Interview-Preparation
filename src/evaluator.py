from src.matching_agent import JobResumeMatcher
from src.rag_pipeline import InternshipRAG
from src.schemas import CandidateProfile, InternshipMatch, ProjectItem


def get_sample_profiles() -> list[CandidateProfile]:
    return [
        CandidateProfile(
            candidate_id="eval-ml-cv",
            name="Profile A (ML & Vision)",
            preferred_role="Machine Learning / Computer Vision Intern",
            preferred_location="Pune / Remote",
            skills=["Python", "Pandas", "NumPy", "Scikit-learn", "TensorFlow", "Keras", "OpenCV", "SQL"],
            projects=[
                ProjectItem(
                    title="Rice Leaf Disease Detection",
                    description="Image classification with MobileNetV2 and data augmentation.",
                    tech_stack=["TensorFlow", "Keras", "OpenCV"],
                )
            ],
        ),
        CandidateProfile(
            candidate_id="eval-analytics",
            name="Profile B (Data Analytics)",
            preferred_role="Data Analytics Intern",
            preferred_location="Pune",
            skills=["SQL", "Python", "Pandas", "Excel"],
            projects=[
                ProjectItem(
                    title="Sales & Retention Dashboard",
                    description="SQL cohort queries and trend analysis.",
                    tech_stack=["SQL", "Pandas"],
                )
            ],
        ),
        CandidateProfile(
            candidate_id="eval-rag-ai",
            name="Profile C (AI / LLM & RAG)",
            preferred_role="AI / RAG Intern",
            preferred_location="Remote",
            skills=["Python", "SQL", "Git", "Streamlit"],
            projects=[
                ProjectItem(
                    title="Document Q&A Assistant",
                    description="Chunking and semantic search over technical notes.",
                    tech_stack=["Python", "Streamlit"],
                )
            ],
        ),
    ]


def evaluate_profile(
    matcher: JobResumeMatcher,
    profile: CandidateProfile,
    expected_top_role_keyword: str,
    top_k: int = 3,
) -> dict:
    matches: list[InternshipMatch] = matcher.match_profile(profile, top_k=top_k)
    top_match = matches[0] if matches else None

    top_role_hit = bool(
        top_match and expected_top_role_keyword.lower() in top_match.job_title.lower()
    )
    scores_in_range = all(0 <= m.match_score <= 100 for m in matches)
    non_empty_reasoning = all(bool(m.reasoning.strip()) for m in matches)

    return {
        "candidate_id": profile.candidate_id,
        "name": profile.name,
        "expected_keyword": expected_top_role_keyword,
        "top_role": top_match.job_title if top_match else "None",
        "top_score": top_match.match_score if top_match else 0,
        "top_role_hit": top_role_hit,
        "scores_in_range": scores_in_range,
        "non_empty_reasoning": non_empty_reasoning,
        "matches": matches,
    }


def run_evaluation(top_k: int = 3) -> list[dict]:
    rag = InternshipRAG()
    jobs = rag.load_jobs("data/internships.json")
    rag.index_jobs(jobs)
    matcher = JobResumeMatcher(rag)

    expectations = [
        ("eval-ml-cv", "Vision"),
        ("eval-analytics", "Analytics"),
        ("eval-rag-ai", "RAG"),
    ]
    exp_map = dict(expectations)

    results = []
    for profile in get_sample_profiles():
        keyword = exp_map.get(profile.candidate_id, "")
        results.append(evaluate_profile(matcher, profile, keyword, top_k=top_k))
    return results


if __name__ == "__main__":
    summary = run_evaluation(top_k=3)
    for item in summary:
        print(
            f"{item['name']} -> Top: {item['top_role']} ({item['top_score']}/100) | "
            f"Expected '{item['expected_keyword']}' Hit: {item['top_role_hit']} | "
            f"Valid Scores/Reasonings: {item['scores_in_range'] and item['non_empty_reasoning']}"
        )