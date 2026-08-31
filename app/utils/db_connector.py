from ..models.database import db
from ..models.job_posting import JobPosting
from ..models.cv_matching_history import CVMatchingHistory

class DatabaseConnector:

    def __init__(self):
        self.engine = db.engine

    def get_connection(self):
        return db.session

    def fetch_job_by_id(self, job_id: int) -> JobPosting:
        try:
            return db.session.get(JobPosting, job_id)
        except Exception as e:
            print(f"Lỗi khi lấy thông tin Job {job_id}: {str(e)}")
            return None

    def save_matching_record(self, history: CVMatchingHistory) -> bool:
        try:
            db.session.add(history)
            db.session.commit()
            return True

        except Exception as e:
            db.session.rollback()
            print(f"Không thể lưu lịch sử matching: {str(e)}")
            return False