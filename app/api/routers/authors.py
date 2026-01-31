#app\api\routers\authors.py
"""
Роутер для работы с авторами и их переводами.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud.author import author_crud
from app.db.session import get_db
from app.models.author_translation import AuthorTranslation
from app.schemas.author import (AuthorCreate, AuthorRead,
                                AuthorTranslationCreate, AuthorTranslationRead)

router = APIRouter(prefix="/authors", tags=["authors"])


@router.get("/", response_model=list[AuthorRead])
async def list_authors(language: str | None = None, db: AsyncSession = Depends(get_db)):
    return await author_crud.get_multi(db, language)


@router.get("/{author_id}", response_model=AuthorRead)
async def get_author(author_id: int, db: AsyncSession = Depends(get_db)):
    author = await author_crud.get(db, author_id)
    if not author:
        raise HTTPException(status_code=404, detail="Author not found")
    return author


@router.post("/", response_model=AuthorRead)
async def create_author(author_in: AuthorCreate, db: AsyncSession = Depends(get_db)):
    return await author_crud.create(db, author_in)


@router.patch("/{author_id}/translation", response_model=AuthorTranslationRead)
async def update_translation(
    author_id: int,
    translation: AuthorTranslationCreate,
    db: AsyncSession = Depends(get_db),
):
    return await author_crud.update_translation(db, author_id, translation.language, translation)


@router.get("/{author_id}/translation/{language}", response_model=AuthorTranslationRead)
async def get_translation(author_id: int, language: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(AuthorTranslation).where(
            and_(
                AuthorTranslation.author_id == author_id,
                AuthorTranslation.language == language
            )
        )
    )
    translation = result.scalars().first()
    if not translation:
        raise HTTPException(status_code=404, detail="Translation not found")
    return translation


@router.delete("/{author_id}")
async def delete_author(author_id: int, db: AsyncSession = Depends(get_db)):
    await author_crud.delete(db, author_id)
    return {"detail": "Deleted"}
