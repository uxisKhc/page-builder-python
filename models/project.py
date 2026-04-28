import uuid as uuid_lib
from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship
from database import Base


class Project(Base):
    __tablename__ = "project"

    id = Column(Integer, primary_key=True, autoincrement=True)
    uuid = Column(String(36), nullable=False, unique=True, default=lambda: str(uuid_lib.uuid4()))
    member_id = Column(Integer, ForeignKey("member.id"), nullable=False)
    name = Column(String(200), nullable=False)
    description = Column(String(500))
    design_tokens = Column(Text)
    is_public = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    member = relationship("Member", back_populates="projects", lazy="selectin")
    pages = relationship("HtmlPage", back_populates="project", cascade="all, delete-orphan",
                         order_by="HtmlPage.created_at", lazy="selectin")
