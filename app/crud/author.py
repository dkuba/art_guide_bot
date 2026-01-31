#app\crud\author.py
# app/crud/author.py
"""
CRUD-логика для работы с авторами и их переводами.
"""

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.author import Author
from app.models.author_translation import AuthorTranslation
from app.schemas.author import AuthorCreate, AuthorTranslationCreate


class AuthorCRUD:
    async def get_multi(self, db: AsyncSession, language: str | None = None) -> list[Author]:
        stmt = select(Author).options(joinedload(Author.translations))
        result = await db.execute(stmt)
        authors = result.scalars().unique().all()

        if language:
            for author in authors:
                author.translations = [
                    t for t in author.translations if t.language == language
                ]

        return authors

    async def get(self, db: AsyncSession, author_id: int) -> Author | None:
        stmt = select(Author).where(Author.id == author_id).options(joinedload(Author.translations))
        result = await db.execute(stmt)
        return result.scalars().first()

    async def create(self, db: AsyncSession, author_in: AuthorCreate) -> Author:
        author = Author()
        db.add(author)
        await db.flush()

        translation = AuthorTranslation(
            author_id=author.id,
            language=author_in.translation.language,
            name=author_in.translation.name,
        )
        db.add(translation)

        await db.commit()
        await db.refresh(author)
        return author

    async def update_translation(
        self,
        db: AsyncSession,
        author_id: int,
        language: str,
        new_data: AuthorTranslationCreate,
    ) -> AuthorTranslation:
        stmt = select(AuthorTranslation).where(
            AuthorTranslation.author_id == author_id,
            AuthorTranslation.language == language
        )
        result = await db.execute(stmt)
        translation = result.scalars().first()

        if translation:
            translation.name = new_data.name
        else:
            translation = AuthorTranslation(
                author_id=author_id,
                language=language,
                name=new_data.name,
            )
            db.add(translation)

        await db.commit()
        await db.refresh(translation)
        return translation

    async def delete(self, db: AsyncSession, author_id: int) -> None:
        await db.execute(delete(Author).where(Author.id == author_id))
        await db.commit()


author_crud = AuthorCRUD()
