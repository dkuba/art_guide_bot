#tests\test_parse_painting.py
import pytest

from app.services.parse_painting import find_painting_and_author_any_lang
from tests.testdata import (create_author_with_translations,
                            create_painting_with_translations)


@pytest.mark.asyncio
async def test_find_painting_and_author_any_lang(db):
    # --- Тестовые данные для EN и RU
    author1 = await create_author_with_translations(db, [
        {'language': 'en', 'name': 'Leonardo da Vinci'},
        {'language': 'ru', 'name': 'Леонардо да Винчи'},
    ])
    painting1 = await create_painting_with_translations(db, author1.id, [
        {'language': 'en', 'title': 'Mona Lisa', 'description': 'A famous portrait'},
        {'language': 'ru', 'title': 'Мона Лиза', 'description': 'Знаменитый портрет'},
    ])

    author2 = await create_author_with_translations(db, [
        {'language': 'en', 'name': 'Vincent van Gogh'},
        {'language': 'ru', 'name': 'Винсент ван Гог'},
    ])
    painting2 = await create_painting_with_translations(db, author2.id, [
        {'language': 'en', 'title': 'Starry Night', 'description': 'Night landscape'},
        {'language': 'ru', 'title': 'Звёздная ночь', 'description': 'Ночной пейзаж'},
    ])

    author3 = await create_author_with_translations(db, [
        {'language': 'ru', 'name': 'Василий Суриков'},
    ])
    painting3 = await create_painting_with_translations(db, author3.id, [
        {'language': 'ru', 'title': 'Утро стрелецкой казни', 'description': 'Историческое полотно'},
    ])

    author4 = await create_author_with_translations(db, [
        {'language': 'ru', 'name': 'Карл Брюллов'},
    ])

    painting4 = await create_painting_with_translations(db, author4.id, [
        {'language': 'ru', 'title': 'Итальянское утро', 'description': 'пейзаж'},
    ])

    author5 = await create_author_with_translations(db, [
        {'language': 'ru', 'name': 'Джотто ди Бондоне'},
    ])

    painting5 = await create_painting_with_translations(db, author5.id, [
        {'language': 'ru', 'title': 'Мадонна Оньиссанти', 'description': 'Богородица с младенцем'},
    ])

    # EN, точное совпадение
    p_id, a_id, _, _ = await find_painting_and_author_any_lang(db, "Mona Lisa Leonardo da Vinci")
    assert p_id == painting1.id
    assert a_id == author1.id

    # EN, фуззи-совпадение
    p_id, a_id, _, _ = await find_painting_and_author_any_lang(db, "Mona Liza Leonardo da Vinchi")
    assert p_id == painting1.id
    assert a_id == author1.id

    # RU, точное совпадение
    p_id, a_id, _, _ = await find_painting_and_author_any_lang(db, "Мона Лиза Леонардо да Винчи")
    assert p_id == painting1.id
    assert a_id == author1.id

    # RU, только картина
    p_id, a_id, _, _ = await find_painting_and_author_any_lang(db, "Мона Лиза")
    assert p_id == painting1.id
    assert a_id == author1.id

    # Ввод наоборот (сначала автор, потом картина) — НЕ найдёт
    p_id, a_id, _, _ = await find_painting_and_author_any_lang(db, "Леонардо да Винчи Мона Лиза")
    assert p_id == painting1.id
    assert a_id == author1.id

    # Вторая пара (EN)
    p_id, a_id, _, _ = await find_painting_and_author_any_lang(db, "Starry Night Vincent van Gogh")
    assert p_id == painting2.id
    assert a_id == author2.id

    # Вторая пара (RU)
    p_id, a_id, _, _ = await find_painting_and_author_any_lang(db, "Звёздная ночь Винсент ван Гог")
    assert p_id == painting2.id
    assert a_id == author2.id

    # Не найдено — будет инициирована генерация через LLM (но это вне функции поиска)
    p_id, a_id, _, _ = await find_painting_and_author_any_lang(db, "Неизвестная картина Неизвестный автор")
    assert p_id is None and a_id is None

    # Прямо "перевёрнутый" порядок для robustness
    p_id, a_id, _, _ = await find_painting_and_author_any_lang(db, "Vincent van Gogh Starry Night")
    assert p_id == painting2.id
    assert a_id == author2.id

    # assert на корректное игнорирование пустого ввода
    p_id, a_id, _, _ = await find_painting_and_author_any_lang(db, "")
    assert p_id is None and a_id is None

    p_id, a_id, _, _ = await find_painting_and_author_any_lang(db, "Утро стрелецкой казни")

    assert p_id == painting3.id
    assert a_id == author3.id

    p_id, a_id, _, _ = await find_painting_and_author_any_lang(db, "Итальянское утро брюллов")

    assert p_id == painting4.id
    assert a_id == author4.id

    p_id, a_id, _, _ = await find_painting_and_author_any_lang(db, "Мадонна онисанти джотто")

    assert p_id == painting5.id
    assert a_id == author5.id

    p_id, a_id, _, _ = await find_painting_and_author_any_lang(db, "Мадонна с младенцем джотто")
    assert p_id is None and a_id is None