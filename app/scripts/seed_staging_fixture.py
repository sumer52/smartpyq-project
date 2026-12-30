"""Bootstrap disposable SQLite staging; never enables a login or uses external services."""
import asyncio
from sqlalchemy import select
from app.core.config import settings, demo_account_enabled
from app.core.database import AsyncSessionLocal
from app.models.user import User, UserRole, UserStatus
from app.utils.bootstrap import ensure_default_tenant
from app.scripts.seed_demo_papers import seed


async def main() -> None:
    if settings.ENV != "staging" or not settings.DATABASE_URL.startswith("sqlite+aiosqlite:///"):
        raise RuntimeError("Staging fixtures require the staging environment and an isolated SQLite database")
    if demo_account_enabled() or settings.DEV_EMAIL_LOG_OTP or settings.USE_SUPABASE_STORAGE or settings.STORAGE_BACKEND != "local":
        raise RuntimeError("Disable accounts and external storage before staging fixtures")
    if any((settings.GEMINI_API_KEY, settings.OPENAI_API_KEY, settings.SUPABASE_URL, settings.SUPABASE_SERVICE_ROLE_KEY, settings.SUPABASE_SECRET_KEY)):
        raise RuntimeError("External provider credentials are not permitted for staging fixtures")
    tenant = await ensure_default_tenant()
    async with AsyncSessionLocal() as db:
        owner = (await db.execute(select(User).where(User.email == "synthetic-owner@example.invalid"))).scalar_one_or_none()
        if owner is None:
            db.add(User(email="synthetic-owner@example.invalid", full_name="Synthetic fixture owner",
                       tenant_id=tenant, role=UserRole.ADMIN, status=UserStatus.INACTIVE,
                       password_hash=None, is_email_verified=False, domain_verified=False))
            await db.commit()
        elif owner.status != UserStatus.INACTIVE or owner.password_hash is not None:
            raise RuntimeError("Fixture owner must be inactive and passwordless")
    await seed()


if __name__ == "__main__":
    asyncio.run(main())
