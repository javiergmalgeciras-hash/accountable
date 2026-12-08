"""Resolve application identity from backend-verified transaction claims."""

from alembic import op

revision = "0007_verified_request_identity"
down_revision = "0006_student_account_status"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return

    op.execute("SET LOCAL check_function_bodies = on")
    op.execute(
        """
        CREATE FUNCTION public.app_verified_auth_user_id()
        RETURNS uuid
        LANGUAGE plpgsql STABLE SECURITY INVOKER
        SET search_path = pg_catalog
        AS $$
        DECLARE
            claims_text text;
            subject_text text;
        BEGIN
            IF pg_catalog.current_setting('pilates.server_request', true)
               IS DISTINCT FROM '1' THEN
                RETURN NULL;
            END IF;

            claims_text := pg_catalog.current_setting(
                'request.jwt.claims', true
            );
            IF claims_text IS NULL OR claims_text = '' THEN
                RETURN NULL;
            END IF;

            subject_text := claims_text::jsonb ->> 'sub';
            IF subject_text IS NULL OR subject_text = '' THEN
                RETURN NULL;
            END IF;

            RETURN subject_text::uuid;
        EXCEPTION
            WHEN invalid_text_representation THEN
                RETURN NULL;
        END
        $$
        """
    )
    op.execute("REVOKE ALL ON FUNCTION public.app_verified_auth_user_id() FROM PUBLIC")
    op.execute(
        "REVOKE ALL ON FUNCTION public.app_verified_auth_user_id() "
        "FROM anon, authenticated, pilates_app"
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION public.app_lookup_account(p_auth_user_id text)
        RETURNS TABLE(id text, auth_user_id text, student_id integer, email text,
                      role text, active boolean, must_change_password boolean)
        LANGUAGE sql STABLE SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
            SELECT a.id, a.auth_user_id, a.student_id, a.email,
                   a.role, a.active, a.must_change_password
            FROM public.application_accounts AS a
            WHERE a.auth_user_id = p_auth_user_id
              AND current_setting('pilates.server_request', true) = '1'
              AND p_auth_user_id = public.app_verified_auth_user_id()::text
        $$
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION public.app_is_admin()
        RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
            SELECT EXISTS (
                SELECT 1 FROM public.application_accounts AS a
                WHERE a.auth_user_id = public.app_verified_auth_user_id()::text
                  AND current_setting('pilates.server_request', true) = '1'
                  AND a.role = 'administrator' AND a.active
                  AND NOT a.must_change_password
            )
        $$
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION public.app_student_id()
        RETURNS integer LANGUAGE sql STABLE SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
            SELECT a.student_id FROM public.application_accounts AS a
            WHERE a.auth_user_id = public.app_verified_auth_user_id()::text
              AND current_setting('pilates.server_request', true) = '1'
              AND a.role = 'student' AND a.active
              AND NOT a.must_change_password
        $$
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION
            public.app_complete_initial_password_change(p_auth_user_id text)
        RETURNS void LANGUAGE plpgsql SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
        BEGIN
            IF current_setting('pilates.server_request', true) IS DISTINCT FROM '1'
               OR public.app_verified_auth_user_id()::text
                    IS DISTINCT FROM p_auth_user_id THEN
                RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501';
            END IF;
            UPDATE public.application_accounts
            SET must_change_password = false
            WHERE auth_user_id = p_auth_user_id AND active AND must_change_password;
            IF NOT FOUND THEN
                RAISE EXCEPTION 'account unavailable' USING ERRCODE = '42501';
            END IF;
        END
        $$
        """
    )


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    raise RuntimeError(
        "La revisión 0007 es solo hacia delante: volver a 0006 restauraría "
        "las llamadas a auth.uid() que no son compatibles con el rol de "
        "migración de Supabase administrado."
    )
