from pydantic import BaseModel, Field


class ExperienceItem(BaseModel):
    role: str
    organization: str
    duration: str = ""
    highlights: list[str] = Field(default_factory=list)


class ProjectItem(BaseModel):
    title: str
    description: str = ""
    tech_stack: list[str] = Field(default_factory=list)


class EducationItem(BaseModel):
    degree: str
    institution: str
    year: str = ""
    score: str = ""


class CandidateProfile(BaseModel):
    candidate_id: str
    name: str
    email: str = ""
    preferred_role: str = ""
    preferred_location: str = ""
    resume_filename: str = ""
    raw_resume_text: str = ""
    skills: list[str] = Field(default_factory=list)
    education: list[EducationItem] = Field(default_factory=list)
    experience: list[ExperienceItem] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)


class InternshipMatch(BaseModel):
    rank: int
    job_title: str
    company: str
    location: str
    match_score: int
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    reasoning: str


class InternshipPosting(BaseModel):
    job_id: str
    job_title: str
    company: str
    location: str = ""
    description: str = ""
    responsibilities: list[str] = Field(default_factory=list)
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    qualifications: list[str] = Field(default_factory=list)
    experience_required: str = ""
    education_required: str = ""