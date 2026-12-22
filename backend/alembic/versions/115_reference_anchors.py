"""reference_anchors table — uncertainty floor registration

Revision ID: 115_reference_anchors
Revises: 114_capability_registry
"""
from alembic import op
import sqlalchemy as sa

revision = "115_reference_anchors"
down_revision = "114_capability_registry"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "reference_anchors",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("slug", sa.String(128), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("u_ref", sa.Float(), nullable=True),
        sa.Column("u_ref_k", sa.Integer(), nullable=True, server_default="2"),
        sa.Column("method_spread", sa.Float(), nullable=True),
        sa.Column("source", sa.String(256), nullable=True),
        sa.Column("provenance_sha256", sa.String(64), nullable=True),
        sa.Column("domain_display", sa.String(128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True),
                  nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("slug", name="uq_refanchor_slug"),
    )
    op.create_index("ix_refanchor_slug", "reference_anchors", ["slug"])
    op.create_index("ix_refanchor_source", "reference_anchors", ["source"])


def downgrade() -> None:
    op.drop_index("ix_refanchor_source", table_name="reference_anchors")
    op.drop_index("ix_refanchor_slug", table_name="reference_anchors")
    op.drop_table("reference_anchors")
