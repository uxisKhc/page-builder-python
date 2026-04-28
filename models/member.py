from sqlalchemy import Column, Integer, String, DateTime, func
from sqlalchemy.orm import relationship
from database import Base


class Member(Base):
    __tablename__ = "member"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(50), nullable=False, unique=True)
    email = Column(String(100), nullable=False)
    password = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="ROLE_USER")
    created_at = Column(DateTime, nullable=False, server_default=func.now())

    pages = relationship("HtmlPage", back_populates="member", cascade="all, delete-orphan",
                         foreign_keys="HtmlPage.member_id", lazy="selectin")
    uploaded_files = relationship("UploadedFile", back_populates="member", cascade="all, delete-orphan",
                                  lazy="selectin")
    projects = relationship("Project", back_populates="member", cascade="all, delete-orphan",
                            lazy="selectin")
