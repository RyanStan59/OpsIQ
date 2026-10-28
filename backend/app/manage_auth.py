"""Local administrator-only provisioning; passwords never appear in arguments."""

import argparse
import getpass
import sys
import warnings
from datetime import UTC, datetime

from pydantic import TypeAdapter, ValidationError
from sqlalchemy import func, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.passwords import hash_password
from app.db.session import build_engine
from app.models import AuthSession, Credential, Department, Role, User
from app.schemas.tickets import EmailAddress


def provision(db: Session, user: User, password: str, *, reset: bool = False) -> None:
    credential = db.get(Credential, user.id)
    if not user.active:
        raise ValueError("Activate the organization user before provisioning credentials.")
    if credential is not None and not reset:
        raise ValueError("Credentials already exist. Use reset with explicit confirmation.")
    if credential is None and reset:
        raise ValueError("No credentials exist. Use provision first.")
    encoded = hash_password(password)
    if credential is None:
        db.add(Credential(user_id=user.id, password_hash=encoded))
    else:
        credential.password_hash = encoded
        credential.updated_at = datetime.now(UTC)
    db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user.id)
        .values(revoked_at=datetime.now(UTC))
    )
    db.commit()


def ask(label: str, maximum: int) -> str:
    value = input(label).strip()
    if not value or len(value) > maximum:
        raise ValueError(f"Enter between 1 and {maximum} characters.")
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["provision", "reset"])
    args = parser.parse_args()
    if not sys.stdin.isatty():
        parser.exit(1, "Run interactively in a terminal; redirected password input is disabled.\n")
    warnings.simplefilter("error", getpass.GetPassWarning)
    engine = build_engine(Settings())
    try:
        email = TypeAdapter(EmailAddress).validate_python(
            ask("User email (synthetic for demos): ", 320)
        )
        with Session(engine) as db:
            user = db.scalar(select(User).where(func.lower(User.email) == email).with_for_update())
            if args.operation == "reset":
                if user is None:
                    raise ValueError("Organization user does not exist.")
                if (
                    input(f"Type RESET {email} to replace credentials and revoke sessions: ")
                    != f"RESET {email}"
                ):
                    raise ValueError("Reset cancelled.")
            elif user is None:
                name = ask("Full name: ", 200)
                department_name = ask("Department name: ", 100)
                role_name = ask("Reference role name (does not grant permissions): ", 100)
                department = db.scalar(select(Department).where(Department.name == department_name))
                role = db.scalar(select(Role).where(Role.name == role_name))
                if department is None:
                    department = Department(name=department_name)
                    db.add(department)
                if role is None:
                    role = Role(name=role_name)
                    db.add(role)
                db.flush()
                user = User(
                    full_name=name, email=email, department_id=department.id, role_id=role.id
                )
                db.add(user)
                db.flush()
            password = getpass.getpass("New password (15–128 characters): ")
            if password != getpass.getpass("Confirm password: "):
                raise ValueError("Passwords do not match.")
            provision(db, user, password, reset=args.operation == "reset")
        print("Credentials saved. Previous sessions revoked. No role-specific permissions granted.")
    except ValidationError:
        parser.exit(1, "Invalid email. No changes saved.\n")
    except (ValueError, getpass.GetPassWarning) as exc:
        parser.exit(1, f"{exc}\n")
    except (EOFError, KeyboardInterrupt):
        parser.exit(1, "Cancelled.\n")
    except SQLAlchemyError:
        parser.exit(1, "Database operation failed; verify connectivity and migration state.\n")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
