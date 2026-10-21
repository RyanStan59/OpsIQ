"""Add ticket assignment and append-only lifecycle history."""

import sqlalchemy as sa

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tickets", sa.Column("assignee_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_tickets_assignee_id_users",
        "tickets",
        "users",
        ["assignee_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index("ix_tickets_assignee_id", "tickets", ["assignee_id"])
    op.create_table(
        "ticket_history",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("sequence", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("ticket_id", sa.Uuid(), nullable=False),
        sa.Column("change_type", sa.String(20), nullable=False),
        sa.Column("old_value", sa.String(36), nullable=True),
        sa.Column("new_value", sa.String(36), nullable=True),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_ticket_history"),
        sa.UniqueConstraint("sequence", name="uq_ticket_history_sequence"),
        sa.ForeignKeyConstraint(
            ["ticket_id"],
            ["tickets.id"],
            ondelete="RESTRICT",
            name="fk_ticket_history_ticket_id_tickets",
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            ondelete="RESTRICT",
            name="fk_ticket_history_actor_user_id_users",
        ),
        sa.CheckConstraint(
            "change_type IN ('assignment', 'status')",
            name=op.f("ck_ticket_history_change_type_valid"),
        ),
        sa.CheckConstraint(
            "old_value IS DISTINCT FROM new_value", name=op.f("ck_ticket_history_actual_change")
        ),
        sa.CheckConstraint(
            "actor_user_id IS NULL", name=op.f("ck_ticket_history_actor_unattributed")
        ),
        sa.CheckConstraint(
            "change_type <> 'status' OR (old_value IS NOT NULL AND new_value IS NOT NULL "
            "AND old_value IN ('open', 'in_progress', 'waiting', 'resolved', 'closed') "
            "AND new_value IN ('open', 'in_progress', 'waiting', 'resolved', 'closed'))",
            name=op.f("ck_ticket_history_status_values_valid"),
        ),
    )
    op.create_index(
        "ix_ticket_history_ticket_sequence", "ticket_history", ["ticket_id", "sequence"]
    )
    # No edit/delete endpoint is exposed. PostgreSQL also rejects direct history mutation.
    op.execute("""
        CREATE FUNCTION reject_ticket_history_mutation() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Ticket history is append-only' USING ERRCODE = '23514';
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER ticket_history_append_only
        BEFORE UPDATE OR DELETE OR TRUNCATE ON ticket_history
        FOR EACH STATEMENT EXECUTE FUNCTION reject_ticket_history_mutation()
    """)


def downgrade() -> None:
    op.drop_table("ticket_history")
    op.execute("DROP FUNCTION reject_ticket_history_mutation()")
    op.drop_index("ix_tickets_assignee_id", table_name="tickets")
    op.drop_constraint("fk_tickets_assignee_id_users", "tickets", type_="foreignkey")
    op.drop_column("tickets", "assignee_id")
