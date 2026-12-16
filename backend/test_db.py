
import asyncio

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import settings


async def main():
    engine = create_async_engine(settings.DATABASE_URL)

    try:
        async with engine.connect() as connection:
            result = await connection.execute(text("SELECT 1"))

            print("DATABASE CONNECTED:", result.scalar())

    except Exception as error:
        print("DATABASE ERROR:", repr(error))

    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
