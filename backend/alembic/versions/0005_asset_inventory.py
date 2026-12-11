"""Add the first asset create/list/detail slice."""

import sqlalchemy as sa

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "assets",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("asset_tag", sa.String(50), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("category", sa.String(20), nullable=False),
        sa.Column("department_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("serial_number", sa.String(100), nullable=True),
        sa.Column("status", sa.String(20), server_default="in_stock", nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_assets")),
        sa.UniqueConstraint("asset_tag", name=op.f("uq_assets_asset_tag")),
        sa.ForeignKeyConstraint(
            ["department_id"],
            ["departments.id"],
            name=op.f("fk_assets_department_id_departments"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["location_id"],
            ["locations.id"],
            name=op.f("fk_assets_location_id_locations"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "asset_tag ~ '^[A-Z0-9][A-Z0-9_-]{0,49}$'", name=op.f("ck_assets_tag_canonical")
        ),
        sa.CheckConstraint("name ~ '[^[:space:]]'", name=op.f("ck_assets_name_nonblank")),
        sa.CheckConstraint(
            "category IN ('laptop', 'desktop', 'monitor', 'mobile_device', "
            "'network_device', 'printer', 'other_hardware')",
            name=op.f("ck_assets_category_valid"),
        ),
        sa.CheckConstraint("status = 'in_stock'", name=op.f("ck_assets_status_valid")),
        sa.CheckConstraint(
            "serial_number IS NULL OR serial_number ~ '[^[:space:]]'",
            name=op.f("ck_assets_serial_nonblank"),
        ),
    )
    op.create_index("ix_assets_department_id", "assets", ["department_id"])
    op.create_index("ix_assets_location_id", "assets", ["location_id"])
    op.create_index("ix_assets_created_at_id", "assets", ["created_at", "id"])


def downgrade() -> None:
    # Disposable/test use only: dropping this table removes its asset records.
    op.drop_table("assets")
