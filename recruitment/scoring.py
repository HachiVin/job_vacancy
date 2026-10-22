"""Rule-based scoring: one rule per required skill (does the skill appear in the CV?).

skill_score = matched skills / required skills x 100. ``total_score`` currently equals the
skill score because skills are the only rule set; it is kept separate so more rules (education,
experience) can be weighted in later without changing the result format.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from recruitment import config


@dataclass(frozen=True)
class Score:
    skill_score: float
    total_score: float
    category: str
    matched_skills: list[str]
    missing_skills: list[str]


def skill_pattern(skill: str) -> re.Pattern[str]:
    """Whole-word, case-insensitive match; spaces, hyphens, slashes and underscores between the
    words of a skill are interchangeable ("Design Thinking" matches "design-thinking")."""
    words = [re.escape(word) for word in re.split(r"[\s\-_/]+", skill.strip().lower()) if word]
    return re.compile(r"(?<![a-z0-9])" + r"[\s\-_/]*".join(words) + r"(?![a-z0-9])")


def unique_skills(skills: list[str]) -> list[str]:
    seen: set[str] = set()
    out = []
    for skill in skills:
        key = skill.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(skill.strip())
    return out


def categorize(score: float) -> str:
    if score >= config.RECOMMENDED_MIN_SCORE:
        return config.CATEGORY_RECOMMENDED
    if score >= config.REVIEW_MIN_SCORE:
        return config.CATEGORY_REVIEW
    return config.CATEGORY_REJECTED


def score_cv(cv_text: str, skills_required: list[str]) -> Score:
    """Score normalized CV text against the vacancy's required skills."""
    skills = unique_skills(skills_required)
    if not skills:
        raise ValueError("Lowongan belum punya skills_required, jadi CV tidak bisa dinilai.")
    text = cv_text.lower()
    matched = [skill for skill in skills if skill_pattern(skill).search(text)]
    missing = [skill for skill in skills if skill not in matched]
    skill_score = round(100 * len(matched) / len(skills), 1)
    total_score = skill_score
    return Score(skill_score, total_score, categorize(total_score), matched, missing)
