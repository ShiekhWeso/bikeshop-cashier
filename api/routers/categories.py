from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from api.database import get_db
from api.models import Category, User
from api.schemas import CategoryCreate, CategoryResponse, CategoryUpdate
from api.services.auth import get_current_user, require_roles

router = APIRouter(prefix="/categories", tags=["categories"])


def _branch_id(user: User) -> int:
    if user.branch_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="لا يوجد فرع مرتبط بهذا الحساب",
        )
    return user.branch_id


@router.get("", response_model=list[CategoryResponse])
def list_categories(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[Category]:
    return list(
        db.scalars(
            select(Category)
            .where(Category.branch_id == _branch_id(user))
            .order_by(Category.id)
        )
    )


@router.post("", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
def create_category(
    payload: CategoryCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("owner")),
) -> Category:
    category = Category(
        branch_id=_branch_id(user),
        name=payload.name,
        kind="sale",
        is_active=True,
    )
    db.add(category)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="يوجد تصنيف بهذا الاسم بالفعل",
        ) from None
    db.refresh(category)
    return category


@router.put("/{category_id}", response_model=CategoryResponse)
def update_category(
    category_id: int,
    payload: CategoryUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("owner")),
) -> Category:
    category = db.scalar(
        select(Category).where(
            Category.id == category_id,
            Category.branch_id == _branch_id(user),
        )
    )
    if category is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="التصنيف غير موجود",
        )
    if payload.name is not None:
        category.name = payload.name.strip()
    if payload.is_active is not None:
        category.is_active = payload.is_active
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="يوجد تصنيف بهذا الاسم بالفعل",
        ) from None
    db.refresh(category)
    return category
