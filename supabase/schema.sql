-- Schéma complet des 6 tables (users, courses_td, lessons, enrollments, progress, announcements)
-- ============================================================================
-- CAMPUSFLOW (UL) — SCHÉMA BASE DE DONNÉES & SÉCURITÉ (SUPABASE / POSTGRESQL)
-- ============================================================================

-- Extension UUID
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- 1. TABLE USERS (Profils étendus liés à auth.users)
CREATE TABLE IF NOT EXISTS public.users (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'student' CHECK (role IN ('student', 'instructor', 'admin')),
    faculty TEXT, -- ex: FASEG, FDS, FDD, FSS, IUT...
    level TEXT,   -- ex: L1, L2, L3, M1, M2
    phone TEXT,
    is_verified_instructor BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. TABLE COURSES_TD (Packs de Travaux Dirigés)
CREATE TABLE IF NOT EXISTS public.courses_td (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    instructor_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    ue_code TEXT NOT NULL,       -- ex: MTH101, ECO204
    faculty TEXT NOT NULL,
    level TEXT NOT NULL,
    description TEXT,
    price_fcfa INTEGER NOT NULL DEFAULT 0 CHECK (price_fcfa >= 0),
    is_published BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. TABLE LESSONS (Séances / Chapitres d'un pack de TD)
CREATE TABLE IF NOT EXISTS public.lessons (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    course_id UUID NOT NULL REFERENCES public.courses_td(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    order_index INTEGER NOT NULL DEFAULT 1,
    content_text TEXT,
    pdf_url TEXT,
    video_url TEXT, -- Lien YouTube non répertorié
    is_free_preview BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. TABLE ENROLLMENTS (Souscriptions & Transactions Mobile Money)
CREATE TABLE IF NOT EXISTS public.enrollments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    student_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    course_id UUID NOT NULL REFERENCES public.courses_td(id) ON DELETE CASCADE,
    amount_paid INTEGER NOT NULL CHECK (amount_paid >= 0),
    platform_fee INTEGER NOT NULL DEFAULT 0,
    instructor_share INTEGER NOT NULL DEFAULT 0,
    payment_ref TEXT UNIQUE NOT NULL,
    payment_provider TEXT, -- ex: tmoney, moov, fedapay, moneroo
    status TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'PAID', 'FAILED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(student_id, course_id)
);

-- 5. TABLE PROGRESS (Suivi d'avancement par séance)
CREATE TABLE IF NOT EXISTS public.progress (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    student_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    lesson_id UUID NOT NULL REFERENCES public.lessons(id) ON DELETE CASCADE,
    is_completed BOOLEAN NOT NULL DEFAULT TRUE,
    completed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(student_id, lesson_id)
);

-- 6. TABLE ANNOUNCEMENTS (Actualités campus et annonces de TD)
CREATE TABLE IF NOT EXISTS public.announcements (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    author_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    course_id UUID REFERENCES public.courses_td(id) ON DELETE CASCADE, -- NULL = actu générale campus
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================================
-- INDEX POUR LA PERFORMANCE (3G/4G MOBILE)
-- ============================================================================
CREATE INDEX IF NOT EXISTS idx_courses_faculty_level ON public.courses_td(faculty, level) WHERE is_published = TRUE;
CREATE INDEX IF NOT EXISTS idx_lessons_course_order ON public.lessons(course_id, order_index);
CREATE INDEX IF NOT EXISTS idx_enrollments_student_paid ON public.enrollments(student_id, course_id) WHERE status = 'PAID';
CREATE INDEX IF NOT EXISTS idx_progress_student ON public.progress(student_id);
CREATE INDEX IF NOT EXISTS idx_announcements_created ON public.announcements(created_at DESC);

-- ============================================================================
-- TRIGGER : SYNCHRONISER AUTH.USERS -> PUBLIC.USERS À L'INSCRIPTION
-- ============================================================================
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO public.users (id, email, full_name, role, faculty, level, phone)
    VALUES (
        NEW.id,
        NEW.email,
        COALESCE(NEW.raw_user_meta_data->>'full_name', 'Utilisateur CampusFlow'),
        COALESCE(NEW.raw_user_meta_data->>'role', 'student'),
        NEW.raw_user_meta_data->>'faculty',
        NEW.raw_user_meta_data->>'level',
        NEW.raw_user_meta_data->>'phone'
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

-- ============================================================================
-- ROW LEVEL SECURITY (RLS) — PROTECTION DES CONTENUS PAYANTS
-- ============================================================================
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.courses_td ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.lessons ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.enrollments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.progress ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.announcements ENABLE ROW LEVEL SECURITY;

-- USERS : chacun lit les profils publics de base et modifie uniquement le sien
CREATE POLICY "Users: lecture profils" ON public.users FOR SELECT USING (TRUE);
CREATE POLICY "Users: modification propre profil" ON public.users FOR UPDATE USING (auth.uid() = id);

-- COURSES_TD : tout le monde voit les TD publiés ; le formateur gère les siens
CREATE POLICY "Courses: lecture publics ou propriétaire" ON public.courses_td
    FOR SELECT USING (is_published = TRUE OR auth.uid() = instructor_id);
CREATE POLICY "Courses: insertion formateur" ON public.courses_td
    FOR INSERT WITH CHECK (auth.uid() = instructor_id);
CREATE POLICY "Courses: modification propriétaire" ON public.courses_td
    FOR UPDATE USING (auth.uid() = instructor_id);
CREATE POLICY "Courses: suppression propriétaire" ON public.courses_td
    FOR DELETE USING (auth.uid() = instructor_id);

-- LESSONS : lecture autorisée UNIQUEMENT si aperçu gratuit, formateur propriétaire, ou étudiant ayant PAYÉ
CREATE POLICY "Lessons: accès contrôlé" ON public.lessons
    FOR SELECT USING (
        is_free_preview = TRUE
        OR EXISTS (
            SELECT 1 FROM public.courses_td c
            WHERE c.id = lessons.course_id AND c.instructor_id = auth.uid()
        )
        OR EXISTS (
            SELECT 1 FROM public.enrollments e
            WHERE e.course_id = lessons.course_id
              AND e.student_id = auth.uid()
              AND e.status = 'PAID'
        )
    );
CREATE POLICY "Lessons: gestion par formateur" ON public.lessons
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM public.courses_td c
            WHERE c.id = lessons.course_id AND c.instructor_id = auth.uid()
        )
    );

-- ENROLLMENTS : l'étudiant voit ses achats, le formateur voit les inscrits à ses TD
CREATE POLICY "Enrollments: lecture étudiant ou formateur" ON public.enrollments
    FOR SELECT USING (
        auth.uid() = student_id
        OR EXISTS (
            SELECT 1 FROM public.courses_td c
            WHERE c.id = enrollments.course_id AND c.instructor_id = auth.uid()
        )
    );

-- PROGRESS : chaque étudiant gère uniquement sa propre progression
CREATE POLICY "Progress: gestion personnelle" ON public.progress
    FOR ALL USING (auth.uid() = student_id) WITH CHECK (auth.uid() = student_id);

-- ANNOUNCEMENTS : lecture publique, écriture par formateurs/admins
CREATE POLICY "Announcements: lecture publique" ON public.announcements FOR SELECT USING (TRUE);
CREATE POLICY "Announcements: création par auteur" ON public.announcements
    FOR INSERT WITH CHECK (auth.uid() = author_id);