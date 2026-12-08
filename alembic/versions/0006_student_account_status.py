"""Expose administrator-safe account projections."""

from alembic import op

revision = "0006_student_account_status"
down_revision = "0005_multi_user"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute(
        """
        CREATE FUNCTION public.app_student_account_status()
        RETURNS TABLE(student_id integer, has_account boolean)
        LANGUAGE plpgsql STABLE SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
        BEGIN
            IF current_setting('pilates.server_request', true) IS DISTINCT FROM '1'
               OR NOT public.app_is_admin() THEN
                RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501';
            END IF;
            RETURN QUERY
            SELECT a.student_id, (a.auth_user_id IS NOT NULL AND a.active)
            FROM public.application_accounts AS a
            WHERE a.role = 'student' AND a.student_id IS NOT NULL;
        END
        $$
        """
    )
    op.execute("REVOKE ALL ON FUNCTION public.app_student_account_status() FROM PUBLIC")
    op.execute(
        "GRANT EXECUTE ON FUNCTION public.app_student_account_status() TO authenticated"
    )
    op.execute(
        """
        CREATE FUNCTION public.app_export_accounts()
        RETURNS TABLE(
            id text,
            student_id integer,
            email text,
            role text,
            active boolean,
            must_change_password boolean,
            created_at timestamptz
        )
        LANGUAGE plpgsql STABLE SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
        BEGIN
            IF current_setting('pilates.server_request', true) IS DISTINCT FROM '1'
               OR NOT public.app_is_admin() THEN
                RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501';
            END IF;
            RETURN QUERY
            SELECT a.id::text, a.student_id, a.email::text, a.role::text, a.active,
                   a.must_change_password, a.created_at
            FROM public.application_accounts AS a
            ORDER BY a.id;
        END
        $$
        """
    )
    op.execute("REVOKE ALL ON FUNCTION public.app_export_accounts() FROM PUBLIC")
    op.execute(
        "GRANT EXECUTE ON FUNCTION public.app_export_accounts() TO authenticated"
    )


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute("DROP FUNCTION IF EXISTS public.app_export_accounts()")
    op.execute("DROP FUNCTION IF EXISTS public.app_student_account_status()")
