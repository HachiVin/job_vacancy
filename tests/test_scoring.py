import pytest

from recruitment import config
from recruitment.scoring import categorize, score_cv, skill_pattern

SKILLS = ["Python", "SQL", "Machine Learning", "Tableau", "Power BI"]


def test_all_skills_found_scores_100_and_is_recommended():
    text = "python, sql, machine learning, tableau and power bi"
    score = score_cv(text, SKILLS)
    assert score.skill_score == 100.0
    assert score.total_score == 100.0
    assert score.category == config.CATEGORY_RECOMMENDED
    assert score.missing_skills == []


def test_partial_match_lists_matched_and_missing_in_vacancy_order():
    score = score_cv("experienced in sql and python", SKILLS)
    assert score.matched_skills == ["Python", "SQL"]
    assert score.missing_skills == ["Machine Learning", "Tableau", "Power BI"]
    assert score.skill_score == 40.0
    assert score.category == config.CATEGORY_REVIEW


def test_no_match_is_rejected():
    score = score_cv("graphic design and video editing", SKILLS)
    assert score.skill_score == 0.0
    assert score.category == config.CATEGORY_REJECTED


@pytest.mark.parametrize(
    ("score", "category"),
    [
        (100, config.CATEGORY_RECOMMENDED),
        (70, config.CATEGORY_RECOMMENDED),
        (69.9, config.CATEGORY_REVIEW),
        (40, config.CATEGORY_REVIEW),
        (39.9, config.CATEGORY_REJECTED),
        (0, config.CATEGORY_REJECTED),
    ],
)
def test_category_thresholds(score, category):
    assert categorize(score) == category


def test_score_is_rounded_to_one_decimal():
    assert score_cv("python", ["Python", "SQL", "Excel"]).skill_score == 33.3


@pytest.mark.parametrize(
    ("skill", "text", "found"),
    [
        ("SQL", "mysql and nosql", False),  # whole words only
        ("SQL", "sql", True),
        ("Java", "javascript developer", False),
        ("C++", "c++ and python", True),
        ("Node.js", "built apis with node.js", True),
        ("Design Thinking", "design-thinking workshop", True),
        ("Design Thinking", "design   thinking", True),
        ("Power BI", "powerbi dashboards", True),
        ("User Research", "research users", False),
        ("Premier Pro", "premiere pro", False),  # spelling variants are not normalised
    ],
)
def test_skill_matching_rules(skill, text, found):
    assert bool(skill_pattern(skill).search(text)) is found


def test_matching_is_case_insensitive_and_ignores_skill_padding():
    assert score_cv("PYTHON", ["  python  "]).matched_skills == ["python"]


def test_duplicate_skills_count_once():
    score = score_cv("python", ["Python", "python", "SQL"])
    assert score.matched_skills == ["Python"]
    assert score.missing_skills == ["SQL"]
    assert score.skill_score == 50.0


@pytest.mark.parametrize("skills", [[], ["", "  "]])
def test_vacancy_without_skills_cannot_be_scored(skills):
    with pytest.raises(ValueError, match="skills_required"):
        score_cv("python", skills)
