# Routes de suivi de progression des apprenants
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from app.core.security import get_current_user, require_role
from app.db.supabase_client import supabase_admin
from app.models.schemas import ProgressUpdateRequest

router = APIRouter(prefix="/progress", tags=["Progression"])


@router.post("/toggle")
def toggle_lesson_progress(
    payload: ProgressUpdateRequest,
    current_user: dict = Depends(require_role("student")),
):
    """Marque ou démarque une séance comme terminée pour l'apprenant connecté."""
    lesson_res = (
        supabase_admin.table("lessons")
        .select("id, course_id")
        .eq("id", payload.lesson_id)
        .single()
        .execute()
    )
    if not lesson_res.data:
        raise HTTPException(status_code=404, detail="Séance introuvable.")

    course_id = lesson_res.data["course_id"]
    enrollment = (
        supabase_admin.table("enrollments")
        .select("id")
        .eq("student_id", current_user["id"])
        .eq("course_id", course_id)
        .eq("status", "PAID")
        .execute()
    )
    if not enrollment.data:
        raise HTTPException(
            status_code=403,
            detail="Vous devez être inscrit à ce pack de TD pour enregistrer votre progression.",
        )

    record = {
        "student_id": current_user["id"],
        "lesson_id": payload.lesson_id,
        "is_completed": payload.is_completed,
        "completed_at": datetime.now(timezone.utc).isoformat() if payload.is_completed else None,
    }
    res = (
        supabase_admin.table("progress")
        .upsert(record, on_conflict="student_id,lesson_id")
        .execute()
    )
    return res.data[0] if res.data else record


@router.get("/course/{course_id}")
def get_course_progress(
    course_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Calcule le pourcentage de progression de l'utilisateur sur un pack de TD."""
    lessons_res = (
        supabase_admin.table("lessons")
        .select("id")
        .eq("course_id", course_id)
        .execute()
    )
    lesson_ids = [item["id"] for item in (lessons_res.data or [])]
    total_lessons = len(lesson_ids)

    if total_lessons == 0:
        return {"course_id": course_id, "completed_count": 0, "total_lessons": 0, "percentage": 0}

    progress_res = (
        supabase_admin.table("progress")
        .select("lesson_id, is_completed")
        .eq("student_id", current_user["id"])
        .in_("lesson_id", lesson_ids)
        .eq("is_completed", True)
        .execute()
    )
    completed_count = len(progress_res.data or [])
    percentage = round((completed_count / total_lessons) * 100)

    return {
        "course_id": course_id,
        "completed_count": completed_count,
        "total_lessons": total_lessons,
        "percentage": percentage,
    }