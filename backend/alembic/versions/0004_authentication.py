"""Credentials, opaque sessions, abuse counters, and authenticated history actors."""

import sqlalchemy as sa

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "auth_credentials",
        sa.Column(
            "user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True
        ),
        sa.Column("password_hash", sa.String(512), nullable=False),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_table(
        "auth_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("token_digest", sa.String(64), nullable=False, unique=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT")),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("expires_at > created_at", name="expiry_valid"),
    )
    op.create_index("ix_auth_sessions_user_id", "auth_sessions", ["user_id"])
    op.create_index("ix_auth_sessions_expires_at", "auth_sessions", ["expires_at"])
    op.create_table(
        "auth_throttles",
        sa.Column("key_digest", sa.String(64), primary_key=True),
        sa.Column("window_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.CheckConstraint("attempts > 0", name="attempts_positive"),
    )
    op.create_index("ix_auth_throttles_window_started_at", "auth_throttles", ["window_started_at"])
    op.drop_constraint(
        op.f("ck_ticket_history_actor_unattributed"), "ticket_history", type_="check"
    )
    # Old rows remain null. New writes must be attributed, including direct INSERTs.
    op.execute("""
        CREATE FUNCTION require_ticket_history_actor() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.actor_user_id IS NULL THEN
                RAISE EXCEPTION 'New history requires an actor' USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER ticket_history_actor_required BEFORE INSERT ON ticket_history
        FOR EACH ROW EXECUTE FUNCTION require_ticket_history_actor()
    """)


def downgrade() -> None:
    # Never erase authenticated attribution to make an older application work.
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM ticket_history WHERE actor_user_id IS NOT NULL) THEN
                RAISE EXCEPTION 'Cannot downgrade authentication while attributed history exists';
            END IF;
        END $$
    """)
    op.execute("DROP TRIGGER ticket_history_actor_required ON ticket_history")
    op.execute("DROP FUNCTION require_ticket_history_actor()")
    op.create_check_constraint(
        op.f("ck_ticket_history_actor_unattributed"), "ticket_history", "actor_user_id IS NULL"
    )
    op.drop_table("auth_throttles")
    op.drop_table("auth_sessions")
    op.drop_table("auth_credentials")
