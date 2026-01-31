#app\services\llm\demo.py
import asyncio

from app.services.llm.description import get_artwork_description, get_final_artwork_description


async def main():
    text = await get_artwork_description(
        title="Утро",
        author_name="Борис Кустодиев",
        language="ru",
    )
    print("\n--- Generated first step description ---\n", text)
    text = await get_final_artwork_description(
        title="Утро",
        author_name="Борис Кустодиев",
        language="ru",
        description=text
    )
    print("\n--- Generated final description ---\n", text)

if __name__ == "__main__":
    asyncio.run(main())