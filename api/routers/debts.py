from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from api.database import get_db
from api.models import Category, Customer, Debt, DebtPayment, Transaction, User
from api.schemas import (
    CustomerDetailResponse,
    CustomerSummaryResponse,
    DebtCreate,
    DebtPaymentRequest,
    DebtPaymentResponse,
    DebtResponse,
)
from api.services.auth import get_current_user

router = APIRouter(tags=["debts"])


def _branch_id(user: User) -> int:
    if user.branch_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="لا يوجد فرع مرتبط بهذا الحساب",
        )
    return user.branch_id


def _customer_totals(
    db: Session,
    branch_id: int,
    customer_id: int | None = None,
) -> list[tuple[Customer, Decimal, Decimal]]:
    debts = (
        select(
            Debt.customer_id.label("customer_id"),
            func.sum(Debt.price).label("total_debt"),
        )
        .where(Debt.branch_id == branch_id, Debt.cancelled_at.is_(None))
        .group_by(Debt.customer_id)
        .subquery()
    )
    payments = (
        select(
            DebtPayment.customer_id.label("customer_id"),
            func.sum(DebtPayment.amount).label("total_paid"),
        )
        .where(DebtPayment.branch_id == branch_id)
        .group_by(DebtPayment.customer_id)
        .subquery()
    )
    statement = (
        select(
            Customer,
            func.coalesce(debts.c.total_debt, 0),
            func.coalesce(payments.c.total_paid, 0),
        )
        .outerjoin(debts, debts.c.customer_id == Customer.id)
        .outerjoin(payments, payments.c.customer_id == Customer.id)
        .where(Customer.branch_id == branch_id)
    )
    if customer_id is not None:
        statement = statement.where(Customer.id == customer_id)
    return [
        (customer, total_debt, total_paid)
        for customer, total_debt, total_paid in db.execute(statement)
    ]


def _summary(
    customer: Customer,
    total_debt: Decimal,
    total_paid: Decimal,
) -> CustomerSummaryResponse:
    return CustomerSummaryResponse(
        id=customer.id,
        branch_id=customer.branch_id,
        name=customer.name,
        phone=customer.phone,
        created_at=customer.created_at,
        total_debt=total_debt,
        total_paid=total_paid,
        remaining=max(total_debt - total_paid, Decimal("0.00")),
    )


@router.post(
    "/debts",
    response_model=DebtResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_debt(
    payload: DebtCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> DebtResponse:
    branch_id = _branch_id(user)
    category = db.scalar(
        select(Category).where(
            Category.id == payload.category_id,
            Category.branch_id == branch_id,
            Category.kind == "sale",
            Category.is_active.is_(True),
        )
    )
    if category is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="تصنيف البيع غير صالح",
        )

    if payload.customer_id is not None:
        customer = db.scalar(
            select(Customer).where(
                Customer.id == payload.customer_id,
                Customer.branch_id == branch_id,
            )
        )
        if customer is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="العميل غير موجود في هذا الفرع",
            )
    else:
        customer = Customer(
            branch_id=branch_id,
            name=payload.customer_name,
            phone=payload.phone,
        )
        db.add(customer)
        db.flush()

    debt = Debt(
        branch_id=branch_id,
        customer_id=customer.id,
        user_id=user.id,
        category_id=category.id,
        cost=payload.cost,
        price=payload.price,
        details=payload.details.strip(),
    )
    sale = Transaction(
        branch_id=branch_id,
        user_id=user.id,
        type="sale",
        category_id=category.id,
        amount=payload.price,
        cost=payload.cost,
        details=payload.details.strip(),
        customer_id=customer.id,
    )
    db.add_all([debt, sale])
    db.commit()
    db.refresh(debt)
    return DebtResponse(
        id=debt.id,
        branch_id=debt.branch_id,
        customer_id=debt.customer_id,
        user_id=debt.user_id,
        category_id=debt.category_id,
        category_name=category.name,
        cost=debt.cost,
        price=debt.price,
        details=debt.details,
        created_at=debt.created_at,
        cancelled_at=debt.cancelled_at,
    )


