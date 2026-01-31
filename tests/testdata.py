#tests\testdata.py
from app.models.author import Author
from app.models.author_translation import AuthorTranslation
from app.models.painting import Painting
from app.models.painting_translation import PaintingTranslation


async def create_author_with_translations(db, translations):
    """
    translations: list of dicts like {'language': 'en', 'name': 'Leonardo da Vinci'}
    """
    author = Author()
    db.add(author)
    await db.flush()
    for tr in translations:
        db.add(AuthorTranslation(author_id=author.id, **tr))
    await db.flush()
    return author

async def create_painting_with_translations(db, author_id, translations):
    """
    translations: list of dicts like {'language': 'en', 'title': 'Mona Lisa', 'description': 'A famous portrait'}
    """
    painting = Painting(author_id=author_id)
    db.add(painting)
    await db.flush()
    for tr in translations:
        db.add(PaintingTranslation(painting_id=painting.id, **tr))
    await db.flush()
    return painting
