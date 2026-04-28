from datetime import date
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from models.gemini_daily_usage import GeminiDailyUsage


async def increment_usage(db: AsyncSession, model_name: str):
    today = date.today().isoformat()
    model_name = model_name or "gemini-2.5-flash"
    result = await db.execute(
        select(GeminiDailyUsage).where(
            GeminiDailyUsage.usage_date == today,
            GeminiDailyUsage.model_name == model_name,
        )
    )
    usage = result.scalar_one_or_none()
    if usage:
        usage.count += 1
    else:
        usage = GeminiDailyUsage(usage_date=today, model_name=model_name)
        usage.count = 1
        db.add(usage)
    await db.commit()


async def get_today_usage(db: AsyncSession) -> dict:
    today = date.today().isoformat()
    result = await db.execute(
        select(GeminiDailyUsage).where(GeminiDailyUsage.usage_date == today)
    )
    rows = result.scalars().all()
    return {
        row.model_name: {"count": row.count, "date": row.usage_date}
        for row in rows
    }