@router.get("/customers", response_model=list[CustomerSummaryResponse])
def list_customers(
    search: str = Query(default="", max_length=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[CustomerSummaryResponse]:
    branch_id = _branch_id(user)
    customers = _customer_totals(db, branch_id)
    query = search.strip()
    if query:
        customers = [
            row
            for row in customers
            if query.casefold() in row[0].name.casefold()
            or (row[0].phone is not None and query.casefold() in row[0].phone.casefold())
        ]
    customers.sort(key=lambda row: (row[0].name.casefold(), row[0].id))
    return [_summary(*row) for row in customers]


@router.get("/customers/{customer_id}", response_model=CustomerDetailResponse)
def get_customer(
    customer_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> CustomerDetailResponse:
    branch_id = _branch_id(user)
    totals = _customer_totals(db, branch_id, customer_id)
    if not totals:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="العميل غير موجود",
        )
    customer, total_debt, total_paid = totals[0]
    summary = _summary(customer, total_debt, total_paid).model_dump()

    purchase_rows = db.execute(
        select(Debt, Category.name)
        .join(Category, Category.id == Debt.category_id)
        .where(Debt.branch_id == branch_id, Debt.customer_id == customer_id)
        .order_by(Debt.created_at.desc(), Debt.id.desc())
    )
    purchases = [
        {
            "id": debt.id,
            "branch_id": debt.branch_id,
            "customer_id": debt.customer_id,
            "user_id": debt.user_id,
            "category_id": debt.category_id,
            "category_name": category_name,
            "cost": debt.cost,
            "price": debt.price,
            "details": debt.details,
            "created_at": debt.created_at,
            "cancelled_at": debt.cancelled_at,
        }
        for debt, category_name in purchase_rows
    ]
    payments = list(
        db.scalars(
            select(DebtPayment)
            .where(
                DebtPayment.branch_id == branch_id,
                DebtPayment.customer_id == customer_id,
            )
            .order_by(DebtPayment.created_at.desc(), DebtPayment.id.desc())
        )
    )
    return CustomerDetailResponse(
        **summary,
        purchases=purchases,
        payments=payments,
    )


@router.post(
    "/customers/{customer_id}/payments",
    response_model=DebtPaymentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_payment(
    customer_id: int,
    payload: DebtPaymentRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> DebtPayment:
    branch_id = _branch_id(user)
    customer = db.scalar(
        select(Customer)
        .where(Customer.id == customer_id, Customer.branch_id == branch_id)
        .with_for_update()
    )
    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="العميل غير موجود",
        )

    total_debt = db.scalar(
        select(func.coalesce(func.sum(Debt.price), 0)).where(
            Debt.branch_id == branch_id,
            Debt.customer_id == customer_id,
            Debt.cancelled_at.is_(None),
        )
    )
    total_paid = db.scalar(
        select(func.coalesce(func.sum(DebtPayment.amount), 0)).where(
            DebtPayment.branch_id == branch_id,
            DebtPayment.customer_id == customer_id,
        )
    )
    remaining = max(total_debt - total_paid, Decimal("0.00"))
    if payload.amount > remaining:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="مبلغ الدفعة أكبر من الرصيد المتبقي",
        )

    transaction = Transaction(
        branch_id=branch_id,
        user_id=user.id,
        type="debt_collection",
        amount=payload.amount,
        details=f"تحصيل دين - {customer.name}",
        customer_id=customer.id,
    )
    db.add(transaction)
    db.flush()
    payment = DebtPayment(
        branch_id=branch_id,
        debt_id=None,
        customer_id=customer.id,
        amount=payload.amount,
        user_id=user.id,
        transaction_id=transaction.id,
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)
    return payment


@router.get("/debts/summary", response_model=list[CustomerSummaryResponse])
def debt_summary(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[CustomerSummaryResponse]:
    rows = _customer_totals(db, _branch_id(user))
    debtors = [_summary(*row) for row in rows]
    return sorted(
        (customer for customer in debtors if customer.remaining > 0),
        key=lambda customer: (-customer.remaining, customer.name.casefold(), customer.id),
    )
