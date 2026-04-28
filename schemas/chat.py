from typing import Optional, List
from pydantic import BaseModel


class ChatRequest(BaseModel):
    message: Optional[str] = None
    session_id: Optional[str] = None
    page_id: Optional[int] = None
    file_ids: Optional[List[int]] = None
    model_id: Optional[str] = None
    images: Optional[List[str]] = None          # base64 이미지 목록
    design_system_context: Optional[str] = None  # 서버 내부용


class ChatResponse(BaseModel):
    success: bool
    message: Optional[str] = None
    html: Optional[str] = None
    session_id: Optional[str] = None
    error: Optional[str] = None

    @classmethod
    def ok(cls, message: str, html: str = None, session_id: str = None):
        return cls(success=True, message=message, html=html, session_id=session_id)

    @classmethod
    def error(cls, error: str):
        return cls(success=False, error=error)
