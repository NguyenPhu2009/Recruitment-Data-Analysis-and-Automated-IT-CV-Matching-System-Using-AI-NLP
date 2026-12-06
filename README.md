# Recruitment Data Analysis & Automated IT CV Matching System (AI & NLP)

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-4479A1?style=for-the-badge&logo=mysql&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-000000?style=for-the-badge&logo=flask&logoColor=white)

Dự án thu thập và phân tích tin tuyển dụng IT tại Việt Nam, sau đó xây dựng web app so khớp CV với công việc bằng NLP.

## 1. Thu thập & làm sạch dữ liệu
* Crawl **4.470 tin tuyển dụng** từ 4 trang: TopCV, CareerViet, JobsGO, Vieclam24h (`src/crawl/`).
* Làm sạch văn bản, chuẩn hoá lương, loại tin trùng và tin không thuộc ngành IT, còn **1.059 tin IT** (`src/data_processing/clean_data.py`).

## 2. Trích xuất kỹ năng & lưu MySQL
* Xây từ điển **182 kỹ năng** với luật regex (`data/processed/Skills_Dict.csv`).
* Trích xuất **6.841 liên kết job–skill** và nạp vào MySQL (`src/database/`).

## 3. Kết quả phân tích
* Top kỹ năng được yêu cầu nhiều nhất: **SQL, REST API, Git**.
* Lương trung vị theo cấp bậc: khoảng **19 triệu VND** (nhân viên) đến **27 triệu VND** (trưởng nhóm).
* Dashboard trên web: top kỹ năng, lương theo cấp bậc, loại hình công việc, địa điểm tuyển nhiều nhất.

## 4. Hệ thống so khớp CV
* Đọc CV PDF (`pdfplumber`, `PyMuPDF`), tách từ tiếng Việt (`underthesea`), trích kỹ năng từ CV.
* Điểm so khớp = **60% khớp kỹ năng + 30% độ tương đồng văn bản (FastText) + 10% kinh nghiệm** (`app/services/ai_matcher.py`).
* Có đăng nhập và lưu lịch sử so khớp.

## Cấu trúc thư mục
```
src/    crawl, làm sạch, trích kỹ năng, nạp DB, train FastText
app/    web Flask (routes, services, templates)
data/   raw -> processed
```

## Cách chạy
```bash
pip install -r requirements.txt
# tạo file .env: DB_USER, DB_PASSWORD, DB_HOST, DB_PORT, DB_NAME, SECRET_KEY
python run.py   # mở http://localhost:5000
```
