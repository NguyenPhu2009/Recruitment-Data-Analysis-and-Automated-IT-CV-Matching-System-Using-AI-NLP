import pymupdf as fitz
import pdfplumber
import re
from datetime import datetime


def validate_extraction(text: str) -> dict:
    if not text:
        return {'is_reliable': False, 'score': 0.0}

    # 1. Bảo vệ các từ khóa IT chứa ký tự đặc biệt
    protected_text = text.lower()
    protected_text = protected_text.replace('c++', 'cplusplus')
    protected_text = protected_text.replace('c#', 'csharp')
    protected_text = protected_text.replace('.net', 'dotnet')

    word_count = len(protected_text.split())

    # 2. Tính tỷ lệ ký tự đặc biệt trên văn bản đã được bảo vệ
    special_chars = sum(1 for c in protected_text if not c.isalnum() and not c.isspace())
    special_char_ratio = special_chars / max(len(protected_text), 1)

    # Ngưỡng tin cậy: >= 50 từ và tỷ lệ ký tự đặc biệt < 25%
    is_reliable = word_count >= 50 and special_char_ratio < 0.25

    return {
        'is_reliable': is_reliable,
        'score': min(word_count / 200, 1.0)
    }


def extract_text_from_cv(pdf_path):
    text = ""
    try:
        # Bước 1: Thử với PyMuPDF
        doc = fitz.open(pdf_path)
        text_blocks = []

        for page in doc:
            # Lấy văn bản theo từng khối (block) thay vì từng dòng đơn thuần
            blocks = page.get_text("blocks")
            # blocks: (x0, y0, x1, y1, "text", block_no, block_type)
            # Sắp xếp blocks ưu tiên tọa độ Y (từ trên xuống), sau đó X (từ trái qua)
            blocks.sort(key=lambda b: (round(b[1], 1), b[0]))

            for b in blocks:
                if b[6] == 0:  # block_type == 0 là văn bản
                    text_blocks.append(b[4])

        doc.close()
        text = "\n".join(text_blocks)

        # Bước 2: Validate chất lượng văn bản trích xuất
        quality = validate_extraction(text)
        if not quality['is_reliable']:
            raise ValueError("Văn bản trích xuất quá ngắn hoặc nhiều ký tự rác, chuyển sang fallback.")

    except Exception as e:
        print(f"[Warning] PyMuPDF thất bại hoặc text không chuẩn, fallback sang pdfplumber: {e}")
        text = extract_fallback_pdfplumber(pdf_path)

    return text.strip()


def extract_fallback_pdfplumber(pdf_path):
    text = ""
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                extracted = page.extract_text(layout=True)
                if extracted:
                    text += extracted + "\n"
    except Exception as e:
        print(f"[Error] Không thể đọc CV bằng cả 2 thư viện: {e}")

    return text.strip()


def extract_experience(text: str) -> float:
    """
    Trích xuất tổng số năm kinh nghiệm từ văn bản CV.
    Trả về số thực (float) đại diện cho số năm.
    """
    if not text:
        return 0.0

    text_lower = text.lower()

    # 1. Ưu tiên tìm khai báo trực tiếp (vd: 3 years experience, 2.5 năm kinh nghiệm)
    direct_exp_pattern = r'(\d+(?:\.\d+)?)\s*(?:\+|-)?\s*(?:years?|năm)\s*(?:of\s*)?(?:experience|kinh\s*nghiệm)'
    direct_matches = re.findall(direct_exp_pattern, text_lower)
    if direct_matches:
        try:
            # Lấy số lớn nhất đề phòng có nhiều cụm (vd: "5 years exp in IT, 3 years in Python")
            return round(max([float(m) for m in direct_matches]), 1)
        except ValueError:
            pass

    # 2. Quét các khoảng thời gian nếu không có khai báo trực tiếp
    # Pattern bắt định dạng: MM/YYYY - MM/YYYY, YYYY đến YYYY, MM/YYYY to Present
    date_range_pattern = r'((?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|tháng)?\s*\d{1,2}[-/]\d{4}|\d{4})\s*(?:-|–|to|đến)\s*((?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|tháng)?\s*\d{1,2}[-/]\d{4}|\d{4}|present|now|hiện tại|nay)'

    matches = re.findall(date_range_pattern, text_lower)
    if not matches:
        return 0.0

    current_year = datetime.now().year
    current_month = datetime.now().month
    total_months = 0

    def parse_date(date_str, is_end_date=False):
        # Lọc bỏ chữ, chỉ giữ lại số và dấu phân cách
        date_str = re.sub(r'[a-zà-ỹ\s]', '', date_str).strip()
        parts = re.split(r'[-/]', date_str)
        try:
            if len(parts) == 2:  # Định dạng MM/YYYY
                return int(parts[1]), int(parts[0])
            elif len(parts) == 1 and len(parts[0]) == 4:  # Định dạng YYYY
                return int(parts[0]), 12 if is_end_date else 1
        except ValueError:
            pass
        return None, None

    for start_str, end_str in matches:
        start_year, start_month = parse_date(start_str)

        if any(keyword in end_str for keyword in ['present', 'now', 'hiện tại', 'nay']):
            end_year, end_month = current_year, current_month
        else:
            end_year, end_month = parse_date(end_str, is_end_date=True)

        if start_year and end_year:
            # Kiểm tra logic thời gian (không quá khứ quá xa, không nghịch lý năm bắt đầu > năm kết thúc)
            if 1950 <= start_year <= current_year and 1950 <= end_year <= current_year and start_year <= end_year:
                months = (end_year - start_year) * 12 + (end_month - (start_month or 1))
                if months > 0:
                    total_months += months

    return round(total_months / 12.0, 1)