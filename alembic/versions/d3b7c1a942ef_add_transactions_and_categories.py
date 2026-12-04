"""add transactions and categories

Revision ID: d3b7c1a942ef
Revises: 67a23a3b3fa7
Create Date: 2026-12-04

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d3b7c1a942ef"
down_revision: Union[str, Sequence[str], None] = "67a23a3b3fa7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "categories",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("branch_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.CheckConstraint("kind = 'sale'", name="ck_categories_kind"),
        sa.ForeignKeyConstraint(["branch_id"], ["branches.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("branch_id", "name"),
    )
    op.create_index("ix_categories_branch_id", "categories", ["branch_id"])
    op.create_table(
        "transactions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("branch_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(length=30), nullable=False),
        sa.Column("category_id", sa.Integer(), nullable=True),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("cost", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("details", sa.Text(), nullable=False),
        sa.Column("employee_id", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_by", sa.Integer(), nullable=True),
        sa.Column("cancel_reason", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "type IN ('sale', 'purchase_goods', 'shop_expense', "
            "'business_obligation', 'employee_withdrawal')",
            name="ck_transactions_type",
        ),
        sa.CheckConstraint(
            "(type = 'sale' AND amount > 0) OR "
            "(type <> 'sale' AND amount < 0)",
            name="ck_transactions_amount_sign",
        ),
        sa.CheckConstraint(
            "type = 'sale' OR category_id IS NULL",
            name="ck_transactions_category_sale_only",
        ),
        sa.CheckConstraint(
            "type = 'sale' OR cost IS NULL",
            name="ck_transactions_cost_sale_only",
        ),
        sa.CheckConstraint(
            "type = 'employee_withdrawal' OR employee_id IS NULL",
            name="ck_transactions_employee_withdrawal_only",
        ),
        sa.CheckConstraint(
            "type <> 'employee_withdrawal' OR employee_id IS NOT NULL",
            name="ck_transactions_withdrawal_employee_required",
        ),
        sa.ForeignKeyConstraint(["branch_id"], ["branches.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"]),
        sa.ForeignKeyConstraint(["employee_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["cancelled_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_transactions_branch_id", "transactions", ["branch_id"])
    op.execute(
        sa.text(
            "INSERT INTO categories (branch_id, name, kind, is_active) "
            "SELECT id, 'صيانة وتصليح', 'sale', true FROM branches "
            "UNION ALL "
            "SELECT id, 'بيع بضاعة وقطع', 'sale', true FROM branches"
        )
    )


def downgrade() -> None:
    op.drop_index("ix_transactions_branch_id", table_name="transactions")
    op.drop_table("transactions")
    op.drop_index("ix_categories_branch_id", table_name="categories")
    op.drop_table("categories")
