from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from passlib.context import CryptContext
from models.member import Member

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__truncate_error=False)


async def find_by_username(db: AsyncSession, username: str) -> Member | None:
    result = await db.execute(select(Member).where(Member.username == username))
    return result.scalar_one_or_none()


async def find_by_id(db: AsyncSession, member_id: int) -> Member | None:
    result = await db.execute(select(Member).where(Member.id == member_id))
    return result.scalar_one_or_none()


async def register(db: AsyncSession, username: str, email: str, password: str) -> Member:
    existing = await find_by_username(db, username)
    if existing:
        raise ValueError("이미 사용 중인 아이디입니다.")
    member = Member(
        username=username,
        email=email,
        password=pwd_context.hash(password),
    )
    db.add(member)
    await db.commit()
    await db.refresh(member)
    return member


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)
