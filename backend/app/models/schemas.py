# Modèles Pydantic (User, CourseTD, Lesson, Enrollment, Progress, Announcement)
from typing import Optional
from pydantic import BaseModel, Field


class CourseTDCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=160)
    ue_code: str = Field(..., min_length=2, max_length=30)
    faculty: str = Field(..., min_length=2, max_length=60)
    level: str = Field(..., min_length=2, max_length=20)
    description: Optional[str] = None
    price_fcfa: int = Field(default=0, ge=0)
    is_published: bool = False


class CourseTDUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=160)
    ue_code: Optional[str] = Field(default=None, min_length=2, max_length=30)
    faculty: Optional[str] = Field(default=None, min_length=2, max_length=60)
    level: Optional[str] = Field(default=None, min_length=2, max_length=20)
    description: Optional[str] = None
    price_fcfa: Optional[int] = Field(default=None, ge=0)
    is_published: Optional[bool] = None


class LessonCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=160)
    order_index: int = Field(default=1, ge=1)
    content_text: Optional[str] = None
    pdf_url: Optional[str] = None
    video_url: Optional[str] = None
    is_free_preview: bool = False

class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=120)
    role: str = Field(default="student", pattern="^(student|instructor)$")
    faculty: Optional[str] = None
    level: Optional[str] = None
    phone: Optional[str] = None


class LoginRequest(BaseModel):
    email: str
    password: str


class ProgressUpdateRequest(BaseModel):
    lesson_id: str
    is_completed: bool = True


class AnnouncementCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=160)
    body: str = Field(..., min_length=3)
    course_id: Optional[str] = None