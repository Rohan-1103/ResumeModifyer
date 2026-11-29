"""Connectivity only; U02 owns persistence and migrations."""

import asyncio
from typing import Any

import asyncpg
from fastapi import Request

from app.core.config import Settings


async def check_database(settings: Settings) -> bool:
    connection: Any = None
    try:
        async with asyncio.timeout(settings.database_connect_timeout_seconds):
            connection = await asyncpg.connect(
                settings.database_url.get_secret_value().replace(
                    "postgresql+asyncpg://", "postgresql://", 1
                ),
                timeout=settings.database_connect_timeout_seconds,
            )
            return bool(await connection.fetchval("SELECT 1") == 1)
    except (OSError, TimeoutError, ValueError, asyncpg.PostgresError):
        return False
    finally:
        if connection is not None:
            # Bound cleanup as well as connection/query time. Never leak driver errors.
            try:
                async with asyncio.timeout(settings.database_connect_timeout_seconds):
                    await connection.close()
            except (OSError, TimeoutError, asyncpg.PostgresError):
                connection.terminate()


async def database_ready(request: Request) -> bool:
    settings: Settings = request.app.state.settings
    return await check_database(settings)
