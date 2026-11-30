import uuid
from pathlib import Path
from src.database import ProfileDatabase
from src.extractor import extract_resume_fields
from src.parser import extract_text_from_file
from src.schemas import CandidateProfile


def build_and_save_profile(
    resume_path: str | Path,
    preferred_role: str = "Data Science / ML Intern",
    preferred_location: str = "Remote / Pune",
    candidate_id: str | None = None,
    db_path: str = "data/career_companion.db",
) -> CandidateProfile:
    path = Path(resume_path)
    raw_text = extract_text_from_file(path)
    extracted = extract_resume_fields(raw_text)

    profile = CandidateProfile(
        candidate_id=candidate_id or str(uuid.uuid4())[:8],
        name=extracted["name"] or "Student Candidate",
        email=extracted["email"],
        preferred_role=preferred_role,
        preferred_location=preferred_location,
        resume_filename=path.name,
        raw_resume_text=raw_text,
        skills=extracted["skills"],
        education=extracted["education"],
        experience=extracted["experience"],
        projects=extracted["projects"],
    )

    db = ProfileDatabase(db_path=db_path)
    db.save_profile(profile)
    saved = db.get_profile(profile.candidate_id)
    assert saved is not None, "Failed to reload saved profile from SQLite."
    return saved


if __name__ == "__main__":
    sample_resume = Path("sample_resume.txt")
    if not sample_resume.exists():
        sample_resume.write_text(
            "Sakshi Bule\n"
            "B.E. Computer Engineering - MMIT, Pune\n"
            "Skills: Python, SQL, Pandas, NumPy, Scikit-learn, TensorFlow, Keras, PyTorch, OpenCV, LightGBM, Streamlit\n"
            "Projects:\n"
            "- Home Loan Default Prediction: Analyzed 307,511 records, handled class imbalance, trained LightGBM, Random Forest, and Logistic Regression.\n"
            "- Rice Leaf Disease Detection: Used MobileNetV2 transfer learning and data augmentation with TensorFlow/Keras.\n"
            "- Dog Breed Classification: Built a Streamlit app with pretrained MobileNetV2 on Stanford Dogs dataset.\n",
            encoding="utf-8",
        )

    profile = build_and_save_profile(sample_resume)
    print(f"Saved ID: {profile.candidate_id} | Name: {profile.name}")
    print(f"Skills ({len(profile.skills)}): {profile.skills}")
    print(f"Education count: {len(profile.education)} | Projects count: {len(profile.projects)}")