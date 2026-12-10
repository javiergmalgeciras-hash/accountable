"""Enable row-level security on Alembic's version table."""

from alembic import op

revision = "0008_alembic_version_rls"
down_revision = "0007_verified_request_identity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return

    op.execute("ALTER TABLE public.alembic_version ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    raise RuntimeError(
        "La revisión 0008 es solo hacia delante: desactivar RLS volvería a "
        "dejar sin protección la tabla de versiones de Alembic."
    )
