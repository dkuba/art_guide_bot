#app\crud\painting.py
# app/crud/painting.py
"""
CRUD-логика для работы с картинами и их переводами.
"""

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.models.painting import Painting
from app.models.painting_translation import PaintingTranslation
from app.schemas.painting import PaintingCreate, PaintingTranslationCreate


class PaintingCRUD:
    async def get_multi(self, db: AsyncSession, language: str | None = None) -> list[Painting]:
        stmt = select(Painting).options(joinedload(Painting.translations))
        result = await db.execute(stmt)
        paintings = result.scalars().unique().all()

        if language:
            for painting in paintings:
                painting.translations = [
                    t for t in painting.translations if t.language == language
                ]

        return paintings

    async def get(self, db: AsyncSession, painting_id: int) -> Painting | None:
        stmt = select(Painting).where(Painting.id == painting_id).options(joinedload(Painting.translations))
        result = await db.execute(stmt)
        return result.scalars().first()

    async def create(self, db: AsyncSession, painting_in: PaintingCreate) -> Painting:
        painting = Painting(author_id=painting_in.author_id)
        db.add(painting)
        await db.flush()  # Получить ID

        translation_in: PaintingTranslationCreate = painting_in.translation
        translation = PaintingTranslation(
            painting_id=painting.id,
            language=translation_in.language,
            title=translation_in.title,
            description=translation_in.description,
        )
        db.add(translation)
        await db.commit()

        # >>> Здесь новый запрос с selectinload <<<
        stmt = (
            select(Painting)
            .options(selectinload(Painting.translations))
            .where(Painting.id == painting.id)
        )
        result = await db.execute(stmt)
        painting_with_translations = result.scalar_one()

        return painting_with_translations

    async def update_translation(
        self,
        db: AsyncSession,
        painting_id: int,
        language: str,
        new_data: PaintingTranslationCreate,
    ) -> PaintingTranslation:
        stmt = select(PaintingTranslation).where(
            PaintingTranslation.painting_id == painting_id,
            PaintingTranslation.language == language
        )
        result = await db.execute(stmt)
        translation = result.scalars().first()

        if translation:
            translation.title = new_data.title
            translation.description = new_data.description
        else:
            translation = PaintingTranslation(
                painting_id=painting_id,
                language=language,
                title=new_data.title,
                description=new_data.description,
            )
            db.add(translation)

        await db.commit()
        await db.refresh(translation)
        return translation

    async def delete(self, db: AsyncSession, painting_id: int) -> None:
        await db.execute(delete(Painting).where(Painting.id == painting_id))
        await db.commit()


painting_crud = PaintingCRUD()
