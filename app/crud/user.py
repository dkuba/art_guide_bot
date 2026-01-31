# app/crud/user.py
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.user import User


class UserCRUD:
    async def get_by_telegram_id(self, db: AsyncSession, telegram_id: int) -> User | None:
        """
        Возвращает пользователя по telegram_id с предзагруженной связью subscription.
        Это важно, потому что в модели у связи стоит lazy='raise_on_sql'.
        """
        stmt = (
            select(User)
            .where(User.telegram_id == telegram_id)
            .options(selectinload(User.subscription))  # 👈 предзагрузка 1-к-1
            .limit(1)
        )
        return (await db.execute(stmt)).scalars().first()

    async def get_by_id(self, db: AsyncSession, user_id: int) -> User | None:
        """
        Возвращает пользователя по id с предзагруженной связью subscription.
        """
        stmt = (
            select(User)
            .where(User.id == user_id)
            .options(selectinload(User.subscription))  # 👈 предзагрузка 1-к-1
            .limit(1)
        )
        return (await db.execute(stmt)).scalars().first()

    async def create(self, db: AsyncSession, telegram_id: int, name: str, language: str = "ru") -> User:
        user = User(telegram_id=telegram_id, language=language, name=name)
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return user


user_crud = UserCRUD()
