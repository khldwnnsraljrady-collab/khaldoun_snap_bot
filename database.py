import os
from datetime import datetime, timedelta
from typing import Optional, List

from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    AsyncSession,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import (
    BigInteger,
    String,
    Integer,
    DateTime,
    Boolean,
    Text,
    select,
    func,
    or_,
)
from sqlalchemy.exc import IntegrityError


# =========================================================
# إعداد قاعدة البيانات (Supabase PostgreSQL)
# =========================================================
# مثال للرابط في .env:
# DATABASE_URL=postgresql+asyncpg://postgres.xxxx:PASSWORD@aws-0-eu-central-1.pooler.supabase.com:6543/postgres
# =========================================================

DATABASE_URL = os.getenv("DATABASE_URL", "")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is not configured")

# دعم تلقائي للروابط القديمة بصيغة postgres:// أو postgresql://
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace(
        "postgres://", "postgresql+asyncpg://", 1
    )
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace(
        "postgresql://", "postgresql+asyncpg://", 1
    )

# إعدادات محرك SQLAlchemy
engine = create_async_engine(
    DATABASE_URL,
    echo=False,
    pool_size=5,
    max_overflow=10,
    pool_timeout=30,
    pool_recycle=1800,
    pool_pre_ping=True,
)

SessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


# =========================================================
# الجداول
# =========================================================

class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    telegram_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), default="")
    username: Mapped[str] = mapped_column(String(255), default="")
    referrals: Mapped[int] = mapped_column(Integer, default=0)
    language: Mapped[str] = mapped_column(String(5), default="ar")
    # [جديد] نوع الصفحة التي يراها زوار رابط المستخدم: ai / tiktok
    page_type: Mapped[str] = mapped_column(String(16), default="ai")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow
    )


class Post(Base):
    __tablename__ = "posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    button_text: Mapped[str] = mapped_column(String(64), default="")
    content: Mapped[str] = mapped_column(Text, default="")

    url: Mapped[str] = mapped_column(String(512), default="")
    url_button_text: Mapped[str] = mapped_column(String(64), default="")

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    start_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    end_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow
    )


class Channel(Base):
    __tablename__ = "channels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(255), default="")  # @name أو chat_id
    link: Mapped[str] = mapped_column(String(512), default="")
    name: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow
    )


# [جديد] جدول الفيديوهات (لصفحة TikTok)
class Video(Base):
    __tablename__ = "videos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    storage_path: Mapped[str] = mapped_column(String(512), default="")
    public_url: Mapped[str] = mapped_column(String(1024), default="")
    caption: Mapped[str] = mapped_column(Text, default="")
    added_by: Mapped[int] = mapped_column(BigInteger, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow
    )


# =========================================================
# إنشاء الجداول
# =========================================================

async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


# =========================================================
# دوال المستخدمين
# =========================================================

async def get_or_create_user(
    telegram_id: int,
    name: str,
    username: str,
) -> tuple[User, bool]:
    """
    يرجع (المستخدم, هل هو جديد؟)
    محمي ضد race condition.
    """
    async with SessionLocal() as session:
        user = await session.get(User, telegram_id)
        if user:
            return user, False

        user = User(
            telegram_id=telegram_id,
            name=name,
            username=username or "",
            referrals=0,
            page_type="ai",
            created_at=datetime.utcnow(),
        )
        session.add(user)

        try:
            await session.commit()
            await session.refresh(user)
            return user, True

        except IntegrityError:
            await session.rollback()
            user = await session.get(User, telegram_id)
            if user:
                return user, False
            raise


async def get_user(telegram_id: int) -> Optional[User]:
    async with SessionLocal() as session:
        return await session.get(User, telegram_id)


async def increment_referrals(telegram_id: int) -> bool:
    async with SessionLocal() as session:
        user = await session.get(User, telegram_id)
        if not user:
            return False
        user.referrals += 1
        await session.commit()
        return True


async def get_total_users() -> int:
    async with SessionLocal() as session:
        total = await session.scalar(select(func.count()).select_from(User))
        return total or 0


async def get_stats() -> dict:
    now = datetime.utcnow()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    seven_days_ago = now - timedelta(days=7)
    start_of_month = now.replace(
        day=1, hour=0, minute=0, second=0, microsecond=0
    )

    async with SessionLocal() as session:
        total = await session.scalar(select(func.count()).select_from(User))
        today = await session.scalar(
            select(func.count()).select_from(User)
            .where(User.created_at >= today_start)
        )
        last_7 = await session.scalar(
            select(func.count()).select_from(User)
            .where(User.created_at >= seven_days_ago)
        )
        this_month = await session.scalar(
            select(func.count()).select_from(User)
            .where(User.created_at >= start_of_month)
        )

    return {
        "total": total or 0,
        "today": today or 0,
        "last_7_days": last_7 or 0,
        "this_month": this_month or 0,
    }


async def set_user_language(telegram_id: int, language: str) -> bool:
    async with SessionLocal() as session:
        user = await session.get(User, telegram_id)
        if not user:
            return False
        user.language = language
        await session.commit()
        return True


