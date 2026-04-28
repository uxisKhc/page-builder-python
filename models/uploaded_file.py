from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship
from database import Base


class UploadedFile(Base):
    __tablename__ = "uploaded_file"

    id = Column(Integer, primary_key=True, autoincrement=True)
    member_id = Column(Integer, ForeignKey("member.id"), nullable=False)
    original_filename = Column(String(255), nullable=False)
    file_type = Column(String(20), nullable=False)   # EXCEL, PPT, IMAGE
    file_size = Column(Integer)
    extracted_text = Column(Text)
    image_data = Column(Text)                        # base64 (IMAGE 타입)
    created_at = Column(DateTime, nullable=False, server_default=func.now())

    member = relationship("Member", back_populates="uploaded_files", lazy="selectin")
