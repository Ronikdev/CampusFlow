# Routes CRUD des packs de TD et séances (avec contrôle d'accès PAID)
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from app.core.security import get_current_user, require_role
from app.db.supabase_client import supabase_admin
from app.models.schemas import CourseTDCreate, CourseTDUpdate, LessonCreate

router = APIRouter(prefix="/courses", tags=["TD & Séances"])


@router.get("")
def list_courses(
    faculty: Optional[str] = Query(default=None),
    level: Optional[str] = Query(default=None),
    ue_code: Optional[str] = Query(default=None),
):
    """Liste les packs de TD publiés avec filtres optionnels."""
    query = supabase_admin.table("courses_td").select("*").eq("is_published", True)
    if faculty:
        query = query.ilike("faculty", f"%{faculty}%")
    if level:
        query = query.ilike("level", f"%{level}%")
    if ue_code:
        query = query.ilike("ue_code", f"%{ue_code}%")

    response = query.order("created_at", desc=True).execute()
    return {"items": response.data or []}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_course(
    payload: CourseTDCreate,
    current_user: dict = Depends(require_role("instructor", "admin")),
):
    """Crée un nouveau pack de TD (réservé aux formateurs et admins)."""
    data = payload.model_dump()
    data["instructor_id"] = current_user["id"]

    result = supabase_admin.table("courses_td").insert(data).execute()
    if not result.data:
        raise HTTPException(status_code=500, detail="Impossible de créer le TD.")
    return result.data[0]


@router.patch("/{course_id}")
def update_course(
    course_id: str,
    payload: CourseTDUpdate,
    current_user: dict = Depends(require_role("instructor", "admin")),
):
    """Modifie un pack de TD appartenant au formateur connecté."""
    existing = (
        supabase_admin.table("courses_td")
        .select("*")
        .eq("id", course_id)
        .single()
        .execute()
    )
    if not existing.data:
        raise HTTPException(status_code=404, detail="TD introuvable.")

    if (
        existing.data["instructor_id"] != current_user["id"]
        and current_user["role"] != "admin"
    ):
        raise HTTPException(status_code=403, detail="Modification non autorisée.")

    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not updates:
        return existing.data

    updated = (
        supabase_admin.table("courses_td")
        .update(updates)
        .eq("id", course_id)
        .execute()
    )
    return updated.data[0]


@router.post("/{course_id}/lessons", status_code=status.HTTP_201_CREATED)
def add_lesson(
    course_id: str,
    payload: LessonCreate,
    current_user: dict = Depends(require_role("instructor", "admin")),
):
    """Ajoute une séance à un pack de TD appartenant au formateur."""
    course = (
        supabase_admin.table("courses_td")
        .select("id, instructor_id")
        .eq("id", course_id)
        .single()
        .execute()
    )
    if not course.data:
        raise HTTPException(status_code=404, detail="TD introuvable.")

    if (
        course.data["instructor_id"] != current_user["id"]
        and current_user["role"] != "admin"
    ):
        raise HTTPException(status_code=403, detail="Ajout de séance non autorisé.")

    lesson_data = payload.model_dump()
    lesson_data["course_id"] = course_id

    created = supabase_admin.table("lessons").insert(lesson_data).execute()
    if not created.data:
        raise HTTPException(status_code=500, detail="Impossible d'ajouter la séance.")
    return created.data[0]


@router.get("/{course_id}/lessons")
def get_course_lessons(
    course_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Retourne les séances d'un TD en masquant les ressources privées si non payé."""
    course = (
        supabase_admin.table("courses_td")
        .select("*")
        .eq("id", course_id)
        .single()
        .execute()
    )
    if not course.data:
        raise HTTPException(status_code=404, detail="TD introuvable.")

    is_owner_or_admin = (
        course.data["instructor_id"] == current_user["id"]
        or current_user["role"] == "admin"
    )

    has_paid = False
    if not is_owner_or_admin:
        enrollment = (
            supabase_admin.table("enrollments")
            .select("id")
            .eq("course_id", course_id)
            .eq("student_id", current_user["id"])
            .eq("status", "PAID")
            .execute()
        )
        has_paid = bool(enrollment.data)

    lessons_res = (
        supabase_admin.table("lessons")
        .select("*")
        .eq("course_id", course_id)
        .order("order_index")
        .execute()
    )

    sanitized_lessons = []
    for lesson in lessons_res.data or []:
        if is_owner_or_admin or has_paid or lesson.get("is_free_preview"):
            sanitized_lessons.append({**lesson, "is_locked": False})
        else:
            sanitized_lessons.append(
                {
                    "id": lesson["id"],
                    "course_id": lesson["course_id"],
                    "title": lesson["title"],
                    "order_index": lesson["order_index"],
                    "is_free_preview": lesson["is_free_preview"],
                    "content_text": None,
                    "pdf_url": None,
                    "video_url": None,
                    "is_locked": True,
                }
            )

    return {"course_id": course_id, "has_full_access": is_owner_or_admin or has_paid, "lessons": sanitized_lessons}