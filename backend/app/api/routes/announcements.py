# Routes du fil d'actualités campus et TD
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from app.core.security import require_role
from app.db.supabase_client import supabase_admin
from app.models.schemas import AnnouncementCreate

router = APIRouter(prefix="/announcements", tags=["Actualités Campus & TD"])


@router.get("")
def list_announcements(course_id: Optional[str] = Query(default=None)):
    """Liste les actualités générales du campus ou liées à un TD précis."""
    query = supabase_admin.table("announcements").select("*")
    if course_id:
        query = query.eq("course_id", course_id)
    res = query.order("created_at", desc=True).execute()
    return {"items": res.data or []}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_announcement(
    payload: AnnouncementCreate,
    current_user: dict = Depends(require_role("instructor", "admin")),
):
    """Publie une actualité (formateur ou admin)."""
    data = payload.model_dump()
    data["author_id"] = current_user["id"]

    res = supabase_admin.table("announcements").insert(data).execute()
    if not res.data:
        raise HTTPException(status_code=500, detail="Impossible de publier l'actualité.")
    return res.data[0]