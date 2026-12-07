from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    UniqueConstraint,
)

metadata = MetaData()

students = Table(
    "students",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("name", String(120), nullable=False),
    Column("normalized_name", String(120), nullable=False),
    Column("phone", String(40), nullable=False, unique=True),
    Column("active", Boolean, nullable=False, default=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
)

application_accounts = Table(
    "application_accounts",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("auth_user_id", String(36), unique=True),
    Column("student_id", ForeignKey("students.id", ondelete="RESTRICT"), unique=True),
    Column("email", String(254), nullable=False, unique=True),
    Column("role", String(24), nullable=False),
    Column("active", Boolean, nullable=False, default=False),
    Column("must_change_password", Boolean, nullable=False, default=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    CheckConstraint("role IN ('administrator', 'student')", name="ck_account_role"),
    CheckConstraint(
        "(role = 'administrator' AND student_id IS NULL) OR "
        "(role = 'student' AND student_id IS NOT NULL)",
        name="ck_account_student_link",
    ),
)

groups = Table(
    "groups",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("name", String(120), nullable=False, unique=True),
    Column("level", String(40), nullable=False),
    Column("modality", String(40), nullable=False),
    Column("weekday", Integer, nullable=False),
    Column("start_time", String(5), nullable=False),
    Column("recurrence", String(30), nullable=False, default="Semanal"),
    Column("end_date", Date),
    Column("one_off_date", Date),
    Column("class_type", String(16), nullable=False, default="group"),
    Column("capacity", Integer, nullable=False),
    Column("active", Boolean, nullable=False, default=True),
    CheckConstraint(
        "class_type IN ('individual', 'group')", name="ck_group_class_type"
    ),
    CheckConstraint(
        "(class_type = 'individual' AND capacity = 1) OR "
        "(class_type = 'group' AND capacity > 1)",
        name="ck_group_capacity_type",
    ),
)

group_weekly_schedules = Table(
    "group_weekly_schedules",
    metadata,
    Column("group_id", ForeignKey("groups.id", ondelete="CASCADE"), primary_key=True),
    Column("weekday", Integer, primary_key=True),
    Column("start_time", String(5), nullable=False),
    Column("duration_minutes", Integer),
)

group_students = Table(
    "group_students",
    metadata,
    Column("group_id", ForeignKey("groups.id", ondelete="CASCADE"), primary_key=True),
    Column(
        "student_id", ForeignKey("students.id", ondelete="CASCADE"), primary_key=True
    ),
)

sessions = Table(
    "sessions",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("group_id", ForeignKey("groups.id", ondelete="RESTRICT"), nullable=False),
    Column("starts_at", DateTime(timezone=True), nullable=False),
    Column("duration_minutes", Integer),
    Column("level", String(40), nullable=False),
    Column("modality", String(40), nullable=False),
    Column("class_type", String(16), nullable=False, default="group"),
    Column("capacity", Integer, nullable=False),
    Column("enabled", Boolean, nullable=False, default=True),
    Column("manual", Boolean, nullable=False, default=False),
    UniqueConstraint("group_id", "starts_at", name="uq_session_group_start"),
)
Index("ix_sessions_starts_at", sessions.c.starts_at)

session_students = Table(
    "session_students",
    metadata,
    Column(
        "session_id", ForeignKey("sessions.id", ondelete="CASCADE"), primary_key=True
    ),
    Column(
        "student_id", ForeignKey("students.id", ondelete="RESTRICT"), primary_key=True
    ),
)

absences = Table(
    "absences",
    metadata,
    Column("id", Integer, primary_key=True),
    Column(
        "student_id", ForeignKey("students.id", ondelete="RESTRICT"), nullable=False
    ),
    Column(
        "session_id", ForeignKey("sessions.id", ondelete="RESTRICT"), nullable=False
    ),
    Column("registered_at", DateTime(timezone=True), nullable=False),
    Column("status", String(20), nullable=False, default="accepted"),
    UniqueConstraint("student_id", "session_id", name="uq_absence_student_session"),
)

recovery_policy = Table(
    "recovery_policy",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("notice_hours", Integer, nullable=False, default=24),
    Column("recovery_days", Integer, nullable=False, default=7),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    CheckConstraint("id = 1", name="ck_recovery_policy_singleton"),
    CheckConstraint("notice_hours >= 0", name="ck_policy_notice_nonnegative"),
    CheckConstraint("recovery_days > 0", name="ck_policy_days_positive"),
)

recovery_entitlements = Table(
    "recovery_entitlements",
    metadata,
    Column("id", Integer, primary_key=True),
    Column(
        "absence_id",
        ForeignKey("absences.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    ),
    Column("notice_hours", Integer, nullable=False),
    Column("recovery_days", Integer, nullable=False),
    Column("expires_on", Date, nullable=False),
    Column("status", String(20), nullable=False, default="available"),
    Column("created_at", DateTime(timezone=True), nullable=False),
    CheckConstraint(
        "status IN ('available', 'consumed', 'expired', 'revoked')",
        name="ck_entitlement_status",
    ),
)

recoveries = Table(
    "recoveries",
    metadata,
    Column("id", Integer, primary_key=True),
    Column(
        "absence_id", ForeignKey("absences.id", ondelete="RESTRICT"), nullable=False
    ),
    Column(
        "entitlement_id",
        ForeignKey("recovery_entitlements.id", ondelete="RESTRICT"),
        unique=True,
    ),
    Column(
        "session_id", ForeignKey("sessions.id", ondelete="RESTRICT"), nullable=False
    ),
    Column("confirmed_at", DateTime(timezone=True), nullable=False),
    Column("status", String(20), nullable=False, default="confirmed"),
)

calendar_days = Table(
    "calendar_days",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("day", Date, nullable=False, unique=True),
    Column("is_non_working", Boolean, nullable=False, default=True),
    Column("note", Text),
)

audit_events = Table(
    "audit_events",
    metadata,
    Column("id", Integer, primary_key=True),
    Column(
        "actor_account_id",
        ForeignKey("application_accounts.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    Column("action", String(80), nullable=False),
    Column("entity_type", String(80), nullable=False),
    Column("entity_id", String(80), nullable=False),
    Column("reason", Text, nullable=False),
    Column("before_json", Text),
    Column("after_json", Text),
    Column("created_at", DateTime(timezone=True), nullable=False),
)
