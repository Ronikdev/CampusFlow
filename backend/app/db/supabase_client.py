# Initialisation du client Supabase
from supabase import create_client, Client
from app.core.config import settings

# Client administrateur côté serveur (bypass RLS pour les webhooks & vérifications internes)
supabase_admin: Client = create_client(
    settings.SUPABASE_URL,
    settings.SUPABASE_SERVICE_ROLE_KEY,
)

# Client standard (respecte les politiques RLS)
supabase_public: Client = create_client(
    settings.SUPABASE_URL,
    settings.SUPABASE_ANON_KEY,
)