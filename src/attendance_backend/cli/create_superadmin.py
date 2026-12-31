from getpass import getpass

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from attendance_backend.db.session import engine
from attendance_backend.modules.accounts.service import AdminInput, create_admin


def main():
    name = input("Full name: ").strip()
    email = input("Email: ").strip()
    mobile = input("Mobile (optional): ").strip()
    password = getpass("Password (15–256 characters): ")
    if password != getpass("Confirm password: "):
        raise SystemExit("Passwords do not match.")
    try:
        data = AdminInput(full_name=name, email=email, mobile=mobile or None, password=password)
        with Session(engine) as db:
            create_admin(db, data)
    except ValidationError as exc:
        raise SystemExit(exc.errors(include_input=False, include_url=False)) from None
    except IntegrityError:
        raise SystemExit("Could not create account. Check for a duplicate email.") from None
    print("Super Admin created.")


if __name__ == "__main__":
    main()
