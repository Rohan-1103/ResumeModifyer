import unicodedata
from typing import cast

from app.cdm.models import SectionType


def normalize_heading(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split()).strip(" :：–—-")


ALIASES: dict[str, SectionType] = {
    alias: cast(SectionType, kind)
    for kind, names in {
        "professional_summary": (
            "summary",
            "professional summary",
            "career objective",
            "objective",
            "profile",
            "professional profile",
            "about me",
        ),
        "technical_skills": (
            "skills",
            "technical skills",
            "technical competencies",
            "competencies",
            "tech stack",
            "core skills",
            "core competencies",
        ),
        "experience": (
            "experience",
            "work experience",
            "professional experience",
            "employment history",
            "work history",
            "employment",
            "career history",
        ),
        "education": (
            "education",
            "academic background",
            "academic qualifications",
            "qualifications",
        ),
        "projects": ("projects", "personal projects", "academic projects", "selected projects"),
        "certifications": ("certifications", "licenses and certifications", "certificates"),
        "additional": (
            "awards",
            "achievements",
            "accomplishments",
            "interests",
            "languages",
            "volunteer experience",
            "publications",
        ),
    }.items()
    for alias in names
}

AMBIGUOUS: dict[str, tuple[SectionType, ...]] = {
    "summary and skills": ("professional_summary", "technical_skills"),
    "summary & skills": ("professional_summary", "technical_skills"),
    "profile and competencies": ("professional_summary", "technical_skills"),
    "skills and experience": ("technical_skills", "experience"),
}

CATEGORY_ALIASES = {
    alias: category
    for category, names in {
        "programming_languages": ("programming languages", "languages", "coding languages"),
        "frameworks": (
            "frameworks",
            "libraries",
            "frameworks and libraries",
            "frameworks & libraries",
        ),
        "databases": ("databases", "database technologies", "data stores"),
        "tools": ("tools", "developer tools", "development tools", "tools and technologies"),
        "cloud": ("cloud", "cloud platforms", "cloud technologies"),
        "devops": ("devops", "devops tools", "ci/cd"),
        "operating_systems": ("operating systems", "platforms"),
    }.items()
    for alias in names
}
