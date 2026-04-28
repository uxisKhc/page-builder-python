from sqlalchemy import Column, Integer, String, Integer, UniqueConstraint
from database import Base


class GeminiDailyUsage(Base):
    __tablename__ = "gemini_daily_usage"
    __table_args__ = (UniqueConstraint("usage_date", "model_name"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    usage_date = Column(String(10), nullable=False)   # "2026-04-24"
    model_name = Column(String(100), nullable=False)
    count = Column(Integer, nullable=False, default=0)
