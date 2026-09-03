import os
import re
import pymysql
import unicodedata
import pickle
from collections import Counter
from gensim.models.fasttext import load_facebook_model
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from underthesea import word_tokenize
from dotenv import load_dotenv

load_dotenv()

DB_HOST = os.environ.get('DB_HOST', 'localhost')
DB_USER = os.environ.get('DB_USER', 'root')
DB_PASSWORD = os.environ.get('DB_PASSWORD', '')
DB_NAME = os.environ.get('DB_NAME', 'ats_db')

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

STOPWORDS_PATH = os.path.join(BASE_DIR, 'data', 'external', 'vietnamese-stopwords.txt')
FASTTEXT_BIN_PATH = os.path.join(BASE_DIR, 'data', 'external', 'cc.vi.300.bin')
MODELS_REPO_DIR = os.path.join(BASE_DIR, 'models_repository')
FASTTEXT_SAVE_PATH = os.path.join(MODELS_REPO_DIR, 'fasttext_model.kv')
TFIDF_SAVE_PATH = os.path.join(MODELS_REPO_DIR, 'tfidf_model.pkl')


def get_db_connection():
    return pymysql.connect(
        host=DB_HOST,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        charset='utf8mb4',
        cursorclass=pymysql.cursors.DictCursor
    )

def load_stopwords(filepath):
    print(f"⏳ Đang nạp danh sách từ dừng từ '{filepath}'...")
    if not os.path.exists(filepath):
        print(f"⚠️ Cảnh báo: Không tìm thấy file {filepath}. Sẽ bỏ qua bước lọc stopwords.")
        return set()
    with open(filepath, 'r', encoding='utf-8') as f:
        stopwords = set(line.strip().replace(' ', '_') for line in f if line.strip())
    print(f"✅ Đã nạp {len(stopwords)} từ dừng.")
    return stopwords


def get_data_from_mysql():
    print("⏳ [1/6] Đang kết nối MySQL Data Warehouse...")
    conn = get_db_connection()
    cursor = conn.cursor()

    # Chỉ lấy các dòng có dữ liệu req và desc
    query = "SELECT title, `req`, `desc` FROM Job_Postings WHERE `req` IS NOT NULL AND `desc` IS NOT NULL"
    cursor.execute(query)
    rows = cursor.fetchall()

    corpus = []
    for row in rows:
        title = row['title'] if row['title'] else ""
        req = row['req'] if row['req'] else ""
        desc = row['desc'] if row['desc'] else ""
        corpus.append(f"{title} {req} {desc}")

    cursor.close()
    conn.close()
    print(f"✅ Đã tải thành công {len(corpus)} bản ghi tin tuyển dụng.")
    return corpus


def make_safe_token(norm_str):
    s = str(norm_str).lower()
    s = s.replace('c#', 'c_sharp')
    s = s.replace('c++', 'c_plus_plus')
    s = s.replace('.net', 'dotnet')
    s = s.replace('.', '')
    s = s.replace(' ', '_')
    s = s.replace('/', '_')
    s = s.replace('-', '_')
    return s


def get_skill_patterns_from_mysql():
    print("⏳ Đang tải từ điển Pattern Kỹ năng từ MySQL...")
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT skill_name, normalized_form, pattern FROM Skills_Dict")
    skills = cursor.fetchall()
    cursor.close()
    conn.close()

    patterns = []
    it_keywords = set()

    for s in skills:
        # Nếu chưa có pattern, tạo pattern mặc định bắt chính xác tên kỹ năng
        raw_pattern = s['pattern'] if s['pattern'] else r'\b' + re.escape(s['skill_name'].lower()) + r'\b'

        # Biến đổi normalized_form thành token an toàn (ví dụ "C#" -> "c_sharp")
        base_norm = s['normalized_form'] if s['normalized_form'] else s['skill_name']
        safe_norm = make_safe_token(base_norm)

        try:
            compiled = re.compile(raw_pattern, re.IGNORECASE)
            patterns.append((compiled, safe_norm))
            it_keywords.add(safe_norm)
        except re.error as e:
            print(f"⚠️ Lỗi compile regex cho '{s['skill_name']}': {e}")

    it_keywords.add('it')
    print(f"✅ Đã nạp thành công {len(patterns)} pattern kỹ năng.")
    return patterns, it_keywords


