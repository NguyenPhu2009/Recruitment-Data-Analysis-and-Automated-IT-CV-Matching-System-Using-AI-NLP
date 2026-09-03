import os
import pickle
import re
import pymysql
import unicodedata
from gensim.models import KeyedVectors
from sklearn.metrics.pairwise import cosine_similarity
from underthesea import word_tokenize
from app.services.skill_extractor import extract_skills_from_text
from app.services.cv_extractor import extract_experience

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FASTTEXT_PATH = os.path.join(BASE_DIR, 'models_repository', 'fasttext_model.kv')
TFIDF_PATH = os.path.join(BASE_DIR, 'models_repository', 'tfidf_model.pkl')


def get_db_connection():
    return pymysql.connect(
        host='localhost',
        user='root',
        password='200905',
        database='ats_db',
        charset='utf8mb4',
        cursorclass=pymysql.cursors.DictCursor
    )


def make_safe_token(norm_str):
    s = str(norm_str).lower()
    s = s.replace('c#', 'c_sharp').replace('c++', 'c_plus_plus').replace('.net', 'dotnet')
    s = s.replace('.', '').replace(' ', '_').replace('/', '_').replace('-', '_')
    return s


def get_skill_patterns_from_mysql():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT skill_name, normalized_form, pattern FROM Skills_Dict")
        skills = cursor.fetchall()
        cursor.close()
        conn.close()

        patterns = []
        it_keywords = set()
        for s in skills:
            # Ưu tiên lấy pattern, nếu không có thì lấy chính skill_name
            raw_pattern = s['pattern'] if s['pattern'] else r'\b' + re.escape(s['skill_name'].lower()) + r'\b'
            base_norm = s['normalized_form'] if s['normalized_form'] else s['skill_name']
            safe_norm = make_safe_token(base_norm)

            try:
                compiled = re.compile(raw_pattern, re.IGNORECASE)
                patterns.append((compiled, safe_norm))
                it_keywords.add(safe_norm)
            except:
                pass

        it_keywords.add('it')
        return patterns, it_keywords
    except Exception as e:
        print(f"⚠️ Lỗi khi nạp pattern từ DB trong ai_matcher: {e}")
        return [], set()


SKILL_PATTERNS, IT_KEYWORDS = get_skill_patterns_from_mysql()



class AIModelLoader:
    _fasttext_wv = None
    _tfidf = None

    @classmethod
    def get_fasttext(cls):
        if cls._fasttext_wv is None and os.path.exists(FASTTEXT_PATH):
            print("Lazy Loading: Đang nạp KeyedVectors vào RAM...")
            cls._fasttext_wv = KeyedVectors.load(FASTTEXT_PATH, mmap='r')
        return cls._fasttext_wv

    @classmethod
    def get_tfidf(cls):
        if cls._tfidf is None and os.path.exists(TFIDF_PATH):
            print("Lazy Loading: Đang nạp TF-IDF Vectorizer vào RAM...")
            with open(TFIDF_PATH, 'rb') as f:
                cls._tfidf = pickle.load(f)
        return cls._tfidf


def preprocess_for_model(text: str) -> list:
    """Hàm tiền xử lý đồng bộ 100% với file train.py"""
    if not text:
        return []

    text = unicodedata.normalize('NFC', text)
    text = re.sub(r'https?://\S+|www\.\S+', ' ', text)

    for compiled_pattern, safe_norm in SKILL_PATTERNS:
        text = compiled_pattern.sub(f" {safe_norm} ", text)

    segmented_text = word_tokenize(text, format="text")
    segmented_text = segmented_text.lower()

    tokens = re.findall(r'[\w_]+', segmented_text)

    final_tokens = []
    for t in tokens:
        if t in IT_KEYWORDS or len(t) > 1:
            final_tokens.append(t)

    return final_tokens


def calculate_semantic_similarity(cv_text: str, jd_text: str, matched_skills: list = None) -> dict:
    if matched_skills is None:
        matched_skills = []

    wv_model = AIModelLoader.get_fasttext()
    tfidf_vectorizer = AIModelLoader.get_tfidf()

    if not cv_text or not jd_text or wv_model is None:
        return {"score": 0.0, "method": "none", "oov_rate": 0.0}

    cv_tokens = preprocess_for_model(cv_text)
    jd_tokens = preprocess_for_model(jd_text)

    filtered_cv = [t for t in cv_tokens if t not in matched_skills]
    filtered_jd = [t for t in jd_tokens if t not in matched_skills]

    if not filtered_cv or not filtered_jd:
        return {"score": 0.0, "method": "none", "oov_rate": 0.0}

    cv_oov = sum(1 for t in filtered_cv if t not in wv_model.key_to_index)
    jd_oov = sum(1 for t in filtered_jd if t not in wv_model.key_to_index)

    avg_oov = ((cv_oov / len(filtered_cv)) + (jd_oov / len(filtered_jd))) / 2

    if avg_oov <= 0.30:
        distance = wv_model.wmdistance(filtered_cv, filtered_jd)
        if distance == float('inf'):
            semantic_score = 0.0
        else:
            semantic_score = (1 / (1 + distance)) * 100
        method_used = "wmd_fasttext"
    else:
        if tfidf_vectorizer:
            cv_joined = ' '.join(filtered_cv)
            jd_joined = ' '.join(filtered_jd)
            tfidf_matrix = tfidf_vectorizer.transform([cv_joined, jd_joined])
            semantic_score = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0] * 100
        else:
            semantic_score = 0.0
        method_used = "tfidf_fallback"

    return {
        "score": round(max(0.0, min(100.0, semantic_score)), 1),
        "method": method_used,
        "oov_rate": round(float(avg_oov * 100), 1)
    }


class AIMatchingEngine:
    def analyze_matching(self, cv_text: str, job_jd_text: str) -> dict:
        if not cv_text or not job_jd_text:
            return {
                "overall_score": 0.0,
                "skill_score": 0.0,
                "semantic_score": 0.0,
                "exp_score": 0.0,
                "matched_skills": [],
                "missing_skills": [],
                "method_used": "none",
                "oov_rate": 0.0
            }

        jd_skills = extract_skills_from_text(job_jd_text)
        cv_skills = extract_skills_from_text(cv_text)

        jd_skills_set = set(jd_skills)
        cv_skills_set = set(cv_skills)

        matched_skills = list(jd_skills_set & cv_skills_set)
        missing_skills = list(jd_skills_set - cv_skills_set)

        if len(jd_skills_set) > 0:
            skill_score = (len(matched_skills) / len(jd_skills_set)) * 100
        else:
            skill_score = 0.0

        semantic_result = calculate_semantic_similarity(cv_text, job_jd_text, matched_skills)
        semantic_score = semantic_result["score"]

        cv_years = extract_experience(cv_text)
        jd_years_required = extract_experience(job_jd_text)

        if jd_years_required == 0:
            exp_score = 100.0
        else:
            exp_score = min((cv_years / jd_years_required) * 100, 100.0)

        overall_score = (0.6 * skill_score) + (0.3 * semantic_score) + (0.1 * exp_score)

        return {
            "overall_score": round(overall_score, 1),
            "skill_score": round(skill_score, 1),
            "semantic_score": semantic_score,
            "exp_score": round(exp_score, 1),
            "matched_skills": matched_skills,
            "missing_skills": missing_skills,
            "method_used": semantic_result["method"],
            "oov_rate": semantic_result["oov_rate"]
        }


ai_engine = AIMatchingEngine()