# [جديد] تحديث نوع الصفحة (ai / tiktok)
async def set_user_page_type(telegram_id: int, page_type: str) -> bool:
    if page_type not in ("ai", "tiktok"):
        return False
    async with SessionLocal() as session:
        user = await session.get(User, telegram_id)
        if not user:
            return False
        user.page_type = page_type
        await session.commit()
        return True


# =========================================================
# دوال المنشورات
# =========================================================

async def create_post(
    button_text: str,
    content: str,
    url: str = "",
    url_button_text: str = "",
    start_at: Optional[datetime] = None,
    end_at: Optional[datetime] = None,
) -> Post:
    async with SessionLocal() as session:
        result = await session.execute(
            select(Post).where(Post.is_active == True)
        )
        for p in result.scalars().all():
            p.is_active = False

        post = Post(
            button_text=button_text,
            content=content,
            url=url or "",
            url_button_text=url_button_text or "",
            is_active=True,
            start_at=start_at,
            end_at=end_at,
            created_at=datetime.utcnow(),
        )
        session.add(post)
        await session.commit()
        await session.refresh(post)
        return post


async def get_active_posts() -> List[Post]:
    now = datetime.utcnow()
    async with SessionLocal() as session:
        result = await session.execute(
            select(Post)
            .where(Post.is_active == True)
            .where(or_(Post.start_at.is_(None), Post.start_at <= now))
            .where(or_(Post.end_at.is_(None), Post.end_at >= now))
            .order_by(Post.created_at.desc())
        )
        return list(result.scalars().all())


async def get_all_posts() -> List[Post]:
    async with SessionLocal() as session:
        result = await session.execute(
            select(Post).order_by(Post.created_at.desc())
        )
        return list(result.scalars().all())


async def get_post(post_id: int) -> Optional[Post]:
    async with SessionLocal() as session:
        return await session.get(Post, post_id)


async def update_post(post_id: int, **kwargs) -> bool:
    allowed = {
        "button_text", "content", "url", "url_button_text",
        "is_active", "start_at", "end_at",
    }
    async with SessionLocal() as session:
        post = await session.get(Post, post_id)
        if not post:
            return False
        for key, value in kwargs.items():
            if key in allowed:
                setattr(post, key, value)
        await session.commit()
        return True


async def delete_post(post_id: int) -> bool:
    async with SessionLocal() as session:
        post = await session.get(Post, post_id)
        if not post:
            return False
        await session.delete(post)
        await session.commit()
        return True


async def toggle_post(post_id: int) -> Optional[bool]:
    async with SessionLocal() as session:
        post = await session.get(Post, post_id)
        if not post:
            return None
        post.is_active = not post.is_active
        await session.commit()
        return post.is_active


# =========================================================
# دوال القنوات (الاشتراك الإجباري)
# =========================================================

async def get_all_channels() -> List[Channel]:
    async with SessionLocal() as session:
        result = await session.execute(
            select(Channel).order_by(Channel.created_at.asc())
        )
        return list(result.scalars().all())


async def get_channel(channel_id: int) -> Optional[Channel]:
    async with SessionLocal() as session:
        return await session.get(Channel, channel_id)


async def add_channel(
    username: str,
    link: str,
    name: str,
) -> Channel:
    async with SessionLocal() as session:
        ch = Channel(
            username=username,
            link=link,
            name=name,
            created_at=datetime.utcnow(),
        )
        session.add(ch)
        await session.commit()
        await session.refresh(ch)
        return ch


async def delete_channel(channel_id: int) -> bool:
    async with SessionLocal() as session:
        ch = await session.get(Channel, channel_id)
        if not ch:
            return False
        await session.delete(ch)
        await session.commit()
        return True


async def update_channel(channel_id: int, **kwargs) -> bool:
    allowed = {"username", "link", "name"}
    async with SessionLocal() as session:
        ch = await session.get(Channel, channel_id)
        if not ch:
            return False
        for k, v in kwargs.items():
            if k in allowed:
                setattr(ch, k, v)
        await session.commit()
        return True


# =========================================================
# دوال الفيديوهات (صفحة TikTok)
# =========================================================

async def add_video(
    storage_path: str,
    public_url: str,
    caption: str,
    added_by: int,
) -> Video:
    async with SessionLocal() as session:
        v = Video(
            storage_path=storage_path,
            public_url=public_url,
            caption=caption or "",
            added_by=added_by,
            created_at=datetime.utcnow(),
        )
        session.add(v)
        await session.commit()
        await session.refresh(v)
        return v


async def get_all_videos() -> List[Video]:
    async with SessionLocal() as session:
        result = await session.execute(
            select(Video).order_by(Video.created_at.desc())
        )
        return list(result.scalars().all())


async def get_video(video_id: int) -> Optional[Video]:
    async with SessionLocal() as session:
        return await session.get(Video, video_id)


async def delete_video(video_id: int) -> bool:
    async with SessionLocal() as session:
        v = await session.get(Video, video_id)
        if not v:
            return False
        await session.delete(v)
        await session.commit()
        return True