def clean_text_level2(text, stopwords, skill_patterns, it_keywords):
    text = unicodedata.normalize('NFC', text)
    text = re.sub(r'https?://\S+|www\.\S+', ' ', text)

    # Thay thế ĐỘNG toàn bộ kỹ năng bằng pattern từ CSDL (thay cho đoạn hardcode cũ)
    for compiled_pattern, safe_norm in skill_patterns:
        text = compiled_pattern.sub(f" {safe_norm} ", text)

    segmented_text = word_tokenize(text, format="text")
    segmented_text = segmented_text.lower()

    tokens = re.findall(r'[\w_]+', segmented_text)

    final_tokens = []
    for t in tokens:
        if t in it_keywords or (t not in stopwords and len(t) > 1):
            final_tokens.append(t)

    return final_tokens


def diagnose_vocab(processed_corpus, model, oov_words_to_check):
    print("\n" + "=" * 60)
    print("🔍 CHẨN ĐOÁN VOCAB (FASTTEXT)")
    print("=" * 60)

    all_tokens = [t for doc in processed_corpus for t in doc]
    freq = Counter(all_tokens)

    print(f"Tổng số token (có lặp): {len(all_tokens)}")
    print(f"Số từ vựng duy nhất (unique): {len(freq)}")
    print(f"Số từ vựng model ghi nhận chính xác: {len(model.wv.key_to_index)}")
    print(f"Số câu (document) trong corpus: {len(processed_corpus)}")

    print("\n--- Khả năng xử lý OOV của FastText ---")
    for w in oov_words_to_check:
        count = freq.get(w, 0)
        # Điểm mạnh của FastText: Có thể sinh ra vector cho từ OOV nhờ sub-words
        has_vector = w in model.wv
        print(f"  '{w}': xuất hiện {count} lần | Có vector: {has_vector}")

    print("=" * 60 + "\n")


def test_trained_model(wv_model, tfidf_model, stopwords, skill_patterns, it_keywords, oov_threshold=0.3):
    print("\n⏳ [6/6] Đang chạy kiểm thử mô hình với cơ chế Fallback...")

    mock_cv = "Sinh viên CNTT đam mê lập trình ứng dụng Web. Thành thạo ngôn ngữ C# và nền tảng .NET. Có kinh nghiệm xây dựng RESTful API và kết nối SQL Server."
    mock_jd = "Tuyển dụng Backend Developer. Yêu cầu ứng viên biết lập trình C++ hoặc C# và ASP.NET. Có tư duy thiết kế hệ thống cơ sở dữ liệu quan hệ."

    cv_tokens = clean_text_level2(mock_cv, stopwords, skill_patterns, it_keywords)
    jd_tokens = clean_text_level2(mock_jd, stopwords, skill_patterns, it_keywords)

    print(f"\n🔹 Tokens trích xuất từ CV: {cv_tokens}")
    print(f"🔹 Tokens trích xuất từ JD: {jd_tokens}")

    # Chú ý: wv_model bây giờ là KeyedVectors
    cv_oov = sum(1 for t in cv_tokens if t not in wv_model.key_to_index)
    jd_oov = sum(1 for t in jd_tokens if t not in wv_model.key_to_index)

    avg_oov_ratio = ((cv_oov / len(cv_tokens) if cv_tokens else 1.0) + (
        jd_oov / len(jd_tokens) if jd_tokens else 1.0)) / 2

    print(f"\n💡 Tỷ lệ OOV trung bình: {avg_oov_ratio * 100:.2f}%")

    print("\n" + "=" * 50)
    if avg_oov_ratio <= oov_threshold:
        print("🎯 PHƯƠNG PHÁP SỬ DỤNG: FastText + Word Mover's Distance (WMD)")
        # Vẫn giữ nguyên thuật toán WMD như yêu cầu của bạn
        distance = wv_model.wmdistance(cv_tokens, jd_tokens)

        similarity_score = 1 / (1 + distance) if distance != float('inf') else 0.0
    else:
        print("🎯 PHƯƠNG PHÁP SỬ DỤNG: TF-IDF Fallback (Do OOV vượt ngưỡng)")
        cv_text = ' '.join(cv_tokens)
        jd_text = ' '.join(jd_tokens)
        tfidf_matrix = tfidf_model.transform([cv_text, jd_text])
        similarity_score = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]

    print(f"🎯 KẾT QUẢ ĐÁNH GIÁ ĐỘ PHÙ HỢP: {similarity_score * 100:.2f}%")
    print("=" * 50)


