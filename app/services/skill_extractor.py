import re
from app.models.skills_dict import SkillsDict
_SKILLS_CACHE = []


def get_all_skills_from_dict():
    global _SKILLS_CACHE
    if not _SKILLS_CACHE:
        try:
            skills = SkillsDict.query.all()
            _SKILLS_CACHE = [s.skill_name for s in skills]
        except Exception as e:
            print(f"Lỗi load Skills_Dict: {e}")

    return _SKILLS_CACHE


def extract_skills_from_text(text: str) -> list:
    if not text:
        return []

    text_lower = text.lower()
    found_skills = []
    all_skills = get_all_skills_from_dict()

    for skill in all_skills:
        skill_lower = skill.lower()
        escaped_skill = re.escape(skill_lower)
        prefix = r'\b' if re.match(r'^\w', skill_lower) else r'(?<!\w)'
        suffix = r'\b' if re.search(r'\w$', skill_lower) else r'(?!\w)'

        pattern = prefix + escaped_skill + suffix

        if re.search(pattern, text_lower):
            found_skills.append(skill)

    return found_skills


def extract_matched_and_missing_skills(cv_text: str, jd_skills: list) -> tuple:
    if not cv_text or not jd_skills:
        return [], jd_skills

    cv_text_lower = cv_text.lower()
    matched_skills = []
    missing_skills = []

    for skill in jd_skills:
        skill_lower = skill.lower()
        escaped_skill = re.escape(skill_lower)

        prefix = r'\b' if re.match(r'^\w', skill_lower) else r'(?<!\w)'
        suffix = r'\b' if re.search(r'\w$', skill_lower) else r'(?!\w)'
        pattern = prefix + escaped_skill + suffix

        if re.search(pattern, cv_text_lower):
            matched_skills.append(skill)
        else:
            missing_skills.append(skill)

    return matched_skills, missing_skills