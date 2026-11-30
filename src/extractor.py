import json
import os
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI
from src.schemas import EducationItem, ExperienceItem, ProjectItem

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=ENV_PATH)

DEFAULT_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")


def get_groq_client() -> OpenAI:
    api_key = os.getenv("GROQ_API_KEY", "").strip().strip('"').strip("'")
    if not api_key:
        raise RuntimeError(
            f"GROQ_API_KEY is missing. Add it to {ENV_PATH} before running resume extraction."
        )
    return OpenAI(
        api_key=api_key,
        base_url="https://api.groq.com/openai/v1",
    )


def extract_resume_fields(
    resume_text: str, model: str = DEFAULT_MODEL
) -> dict:
    client = get_groq_client()

    system_prompt = (
        "You are a precise resume parser. Extract structured candidate data from the resume text "
        "and return ONLY valid JSON with these exact keys:\n"
        "{\n"
        '  "name": "string",\n'
        '  "email": "string",\n'
        '  "skills": ["string"],\n'
        '  "education": [{"degree": "string", "institution": "string", "year": "string", "score": "string"}],\n'
        '  "experience": [{"role": "string", "organization": "string", "duration": "string", "highlights": ["string"]}],\n'
        '  "projects": [{"title": "string", "description": "string", "tech_stack": ["string"]}]\n'
        "}\n"
        "Do not invent facts not present in the resume. Use empty strings or empty lists when a field is absent."
    )

    response = client.chat.completions.create(
        model=model,
        temperature=0.1,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Resume text:\n\n{resume_text[:12000]}"},
        ],
    )

    raw_json = response.choices[0].message.content or "{}"
    parsed = json.loads(raw_json)

    skills = [str(s).strip() for s in parsed.get("skills", []) if str(s).strip()]
    education = [
        EducationItem(**item).model_dump()
        for item in parsed.get("education", [])
        if isinstance(item, dict) and item.get("degree")
    ]
    experience = [
        ExperienceItem(**item).model_dump()
        for item in parsed.get("experience", [])
        if isinstance(item, dict) and item.get("role")
    ]
    projects = [
        ProjectItem(**item).model_dump()
        for item in parsed.get("projects", [])
        if isinstance(item, dict) and item.get("title")
    ]

    return {
        "name": str(parsed.get("name", "")).strip(),
        "email": str(parsed.get("email", "")).strip(),
        "skills": skills,
        "education": education,
        "experience": experience,
        "projects": projects,
    }