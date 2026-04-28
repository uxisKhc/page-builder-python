from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship
from database import Base


class ChatMessage(Base):
    __tablename__ = "chat_message"

    id = Column(Integer, primary_key=True, autoincrement=True)
    html_page_id = Column(Integer, ForeignKey("html_page.id"), nullable=True)
    session_id = Column(String(36), nullable=True)
    role = Column(String(20), nullable=False)
    content = Column(Text, nullable=False)
    msg_type = Column(String(10))      # TEXT or HTML
    model_name = Column(String(100))
    elapsed_ms = Column(Integer)
    token_count = Column(Integer)
    created_at = Column(DateTime, nullable=False, server_default=func.now())

    html_page = relationship("HtmlPage", back_populates="chat_messages", lazy="selectin")
