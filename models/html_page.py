import uuid as uuid_lib
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship
from database import Base


class HtmlPage(Base):
    __tablename__ = "html_page"

    id = Column(Integer, primary_key=True, autoincrement=True)
    uuid = Column(String(36), nullable=False, unique=True, default=lambda: str(uuid_lib.uuid4()))
    member_id = Column(Integer, ForeignKey("member.id"), nullable=False)
    project_id = Column(Integer, ForeignKey("project.id"), nullable=True)
    title = Column(String(255))
    description = Column(String(500))
    page_name = Column(String(100))
    html_content = Column(Text)
    reference_images = Column(Text)   # JSON array of base64 strings
    generation_meta = Column(Text)    # JSON metadata
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    member = relationship("Member", back_populates="pages", foreign_keys=[member_id], lazy="selectin")
    project = relationship("Project", back_populates="pages", lazy="selectin")
    chat_messages = relationship("ChatMessage", back_populates="html_page",
                                  cascade="all, delete-orphan", order_by="ChatMessage.created_at",
                                  lazy="selectin")
