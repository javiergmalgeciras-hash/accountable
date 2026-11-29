"""Keep each session's recovery compatibility attributes stable."""

from alembic import op
import sqlalchemy as sa


revision = "0004_session_tags"
down_revision = "0003_group_session_durations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("sessions") as batch_op:
        batch_op.add_column(sa.Column("level", sa.String(length=40), nullable=True))
        batch_op.add_column(sa.Column("modality", sa.String(length=40), nullable=True))

    op.execute(
        sa.text(
            "UPDATE sessions "
            "SET level = (SELECT groups.level FROM groups WHERE groups.id = sessions.group_id), "
            "modality = (SELECT groups.modality FROM groups WHERE groups.id = sessions.group_id)"
        )
    )

    with op.batch_alter_table("sessions") as batch_op:
        batch_op.alter_column("level", existing_type=sa.String(length=40), nullable=False)
        batch_op.alter_column("modality", existing_type=sa.String(length=40), nullable=False)


def downgrade() -> None:
    with op.batch_alter_table("sessions") as batch_op:
        batch_op.drop_column("modality")
        batch_op.drop_column("level")
