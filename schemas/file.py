from typing import Optional
from datetime import datetime
from pydantic import BaseModel


class FileDto(BaseModel):
    id: int
    original_filename: str
    file_type: str
    file_size: Optional[int] = None
    image_data: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}

    @classmethod
    def from_orm(cls, f, include_image: bool = False):
        return cls(
            id=f.id,
            original_filename=f.original_filename,
            file_type=f.file_type,
            file_size=f.file_size,
            image_data=f.image_data if include_image else None,
            created_at=f.created_at,
        )
