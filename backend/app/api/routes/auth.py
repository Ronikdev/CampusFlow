from fastapi import APIRouter, Depends, HTTPException, status
from app.core.security import get_current_user
from app.db.supabase_client import supabase_admin, supabase_public
from app.models.schemas import LoginRequest, RegisterRequest

router = APIRouter(prefix="/auth", tags=["Authentification"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest):
    """Inscrit un nouvel utilisateur (Apprenant ou Formateur) via Supabase Auth."""
    try:
        res = supabase_public.auth.sign_up(
            {
                "email": payload.email,
                "password": payload.password,
                "options": {
                    "data": {
                        "full_name": payload.full_name,
                        "role": payload.role,
                        "faculty": payload.faculty,
                        "level": payload.level,
                        "phone": payload.phone,
                    }
                },
            }
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Échec de l'inscription : {exc}",
        )

    if not res.user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Impossible de créer le compte.",
        )

    return {
        "user_id": res.user.id,
        "email": res.user.email,
        "role": payload.role,
        "session_active": res.session is not None,
        "access_token": res.session.access_token if res.session else None,
    }


@router.post("/login")
def login(payload: LoginRequest):
    """Connecte un utilisateur et retourne son token JWT d'accès."""
    try:
        res = supabase_public.auth.sign_in_with_password(
            {"email": payload.email, "password": payload.password}
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Identifiants incorrects.",
        )

    if not res.session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session non active. Vérifiez votre e-mail si nécessaire.",
        )

    return {
        "access_token": res.session.access_token,
        "token_type": "bearer",
        "user": {
            "id": res.user.id,
            "email": res.user.email,
        },
    }


@router.get("/me")
def get_me(current_user: dict = Depends(get_current_user)):
    """Retourne le profil complet de l'utilisateur authentifié."""
    return current_user