"""Add accounts, recovery policy snapshots, audit history and RLS."""

from datetime import UTC, datetime

import sqlalchemy as sa

from alembic import op
from backend.app.phones import normalize_phone

revision = "0005_multi_user"
down_revision = "0004_session_tags"
branch_labels = None
depends_on = None


def _normalize_existing_phones() -> None:
    connection = op.get_bind()
    rows = connection.execute(
        sa.text("SELECT id, phone FROM students ORDER BY id")
    ).all()
    for student_id, phone in rows:
        try:
            normalized = normalize_phone(phone or "")
        except Exception as exc:
            raise RuntimeError(
                f"No se puede migrar el teléfono del alumno {student_id}; revisa el preflight."
            ) from exc
        connection.execute(
            sa.text("UPDATE students SET phone = :phone WHERE id = :student_id"),
            {"phone": normalized, "student_id": student_id},
        )


def _add_postgres_policies() -> None:
    op.execute(
        """
        CREATE FUNCTION public.app_lookup_account(p_auth_user_id text)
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
              AND p_auth_user_id = auth.uid()::text
        $$
        """
    )
    op.execute(
        """
        CREATE FUNCTION public.app_is_admin()
        RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
            SELECT EXISTS (
                SELECT 1 FROM public.application_accounts AS a
                WHERE a.auth_user_id = auth.uid()::text
                  AND current_setting('pilates.server_request', true) = '1'
                  AND a.role = 'administrator' AND a.active
                  AND NOT a.must_change_password
            )
        $$
        """
    )
    op.execute(
        """
        CREATE FUNCTION public.app_student_id()
        RETURNS integer LANGUAGE sql STABLE SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
            SELECT a.student_id FROM public.application_accounts AS a
            WHERE a.auth_user_id = auth.uid()::text
              AND current_setting('pilates.server_request', true) = '1'
              AND a.role = 'student' AND a.active
              AND NOT a.must_change_password
        $$
        """
    )
    op.execute(
        """
        CREATE FUNCTION public.app_session_occupancy(p_session_id integer)
        RETURNS TABLE(occupied integer, capacity integer)
        LANGUAGE sql STABLE SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
            SELECT (
                (SELECT count(*) FROM public.session_students AS ss
                 WHERE ss.session_id = s.id)
                - (SELECT count(*) FROM public.absences AS a
                   WHERE a.session_id = s.id AND a.status = 'accepted')
                + (SELECT count(*) FROM public.recoveries AS r
                   WHERE r.session_id = s.id AND r.status = 'confirmed')
            )::integer, s.capacity
            FROM public.sessions AS s
            WHERE s.id = p_session_id
              AND current_setting('pilates.server_request', true) = '1'
              AND (public.app_is_admin() OR public.app_student_id() IS NOT NULL)
        $$
        """
    )
    op.execute(
        """
        CREATE FUNCTION public.app_lock_session(p_session_id integer)
        RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
        DECLARE locked_id integer;
        BEGIN
            IF current_setting('pilates.server_request', true) IS DISTINCT FROM '1'
               OR (NOT public.app_is_admin() AND public.app_student_id() IS NULL) THEN
                RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501';
            END IF;
            SELECT id INTO locked_id FROM public.sessions
            WHERE id = p_session_id FOR UPDATE;
            RETURN locked_id IS NOT NULL;
        END
        $$
        """
    )
    op.execute(
        """
        CREATE FUNCTION public.app_create_student_account(
            p_account_id text, p_auth_user_id text, p_student_id integer, p_email text
        ) RETURNS text LANGUAGE plpgsql SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
        BEGIN
            IF current_setting('pilates.server_request', true) IS DISTINCT FROM '1'
               OR NOT public.app_is_admin() THEN
                RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501';
            END IF;
            IF NOT EXISTS (SELECT 1 FROM public.students WHERE id = p_student_id AND active) THEN
                RAISE EXCEPTION 'student unavailable' USING ERRCODE = '23503';
            END IF;
            INSERT INTO public.application_accounts
                (id, auth_user_id, student_id, email, role, active,
                 must_change_password, created_at)
            VALUES
                (p_account_id, p_auth_user_id, p_student_id, lower(p_email), 'student',
                 true, true, now());
            RETURN p_account_id;
        END
        $$
        """
    )
    op.execute(
        """
        CREATE FUNCTION public.app_link_restored_student_account(
            p_auth_user_id text, p_student_id integer, p_email text
        ) RETURNS text LANGUAGE plpgsql SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
        DECLARE account_id text;
        BEGIN
            IF current_setting('pilates.server_request', true) IS DISTINCT FROM '1'
               OR NOT public.app_is_admin() THEN
                RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501';
            END IF;
            SELECT id INTO account_id FROM public.application_accounts
            WHERE student_id = p_student_id FOR UPDATE;
            IF NOT FOUND THEN
                RETURN NULL;
            END IF;
            IF NOT EXISTS (
                SELECT 1 FROM public.application_accounts
                WHERE id = account_id AND role = 'student'
                  AND auth_user_id IS NULL AND NOT active
                  AND email = lower(p_email)
            ) OR NOT EXISTS (
                SELECT 1 FROM public.students
                WHERE id = p_student_id AND active
            ) THEN
                RAISE EXCEPTION 'restored account mismatch' USING ERRCODE = '23514';
            END IF;
            UPDATE public.application_accounts
            SET auth_user_id = p_auth_user_id, active = true,
                must_change_password = true
            WHERE id = account_id AND auth_user_id IS NULL AND NOT active;
            IF NOT FOUND THEN
                RAISE EXCEPTION 'restored account changed' USING ERRCODE = '40001';
            END IF;
            RETURN account_id;
        END
        $$
        """
    )
    op.execute(
        """
        CREATE FUNCTION public.app_complete_initial_password_change(p_auth_user_id text)
        RETURNS void LANGUAGE plpgsql SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
        BEGIN
            IF current_setting('pilates.server_request', true) IS DISTINCT FROM '1'
               OR auth.uid()::text IS DISTINCT FROM p_auth_user_id THEN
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
    op.execute(
        """
        CREATE FUNCTION public.app_deactivate_student_account(p_student_id integer)
        RETURNS text LANGUAGE plpgsql SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
        DECLARE auth_id text;
        BEGIN
            IF current_setting('pilates.server_request', true) IS DISTINCT FROM '1'
               OR NOT public.app_is_admin() THEN
                RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501';
            END IF;
            UPDATE public.application_accounts
            SET active = false
            WHERE student_id = p_student_id
            RETURNING auth_user_id INTO auth_id;
            RETURN auth_id;
        END
        $$
        """
    )
    op.execute("REVOKE ALL ON FUNCTION public.app_lookup_account(text) FROM PUBLIC")
    op.execute("REVOKE ALL ON FUNCTION public.app_is_admin() FROM PUBLIC")
    op.execute("REVOKE ALL ON FUNCTION public.app_student_id() FROM PUBLIC")
    op.execute(
        "REVOKE ALL ON FUNCTION public.app_session_occupancy(integer) FROM PUBLIC"
    )
    op.execute("REVOKE ALL ON FUNCTION public.app_lock_session(integer) FROM PUBLIC")
    op.execute(
        "REVOKE ALL ON FUNCTION public.app_create_student_account(text, text, integer, text) FROM PUBLIC"
    )
    op.execute(
        "REVOKE ALL ON FUNCTION public.app_link_restored_student_account(text, integer, text) FROM PUBLIC"
    )
    op.execute(
        "REVOKE ALL ON FUNCTION public.app_complete_initial_password_change(text) FROM PUBLIC"
    )
    op.execute(
        "REVOKE ALL ON FUNCTION public.app_deactivate_student_account(integer) FROM PUBLIC"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION public.app_lookup_account(text) TO authenticated"
    )
    op.execute("GRANT EXECUTE ON FUNCTION public.app_is_admin() TO authenticated")
    op.execute("GRANT EXECUTE ON FUNCTION public.app_student_id() TO authenticated")
    op.execute(
        "GRANT EXECUTE ON FUNCTION public.app_session_occupancy(integer) TO authenticated"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION public.app_lock_session(integer) TO authenticated"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION public.app_create_student_account(text, text, integer, text) TO authenticated"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION public.app_link_restored_student_account(text, integer, text) TO authenticated"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION public.app_complete_initial_password_change(text) TO authenticated"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION public.app_deactivate_student_account(integer) TO authenticated"
    )

    business_tables = (
        "students",
        "groups",
        "group_weekly_schedules",
        "group_students",
        "sessions",
        "session_students",
        "absences",
        "recovery_policy",
        "recovery_entitlements",
        "recoveries",
        "calendar_days",
        "audit_events",
    )
    for table_name in business_tables:
        op.execute(f'ALTER TABLE public."{table_name}" ENABLE ROW LEVEL SECURITY')
        op.execute(
            f'REVOKE ALL ON TABLE public."{table_name}" '
            "FROM PUBLIC, anon, pilates_app, authenticated"
        )
        op.execute(
            f'GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public."{table_name}" TO authenticated'
        )
    op.execute("ALTER TABLE public.application_accounts ENABLE ROW LEVEL SECURITY")
    op.execute(
        "REVOKE ALL ON TABLE public.application_accounts FROM PUBLIC, anon, authenticated, pilates_app"
    )
    op.execute("GRANT SELECT, INSERT ON TABLE public.audit_events TO authenticated")
    op.execute("REVOKE UPDATE, DELETE ON TABLE public.audit_events FROM authenticated")
    op.execute(
        "REVOKE ALL ON ALL SEQUENCES IN SCHEMA public "
        "FROM PUBLIC, anon, pilates_app, authenticated"
    )
    op.execute("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO authenticated")
    op.execute(
        "REVOKE ALL ON SCHEMA public FROM PUBLIC, anon, authenticated, pilates_app"
    )
    op.execute("GRANT USAGE ON SCHEMA public TO authenticated")

    read_policies = {
        "students": "public.app_is_admin() OR id = public.app_student_id()",
        "groups": "public.app_is_admin() OR public.app_student_id() IS NOT NULL",
        "group_weekly_schedules": "public.app_is_admin() OR public.app_student_id() IS NOT NULL",
        "group_students": "public.app_is_admin() OR student_id = public.app_student_id()",
        "sessions": "public.app_is_admin() OR public.app_student_id() IS NOT NULL",
        "session_students": "public.app_is_admin() OR student_id = public.app_student_id()",
        "absences": "public.app_is_admin() OR student_id = public.app_student_id()",
        "recovery_policy": "public.app_is_admin() OR public.app_student_id() IS NOT NULL",
        "recovery_entitlements": "public.app_is_admin() OR EXISTS (SELECT 1 FROM public.absences a WHERE a.id = recovery_entitlements.absence_id AND a.student_id = public.app_student_id())",
        "recoveries": "public.app_is_admin() OR EXISTS (SELECT 1 FROM public.absences a WHERE a.id = recoveries.absence_id AND a.student_id = public.app_student_id())",
        "calendar_days": "public.app_is_admin() OR public.app_student_id() IS NOT NULL",
        "audit_events": "public.app_is_admin()",
    }
    for table_name, expression in read_policies.items():
        op.execute(
            f'CREATE POLICY "{table_name}_read" ON public."{table_name}" '
            f"FOR SELECT USING ({expression})"
        )
        op.execute(
            f'CREATE POLICY "{table_name}_admin_write" ON public."{table_name}" '
            "FOR ALL USING (public.app_is_admin()) WITH CHECK (public.app_is_admin())"
        )
        op.execute(
            f'CREATE POLICY "{table_name}_server_request" ON public."{table_name}" '
            "AS RESTRICTIVE FOR ALL "
            "USING (current_setting('pilates.server_request', true) = '1') "
            "WITH CHECK (current_setting('pilates.server_request', true) = '1')"
        )
    op.execute(
        "CREATE POLICY absences_student_insert ON public.absences "
        "FOR INSERT WITH CHECK (student_id = public.app_student_id())"
    )
    op.execute(
        "CREATE POLICY entitlements_student_insert ON public.recovery_entitlements "
        "FOR INSERT WITH CHECK (EXISTS (SELECT 1 FROM public.absences a "
        "WHERE a.id = absence_id AND a.student_id = public.app_student_id()))"
    )
    op.execute(
        "CREATE POLICY entitlements_student_consume ON public.recovery_entitlements "
        "FOR UPDATE USING (status = 'available' AND EXISTS ("
        "SELECT 1 FROM public.absences a WHERE a.id = absence_id "
        "AND a.student_id = public.app_student_id())) WITH CHECK ("
        "(status IN ('available', 'consumed') OR "
        "(status = 'expired' AND expires_on < CURRENT_DATE)) AND EXISTS ("
        "SELECT 1 FROM public.absences a WHERE a.id = absence_id "
        "AND a.student_id = public.app_student_id()))"
    )
    op.execute("REVOKE UPDATE ON TABLE public.recovery_entitlements FROM authenticated")
    op.execute(
        "GRANT UPDATE (status) ON TABLE public.recovery_entitlements TO authenticated"
    )
    op.execute(
        "CREATE POLICY recoveries_student_insert ON public.recoveries "
        "FOR INSERT WITH CHECK (EXISTS (SELECT 1 FROM public.absences a "
        "WHERE a.id = absence_id AND a.student_id = public.app_student_id()))"
    )


def upgrade() -> None:
    _normalize_existing_phones()
    dialect = op.get_bind().dialect.name
    batch_recreate = "always" if dialect == "sqlite" else "auto"
    normalized_name_constraint = (
        "students_normalized_name_key"
        if dialect == "postgresql"
        else "uq_students_normalized_name"
    )

    naming_convention = {"uq": "uq_%(table_name)s_%(column_0_name)s"}
    with op.batch_alter_table(
        "students", recreate=batch_recreate, naming_convention=naming_convention
    ) as batch:
        batch.drop_constraint(normalized_name_constraint, type_="unique")
        batch.alter_column("phone", existing_type=sa.String(length=40), nullable=False)
        batch.create_unique_constraint("uq_students_phone", ["phone"])

    with op.batch_alter_table("groups", recreate=batch_recreate) as batch:
        batch.add_column(sa.Column("end_date", sa.Date(), nullable=True))
        batch.add_column(sa.Column("one_off_date", sa.Date(), nullable=True))
        batch.add_column(
            sa.Column(
                "class_type",
                sa.String(length=16),
                nullable=False,
                server_default="group",
            )
        )
    op.execute("UPDATE groups SET class_type = 'individual' WHERE capacity = 1")
    with op.batch_alter_table("groups", recreate=batch_recreate) as batch:
        batch.create_check_constraint(
            "ck_group_class_type", "class_type IN ('individual', 'group')"
        )
        batch.create_check_constraint(
            "ck_group_capacity_type",
            "(class_type = 'individual' AND capacity = 1) OR "
            "(class_type = 'group' AND capacity > 1)",
        )

    with op.batch_alter_table("sessions", recreate=batch_recreate) as batch:
        batch.add_column(
            sa.Column(
                "class_type",
                sa.String(length=16),
                nullable=False,
                server_default="group",
            )
        )
    op.execute(
        "UPDATE sessions SET class_type = "
        "(SELECT groups.class_type FROM groups WHERE groups.id = sessions.group_id)"
    )

    op.create_table(
        "application_accounts",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("auth_user_id", sa.String(length=36), nullable=True),
        sa.Column("student_id", sa.Integer(), nullable=True),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("role", sa.String(length=24), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "must_change_password",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("auth_user_id", name="uq_account_auth_user"),
        sa.UniqueConstraint("student_id", name="uq_account_student"),
        sa.UniqueConstraint("email", name="uq_account_email"),
        sa.CheckConstraint(
            "role IN ('administrator', 'student')", name="ck_account_role"
        ),
        sa.CheckConstraint(
            "(role = 'administrator' AND student_id IS NULL) OR "
            "(role = 'student' AND student_id IS NOT NULL)",
            name="ck_account_student_link",
        ),
    )
    op.create_table(
        "recovery_policy",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("notice_hours", sa.Integer(), nullable=False, server_default="24"),
        sa.Column("recovery_days", sa.Integer(), nullable=False, server_default="7"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("id = 1", name="ck_recovery_policy_singleton"),
        sa.CheckConstraint("notice_hours >= 0", name="ck_policy_notice_nonnegative"),
        sa.CheckConstraint("recovery_days > 0", name="ck_policy_days_positive"),
    )
    op.bulk_insert(
        sa.table(
            "recovery_policy",
            sa.column("id", sa.Integer()),
            sa.column("notice_hours", sa.Integer()),
            sa.column("recovery_days", sa.Integer()),
            sa.column("updated_at", sa.DateTime(timezone=True)),
        ),
        [
            {
                "id": 1,
                "notice_hours": 24,
                "recovery_days": 7,
                "updated_at": datetime.now(UTC),
            }
        ],
    )
    op.create_table(
        "recovery_entitlements",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("absence_id", sa.Integer(), nullable=False),
        sa.Column("notice_hours", sa.Integer(), nullable=False),
        sa.Column("recovery_days", sa.Integer(), nullable=False),
        sa.Column("expires_on", sa.Date(), nullable=False),
        sa.Column(
            "status", sa.String(length=20), nullable=False, server_default="available"
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["absence_id"], ["absences.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("absence_id", name="uq_entitlement_absence"),
        sa.CheckConstraint(
            "status IN ('available', 'consumed', 'expired', 'revoked')",
            name="ck_entitlement_status",
        ),
    )
    op.create_table(
        "audit_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("actor_account_id", sa.String(length=36), nullable=False),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("entity_type", sa.String(length=80), nullable=False),
        sa.Column("entity_id", sa.String(length=80), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("before_json", sa.Text(), nullable=True),
        sa.Column("after_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["actor_account_id"], ["application_accounts.id"], ondelete="RESTRICT"
        ),
    )
    with op.batch_alter_table("recoveries", recreate="always") as batch:
        batch.add_column(sa.Column("entitlement_id", sa.Integer(), nullable=True))
        batch.create_foreign_key(
            "fk_recoveries_entitlement_id_recovery_entitlements",
            "recovery_entitlements",
            ["entitlement_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch.create_unique_constraint("uq_recovery_entitlement", ["entitlement_id"])

    if dialect == "postgresql":
        _add_postgres_policies()


def downgrade() -> None:
    dialect = op.get_bind().dialect.name
    batch_recreate = "always" if dialect == "sqlite" else "auto"
    if op.get_bind().dialect.name == "postgresql":
        op.execute("DROP FUNCTION IF EXISTS public.app_student_id()")
        op.execute("DROP FUNCTION IF EXISTS public.app_lock_session(integer)")
        op.execute("DROP FUNCTION IF EXISTS public.app_session_occupancy(integer)")
        op.execute(
            "DROP FUNCTION IF EXISTS public.app_deactivate_student_account(integer)"
        )
        op.execute(
            "DROP FUNCTION IF EXISTS public.app_link_restored_student_account(text, integer, text)"
        )
        op.execute(
            "DROP FUNCTION IF EXISTS public.app_complete_initial_password_change(text)"
        )
        op.execute(
            "DROP FUNCTION IF EXISTS public.app_create_student_account(text, text, integer, text)"
        )
        op.execute("DROP FUNCTION IF EXISTS public.app_is_admin()")
        op.execute("DROP FUNCTION IF EXISTS public.app_lookup_account(text)")
    with op.batch_alter_table("recoveries", recreate=batch_recreate) as batch:
        batch.drop_constraint("uq_recovery_entitlement", type_="unique")
        batch.drop_constraint(
            "fk_recoveries_entitlement_id_recovery_entitlements", type_="foreignkey"
        )
        batch.drop_column("entitlement_id")
    op.drop_table("audit_events")
    op.drop_table("recovery_entitlements")
    op.drop_table("recovery_policy")
    op.drop_table("application_accounts")
    with op.batch_alter_table("sessions", recreate=batch_recreate) as batch:
        batch.drop_column("class_type")
    with op.batch_alter_table("groups", recreate=batch_recreate) as batch:
        batch.drop_constraint("ck_group_capacity_type", type_="check")
        batch.drop_constraint("ck_group_class_type", type_="check")
        batch.drop_column("class_type")
        batch.drop_column("one_off_date")
        batch.drop_column("end_date")
    with op.batch_alter_table(
        "students",
        recreate=batch_recreate,
        naming_convention={"uq": "uq_%(table_name)s_%(column_0_name)s"},
    ) as batch:
        batch.drop_constraint("uq_students_phone", type_="unique")
        batch.create_unique_constraint(
            "uq_students_normalized_name", ["normalized_name"]
        )
        batch.alter_column("phone", existing_type=sa.String(length=40), nullable=True)
