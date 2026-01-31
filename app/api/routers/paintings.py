#app\api\routers\paintings.py
"""
Роутер для работы с картинами и их переводами.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud.painting import painting_crud
from app.db.session import get_db
from app.models.audio import Audio, AudioType
from app.models.painting_translation import PaintingTranslation
from app.schemas.painting import (PaintingCreate, PaintingRead,
                                  PaintingTranslationCreate,
                                  PaintingTranslationRead)
from app.services.s3 import download_from_s3
from app.tasks.generate_description import generate_description_and_audio
from app.utils.ids import tid

router = APIRouter(prefix="/paintings", tags=["paintings"])


@router.get("/", response_model=list[PaintingRead])
async def list_paintings(
    language: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    return await painting_crud.get_multi(db, language)


@router.get("/{painting_id}", response_model=PaintingRead)
async def get_painting(
    painting_id: int,
    db: AsyncSession = Depends(get_db),
):
    painting = await painting_crud.get(db, painting_id)
    if not painting:
        raise HTTPException(status_code=404, detail="Painting not found")
    return painting


@router.post("/", response_model=PaintingRead)
async def create_painting(
    painting_in: PaintingCreate,
    db: AsyncSession = Depends(get_db),
):
    return await painting_crud.create(db, painting_in)


@router.patch("/{painting_id}/translation", response_model=PaintingTranslationRead)
async def update_translation(
    painting_id: int,
    translation: PaintingTranslationCreate,
    db: AsyncSession = Depends(get_db),
):
    return await painting_crud.update_translation(db, painting_id, translation.language, translation)


@router.get("/{painting_id}/translation/{language}", response_model=PaintingTranslationRead)
async def get_translation_by_language(
    painting_id: int,
    language: str,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(PaintingTranslation).where(
            and_(
                PaintingTranslation.painting_id == painting_id,
                PaintingTranslation.language == language
            )
        )
    )
    translation = result.scalars().first()
    if not translation:
        raise HTTPException(status_code=404, detail="Translation not found")
    return translation


@router.delete("/{painting_id}")
async def delete_painting(
    painting_id: int,
    db: AsyncSession = Depends(get_db),
):
    await painting_crud.delete(db, painting_id)
    return {"detail": "Deleted"}


@router.post("/{painting_id}/generate")
async def trigger_generation(
    painting_id: int,
    language: str = Query(..., min_length=2, max_length=5),
    db: AsyncSession = Depends(get_db)
):
    """
    Триггер генерации перевода и озвучки для существующей картины (если перевода нет).
    """
    painting = await painting_crud.get(db, painting_id)
    if not painting:
        raise HTTPException(status_code=404, detail="Painting not found")

    # Запускаем задачу Celery (асинхронно)
    task_id = tid("gdaa", str(painting_id), language)
    generate_description_and_audio.apply_async(args=[painting_id, language], task_id=task_id, ignore_result=True)

    return {"detail": f"Generation task queued for painting {painting_id} in language '{language}'."}


@router.get("/{painting_id}/audio/{language}")
async def get_painting_audio(
    painting_id: int,
    language: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Вернуть сам .ogg (audio/ogg).
    Если файла ещё нет — запуск генерации и ответ 'pending'.
    """
    # Проверяем наличие аудио
    result = await db.execute(
        select(Audio).where(
            and_(
                Audio.painting_id == painting_id,
                Audio.language == language,
                Audio.type == AudioType.DESCRIPTION
            )
        )
    )
    audio = result.scalars().first()
    if audio:
        data = await download_from_s3(audio.s3_path)
        filename = f"painting_{painting_id}_{language}.ogg"
        return StreamingResponse(
            iter([data]),
            media_type="audio/ogg",
            headers={"Content-Disposition": f'inline; filename="{filename}"'}
        )

    # Проверяем наличие текста (перевода)
    result = await db.execute(
        select(PaintingTranslation).where(
            and_(
                PaintingTranslation.painting_id == painting_id,
                PaintingTranslation.language == language
            )
        )
    )
    translation = result.scalars().first()

    if translation:
        # Есть текст — инициируем TTS (задача Celery)
        task_id = tid("gdaa", str(painting_id), language)
        generate_description_and_audio.apply_async(args=[painting_id, language], task_id=task_id, ignore_result=True)
        return {"detail": "Audio not found, generation task queued.", "status": "pending"}

    # Нет ни аудио, ни текста — инициируем полный цикл генерации (описание + аудио)
    painting = await painting_crud.get(db, painting_id)

    if not painting:
        raise HTTPException(status_code=404, detail="Painting not found")

    task_id = tid("gdaa", str(painting_id), language)
    generate_description_and_audio.apply_async(args=[painting_id, language], task_id=task_id, ignore_result=True)
    return {"detail": "Description and audio not found, full generation task queued.",
            "status": "pending"}