def main():
    # 1. Load Stopwords
    stopwords = load_stopwords(
        r"D:\Recruitment-Data-Analysis-and-Automated-IT-CV-Matching-System-Using-AI-NLP\data\external\vietnamese-stopwords.txt")

    # Tải pattern kỹ năng từ Database
    skill_patterns, it_keywords = get_skill_patterns_from_mysql()

    # 2. Get Data
    raw_corpus = get_data_from_mysql()

    # 3. Clean Text
    print("⏳ [2/6] Đang thực hiện Tiền xử lý văn bản Cấp 2 (Underthesea NLP & Stopwords)...")
    processed_corpus = [clean_text_level2(doc, stopwords, skill_patterns, it_keywords) for doc in raw_corpus]

    # 4. Load Pre-trained FastText & Fine-tune
    print("⏳ [3/6] Đang nạp mô hình Pre-trained FastText tiếng Việt (cc.vi.300.bin)...")
    fasttext_path = r"D:\Recruitment-Data-Analysis-and-Automated-IT-CV-Matching-System-Using-AI-NLP\data\external\cc.vi.300.bin"
    model = load_facebook_model(fasttext_path)

    print("⏳ [4/6] Đang Fine-tune từ vựng với dữ liệu IT...")
    model.build_vocab(processed_corpus, update=True)
    model.train(processed_corpus, total_examples=len(processed_corpus), epochs=30)

    # Đảm bảo thư mục tồn tại và lưu model
    os.makedirs(r"D:\Recruitment-Data-Analysis-and-Automated-IT-CV-Matching-System-Using-AI-NLP\models_repository",
                exist_ok=True)

    model_save_path = r"D:\Recruitment-Data-Analysis-and-Automated-IT-CV-Matching-System-Using-AI-NLP\models_repository\fasttext_model.kv"
    model.wv.save(model_save_path)
    # ---------------------------------------------------

    print(f"🎉 XUẤT MÔ HÌNH AI THÀNH CÔNG: Đã lưu tại '{model_save_path}'")

    # 5. Huấn luyện TF-IDF
    print("⏳ [5/6] Đang huấn luyện TF-IDF dự phòng...")
    tfidf = TfidfVectorizer()
    tfidf.fit([' '.join(tokens) for tokens in processed_corpus])
    tfidf_save_path = r"D:\Recruitment-Data-Analysis-and-Automated-IT-CV-Matching-System-Using-AI-NLP\models_repository\tfidf_model.pkl"
    with open(tfidf_save_path, 'wb') as f:
        pickle.dump(tfidf, f)
    print(f"🎉 XUẤT TF-IDF THÀNH CÔNG: Đã lưu tại '{tfidf_save_path}'")

    diagnose_vocab(
        processed_corpus, model,
        oov_words_to_check=['lập_trình', 'ứng_dụng', 'c_sharp', 'c_plus_plus',
                            'dotnet', 'nodejs', 'reactjs', 'kết_nối', 'nestjs']
    )

    test_trained_model(model.wv, tfidf, stopwords, skill_patterns, it_keywords)


if __name__ == "__main__":
    main()