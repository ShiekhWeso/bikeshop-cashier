from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1)

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("كلمة المرور طويلة جداً")
        return value


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    role: str
    branch_id: int | None


class SaleRequest(BaseModel):
    category_id: int
    cost: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    details: str = Field(default="", max_length=10000)


class DebtCreate(BaseModel):
    customer_id: int | None = None
    customer_name: str | None = Field(default=None, max_length=100)
    phone: str | None = Field(default=None, max_length=50)
    category_id: int
    cost: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    details: str = Field(default="", max_length=10000)

    @model_validator(mode="after")
    def validate_customer(self) -> "DebtCreate":
        if self.customer_id is None:
            if self.customer_name is None or not self.customer_name.strip():
                raise ValueError("يجب اختيار عميل أو إدخال اسم عميل جديد")
            self.customer_name = self.customer_name.strip()
        elif self.customer_name is not None or self.phone is not None:
            raise ValueError("لا يمكن تحديد عميل حالي وبيانات عميل جديد معاً")
        if self.phone is not None:
            self.phone = self.phone.strip() or None
        return self


class DebtPaymentRequest(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)


class PurchaseRequest(BaseModel):
    type: Literal[
        "purchase_goods",
        "shop_expense",
        "business_obligation",
        "employee_withdrawal",
    ]
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    details: str = Field(default="", max_length=10000)
    employee_id: int | None = None

    @model_validator(mode="after")
    def withdrawal_needs_employee(self) -> "PurchaseRequest":
        if self.type == "employee_withdrawal" and self.employee_id is None:
            raise ValueError("يجب اختيار الموظف")
        if self.type != "employee_withdrawal" and self.employee_id is not None:
            raise ValueError("لا يمكن تحديد موظف لهذا النوع")
        return self


class TransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    branch_id: int
    user_id: int
    type: str
    category_id: int | None
    amount: Decimal
    cost: Decimal | None
    details: str
    employee_id: int | None
    customer_id: int | None
    customer_name: str | None = None
    created_at: datetime
    cancelled_at: datetime | None
    cancelled_by: int | None
    cancel_reason: str | None


class CancelRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=1000)

    @field_validator("reason")
    @classmethod
    def reason_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("سبب الإلغاء مطلوب")
        return value.strip()


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("اسم التصنيف مطلوب")
        return value.strip()


class CategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    is_active: bool | None = None

    @model_validator(mode="after")
    def has_update(self) -> "CategoryUpdate":
        if self.name is None and self.is_active is None:
            raise ValueError("يجب تقديم تعديل واحد على الأقل")
        if self.name is not None and not self.name.strip():
            raise ValueError("اسم التصنيف مطلوب")
        return self


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    branch_id: int
    name: str
    kind: str
    is_active: bool


class EmployeeResponse(BaseModel):
    id: int
    name: str


class CustomerSummaryResponse(BaseModel):
    id: int
    branch_id: int
    name: str
    phone: str | None
    created_at: datetime
    total_debt: Decimal
    total_paid: Decimal
    remaining: Decimal


class DebtResponse(BaseModel):
    id: int
    branch_id: int
    customer_id: int
    user_id: int
    category_id: int
    category_name: str
    cost: Decimal | None
    price: Decimal
    details: str
    created_at: datetime
    cancelled_at: datetime | None


class DebtPaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    branch_id: int
    debt_id: int | None
    customer_id: int
    amount: Decimal
    user_id: int
    created_at: datetime
    transaction_id: int


class CustomerDetailResponse(CustomerSummaryResponse):
    purchases: list[DebtResponse]
    payments: list[DebtPaymentResponse]
