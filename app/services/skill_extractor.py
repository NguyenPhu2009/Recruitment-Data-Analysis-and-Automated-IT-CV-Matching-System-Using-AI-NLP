import re
import time
from app.models.skills_dict import SkillsDict

CACHE_TTL = 3600
_SKILLS_CACHE = {
    "compiled_list": [],
    "timestamp": 0
}


def _build_fallback_pattern(skill_name: str) -> str:
    skill_lower = skill_name.lower()
    escaped_skill = re.escape(skill_lower)
    prefix = r'\b' if re.match(r'^\w', skill_lower) else r'(?<!\w)'
    suffix = r'\b' if re.search(r'\w$', skill_lower) else r'(?!\w)'
    return prefix + escaped_skill + suffix


def get_all_skills_from_dict():
    global _SKILLS_CACHE
    current_time = time.time()

    if _SKILLS_CACHE["compiled_list"] and (current_time - _SKILLS_CACHE["timestamp"] < CACHE_TTL):
        return _SKILLS_CACHE["compiled_list"]

    try:
        skills = SkillsDict.query.all()
        compiled_list = []
        for s in skills:
            raw_pattern = s.pattern if s.pattern else _build_fallback_pattern(s.skill_name)
            try:
                compiled = re.compile(raw_pattern, re.IGNORECASE)
            except re.error as e:
                print(f"Lỗi compile regex cho skill '{s.skill_name}': {e} -> dùng fallback")
                compiled = re.compile(_build_fallback_pattern(s.skill_name), re.IGNORECASE)
            compiled_list.append((s.skill_name, compiled))

        _SKILLS_CACHE["compiled_list"] = compiled_list
        _SKILLS_CACHE["timestamp"] = current_time

    except Exception as e:
        print(f"Lỗi load Skills_Dict: {e}")

    return _SKILLS_CACHE["compiled_list"]


def extract_skills_from_text(text: str) -> list:
    if not text:
        return []

    text_lower = text.lower()
    found_skills = []

    all_skills = get_all_skills_from_dict()

    for skill_name, compiled_pattern in all_skills:
        if compiled_pattern.search(text_lower):
            found_skills.append(skill_name)

    return found_skills