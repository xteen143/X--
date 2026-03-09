from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean
from datetime import datetime, timezone
from app.database import Base

class Memorial(Base):
    __tablename__ = "memorials"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    x_handle = Column(String(100))
    profile_image = Column(String(500))
    screenshot = Column(String(500))
    summary = Column(Text, nullable=False)
    detail = Column(Text)
    submitted_by = Column(String(100))
    approved = Column(Boolean, default=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    approved_at = Column(DateTime, nullable=True)
    epitaph = Column(String(200))
