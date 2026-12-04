import argparse
from getpass import getpass

from sqlalchemy import func, select

from api.database import SessionLocal
from api.models import Branch, Category, User
from api.services.auth import hash_password


def main() -> None:
    parser = argparse.ArgumentParser(description="Create the first shop owner.")
    parser.add_argument("--name", required=True, help="Owner's name")
    parser.add_argument("--email", required=True, help="Owner's email address")
    parser.add_argument("--branch", default="الفرع الرئيسي", help="Initial branch name")
    args = parser.parse_args()

    password = getpass("كلمة المرور (12 حرفاً على الأقل): ")
    confirmation = getpass("تأكيد كلمة المرور: ")
    if password != confirmation:
        parser.error("كلمتا المرور غير متطابقتين")
    if len(password) < 12:
        parser.error("يجب أن تتكون كلمة المرور من 12 حرفاً على الأقل")
    if len(password.encode("utf-8")) > 72:
        parser.error("كلمة المرور تتجاوز الحد المسموح")

    with SessionLocal.begin() as db:
        if db.scalar(select(User.id).where(User.role == "owner").limit(1)) is not None:
            parser.error("يوجد مالك بالفعل؛ لم يتم إنشاء مستخدم")
        email = args.email.strip().lower()
        if db.scalar(select(User.id).where(func.lower(User.email) == email)) is not None:
            parser.error("هذا البريد الإلكتروني مستخدم بالفعل")

        branch = db.scalar(select(Branch).order_by(Branch.id).limit(1))
        if branch is None:
            branch = Branch(name=args.branch.strip())
            db.add(branch)
            db.flush()

        db.add(
            User(
                name=args.name.strip(),
                email=email,
                password_hash=hash_password(password),
                role="owner",
                branch_id=branch.id,
            )
        )
        existing_names = set(
            db.scalars(
                select(Category.name).where(
                    Category.branch_id == branch.id,
                    Category.name.in_(("صيانة وتصليح", "بيع بضاعة وقطع")),
                )
            )
        )
        db.add_all(
            Category(branch_id=branch.id, name=name, kind="sale", is_active=True)
            for name in ("صيانة وتصليح", "بيع بضاعة وقطع")
            if name not in existing_names
        )
        branch_name = branch.name

    print(f"تم إنشاء حساب المالك للفرع: {branch_name}")


if __name__ == "__main__":
    main()
