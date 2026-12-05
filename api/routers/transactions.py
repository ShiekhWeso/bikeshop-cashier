from datetime import date, datetime, time, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from api.database import get_db
from api.models import Category, Transaction, User
from api.schemas import (
    CancelRequest,
    EmployeeResponse,
    PurchaseRequest,
    SaleRequest,
    TransactionResponse,
)
from api.services.auth import get_current_user, require_roles

router = APIRouter(tags=["transactions"])


def _branch_id(user: User) -> int:
    if user.branch_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="لا يوجد فرع مرتبط بهذا الحساب",
        )
    return user.branch_id


@router.post(
    "/transactions/sale",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_sale(
    payload: SaleRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Transaction:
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

    transaction = Transaction(
        branch_id=branch_id,
        user_id=user.id,
        type="sale",
        category_id=category.id,
        amount=payload.price,
        cost=payload.cost,
        details=payload.details.strip(),
    )
    db.add(transaction)
    db.commit()
    db.refresh(transaction)
    return transaction


@router.post(
    "/transactions/purchase",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_purchase(
    payload: PurchaseRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Transaction:
    branch_id = _branch_id(user)
    if payload.employee_id is not None:
        employee = db.scalar(
            select(User).where(
                User.id == payload.employee_id,
                User.branch_id == branch_id,
                User.role == "employee",
                User.is_active.is_(True),
            )
        )
        if employee is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="الموظف غير صالح",
            )

    transaction = Transaction(
        branch_id=branch_id,
        user_id=user.id,
        type=payload.type,
        amount=-payload.amount,
        details=payload.details.strip(),
        employee_id=payload.employee_id,
    )
    db.add(transaction)
    db.commit()
    db.refresh(transaction)
    return transaction


@router.get("/transactions", response_model=list[TransactionResponse])
def list_transactions(
    date_from: date | None = None,
    date_to: date | None = None,
    type: str | None = Query(
        default=None,
        pattern="^(sale|purchase_goods|shop_expense|business_obligation|employee_withdrawal|debt_collection)$",
    ),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[Transaction]:
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="تاريخ البداية يجب ألا يتجاوز تاريخ النهاية",
        )

    statement = select(Transaction).where(
        Transaction.branch_id == _branch_id(user)
    )
    if date_from is not None:
        statement = statement.where(
            Transaction.created_at >= datetime.combine(
                date_from, time.min, tzinfo=timezone.utc
            )
        )
    if date_to is not None:
        statement = statement.where(
            Transaction.created_at
            < datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=timezone.utc)
        )
    if type is not None:
        statement = statement.where(Transaction.type == type)

    statement = (
        statement.options(selectinload(Transaction.customer))
        .order_by(Transaction.created_at.desc(), Transaction.id.desc())
        .limit(limit)
    )
    return list(db.scalars(statement))


@router.post(
    "/transactions/{transaction_id}/cancel",
    response_model=TransactionResponse,
)
def cancel_transaction(
    transaction_id: int,
    payload: CancelRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("owner")),
) -> Transaction:
    transaction = db.scalar(
        select(Transaction).where(
            Transaction.id == transaction_id,
            Transaction.branch_id == _branch_id(user),
        )
    )
    if transaction is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="الحركة غير موجودة",
        )
    if transaction.cancelled_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="تم إلغاء هذه الحركة بالفعل",
        )
    if transaction.type == "debt_collection":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="لا يمكن إلغاء تحصيل دين من سجل الحركات",
        )

    transaction.cancelled_at = datetime.now(timezone.utc)
    transaction.cancelled_by = user.id
    transaction.cancel_reason = payload.reason
    db.commit()
    db.refresh(transaction)
    return transaction


@router.get("/employees", response_model=list[EmployeeResponse])
def list_employees(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict[str, int | str]]:
    employees = db.execute(
        select(User.id, User.name)
        .where(
            User.branch_id == _branch_id(user),
            User.role == "employee",
            User.is_active.is_(True),
        )
        .order_by(User.name, User.id)
    )
    return [{"id": employee_id, "name": name} for employee_id, name in employees]
