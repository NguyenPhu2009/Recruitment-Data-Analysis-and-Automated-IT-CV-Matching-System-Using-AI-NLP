import re
from app.models.skills_dict import SkillsDict

# SỬA: cache giờ lưu list các tuple (skill_name, compiled_regex) thay vì chỉ list tên,
# để tái sử dụng đúng pattern alias đã thiết kế trong extract_skills.py.
_SKILLS_CACHE = []


def _build_fallback_pattern(skill_name: str) -> str:
    """Dùng khi skill chưa có pattern lưu trong DB (dữ liệu cũ / nhập tay thêm sau này) -
    giữ lại cách match cũ (theo đúng skill_name) để không bị lỗi nếu thiếu pattern."""
    skill_lower = skill_name.lower()
    escaped_skill = re.escape(skill_lower)
    prefix = r'\b' if re.match(r'^\w', skill_lower) else r'(?<!\w)'
    suffix = r'\b' if re.search(r'\w$', skill_lower) else r'(?!\w)'
    return prefix + escaped_skill + suffix


def get_all_skills_from_dict():
    global _SKILLS_CACHE
    if not _SKILLS_CACHE:
        try:
            skills = SkillsDict.query.all()
            compiled_list = []
            for s in skills:
                # Ưu tiên dùng pattern thật đã thiết kế (bắt được alias, VD: "junit"/"testng"
                # cho skill "JUnit / TestNG"). Nếu skill nào chưa có pattern (rỗng/NULL),
                # fallback về cách match theo skill_name như cũ.
                raw_pattern = s.pattern if s.pattern else _build_fallback_pattern(s.skill_name)
                try:
                    compiled = re.compile(raw_pattern, re.IGNORECASE)
                except re.error as e:
                    print(f"Lỗi compile regex cho skill '{s.skill_name}': {e} -> dùng fallback")
                    compiled = re.compile(_build_fallback_pattern(s.skill_name), re.IGNORECASE)
                compiled_list.append((s.skill_name, compiled))
            _SKILLS_CACHE = compiled_list
        except Exception as e:
            print(f"Lỗi load Skills_Dict: {e}")

    return _SKILLS_CACHE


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


def extract_matched_and_missing_skills(cv_text: str, jd_skills: list) -> tuple:
    if not cv_text or not jd_skills:
        return [], jd_skills

    cv_text_lower = cv_text.lower()
    matched_skills = []
    missing_skills = []

    # SỬA: tra lại đúng compiled pattern của từng skill trong jd_skills (theo tên),
    # thay vì tự chế regex thô từ skill_name như code cũ.
    all_skills = dict(get_all_skills_from_dict())

    for skill in jd_skills:
        compiled_pattern = all_skills.get(skill)
        if compiled_pattern is None:
            # Trường hợp hiếm: skill không còn tồn tại trong từ điển hiện tại -> fallback
            compiled_pattern = re.compile(_build_fallback_pattern(skill), re.IGNORECASE)

        if compiled_pattern.search(cv_text_lower):
            matched_skills.append(skill)
        else:
            missing_skills.append(skill)

    return matched_skills, missing_skills