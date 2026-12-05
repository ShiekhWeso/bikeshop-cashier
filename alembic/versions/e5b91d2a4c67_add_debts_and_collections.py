"""add debts and debt collections

Revision ID: e5b91d2a4c67
Revises: d3b7c1a942ef
Create Date: 2026-12-04

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e5b91d2a4c67"
down_revision: Union[str, Sequence[str], None] = "d3b7c1a942ef"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "customers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("branch_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("phone", sa.String(length=50), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["branch_id"], ["branches.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_customers_branch_id", "customers", ["branch_id"])

    op.add_column(
        "transactions",
        sa.Column("customer_id", sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        "fk_transactions_customer_id_customers",
        "transactions",
        "customers",
        ["customer_id"],
        ["id"],
    )
    op.drop_constraint("ck_transactions_type", "transactions", type_="check")
    op.create_check_constraint(
        "ck_transactions_type",
        "transactions",
        "type IN ('sale', 'purchase_goods', 'shop_expense', "
        "'business_obligation', 'employee_withdrawal', 'debt_collection')",
    )
    op.drop_constraint("ck_transactions_amount_sign", "transactions", type_="check")
    op.create_check_constraint(
        "ck_transactions_amount_sign",
        "transactions",
        "(type IN ('sale', 'debt_collection') AND amount > 0) OR "
        "(type NOT IN ('sale', 'debt_collection') AND amount < 0)",
    )
    op.create_check_constraint(
        "ck_transactions_customer_sale_or_collection_only",
        "transactions",
        "type IN ('sale', 'debt_collection') OR customer_id IS NULL",
    )
    op.create_check_constraint(
        "ck_transactions_collection_customer_required",
        "transactions",
        "type <> 'debt_collection' OR customer_id IS NOT NULL",
    )

    op.create_table(
        "debts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("branch_id", sa.Integer(), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("category_id", sa.Integer(), nullable=False),
        sa.Column("cost", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("details", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("cost IS NULL OR cost >= 0", name="ck_debts_cost_nonnegative"),
        sa.CheckConstraint("price > 0", name="ck_debts_price_positive"),
        sa.ForeignKeyConstraint(["branch_id"], ["branches.id"]),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"]),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_debts_branch_id", "debts", ["branch_id"])
    op.create_index("ix_debts_customer_id", "debts", ["customer_id"])

    op.create_table(
        "debt_payments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("branch_id", sa.Integer(), nullable=False),
        sa.Column("debt_id", sa.Integer(), nullable=True),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("transaction_id", sa.Integer(), nullable=False),
        sa.CheckConstraint("amount > 0", name="ck_debt_payments_amount_positive"),
        sa.ForeignKeyConstraint(["branch_id"], ["branches.id"]),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"]),
        sa.ForeignKeyConstraint(["debt_id"], ["debts.id"]),
        sa.ForeignKeyConstraint(["transaction_id"], ["transactions.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("transaction_id"),
    )
    op.create_index("ix_debt_payments_branch_id", "debt_payments", ["branch_id"])
    op.create_index("ix_debt_payments_customer_id", "debt_payments", ["customer_id"])


def downgrade() -> None:
    op.drop_index("ix_debt_payments_customer_id", table_name="debt_payments")
    op.drop_index("ix_debt_payments_branch_id", table_name="debt_payments")
    op.drop_table("debt_payments")
    op.drop_index("ix_debts_customer_id", table_name="debts")
    op.drop_index("ix_debts_branch_id", table_name="debts")
    op.drop_table("debts")
    op.drop_constraint(
        "ck_transactions_collection_customer_required",
        "transactions",
        type_="check",
    )
    op.drop_constraint(
        "ck_transactions_customer_sale_or_collection_only",
        "transactions",
        type_="check",
    )
    op.drop_constraint("ck_transactions_amount_sign", "transactions", type_="check")
    op.create_check_constraint(
        "ck_transactions_amount_sign",
        "transactions",
        "(type = 'sale' AND amount > 0) OR (type <> 'sale' AND amount < 0)",
    )
    op.drop_constraint("ck_transactions_type", "transactions", type_="check")
    op.create_check_constraint(
        "ck_transactions_type",
        "transactions",
        "type IN ('sale', 'purchase_goods', 'shop_expense', "
        "'business_obligation', 'employee_withdrawal')",
    )
    op.drop_constraint(
        "fk_transactions_customer_id_customers", "transactions", type_="foreignkey"
    )
    op.drop_column("transactions", "customer_id")
    op.drop_index("ix_customers_branch_id", table_name="customers")
    op.drop_table("customers")
