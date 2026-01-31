#app\schemas\audio.py
"""
Pydantic-схемы для работы с аудиофайлами.
"""

from pydantic import BaseModel

from app.models.audio import AudioType


class AudioBase(BaseModel):
    painting_id: int
    language: str
    s3_path: str
    type: AudioType

class AudioCreate(AudioBase):
    pass

class AudioRead(AudioBase):
    id: int

    class Config:
        from_attributes = True
