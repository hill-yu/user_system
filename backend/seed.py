"""Seed script: create tables and superuser."""
import sys
sys.path.insert(0, "D:/code/adx-account-isolated-collector/user_system/backend")

from app.database import Base, get_engine
from app.models import User  # noqa: F401 - registers all models
from app.auth.security import hash_password

engine = get_engine()
Base.metadata.create_all(engine)

from app.database import get_session_factory
db = get_session_factory()()

try:
    existing = db.query(User).filter(User.username == "admin").first()
    if existing:
        if existing.role != "super_user":
            existing.role = "super_user"
            db.add(existing)
            db.commit()
            print("Existing admin user upgraded to super_user (id=%d)" % existing.id)
        else:
            print("Superuser already exists (id=%d)" % existing.id)
    else:
        admin = User(
            username="admin",
            password_hash=hash_password("admin123"),
            role="super_user",
            status="active",
        )
        db.add(admin)
        db.commit()
        print("Superuser created: admin / admin123")
finally:
    db.close()
