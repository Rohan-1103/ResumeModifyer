import asyncio
import os
import re
from collections.abc import AsyncIterable
from pathlib import Path
from typing import Protocol


class StorageProvider(Protocol):
    async def save(self, key: str, content: AsyncIterable[bytes]) -> None: ...
    async def read(self, key: str) -> bytes: ...
    async def delete(self, key: str) -> None: ...
    async def exists(self, key: str) -> bool: ...


class LocalStorage:
    def __init__(self, root: Path, max_bytes: int) -> None:
        self.root = root.absolute()
        self.max_bytes = max_bytes

    def path(self, key: str) -> Path:
        if re.fullmatch(r"[0-9a-f]{32}/[0-9a-f]{32}\.(pdf|docx)", key) is None:
            raise ValueError("Invalid private storage key")
        path = self.root / key
        if any(
            p.is_symlink() or p.is_junction()
            for p in [self.root, *self.root.parents, path.parent, path]
        ):
            raise ValueError("Symbolic storage paths are forbidden")
        if not path.resolve().is_relative_to(self.root.resolve()):
            raise ValueError("Invalid private storage path")
        return path

    async def save(self, key: str, content: AsyncIterable[bytes]) -> None:
        path = self.path(key)
        await asyncio.to_thread(self.root.mkdir, mode=0o700, parents=True, exist_ok=True)
        await asyncio.to_thread(path.parent.mkdir, mode=0o700, parents=True, exist_ok=True)
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
        opening = asyncio.create_task(asyncio.to_thread(os.open, path, flags, 0o600))
        try:
            descriptor = await asyncio.shield(opening)
        except asyncio.CancelledError:
            # The thread can create a file after cancellation reaches this coroutine.
            # Acquire and close its descriptor before removing the incomplete upload.
            descriptor = await opening
            os.close(descriptor)
            await asyncio.to_thread(path.unlink, missing_ok=True)
            raise
        try:
            with os.fdopen(descriptor, "wb") as target:
                size = 0
                async for chunk in content:
                    size += len(chunk)
                    if size > self.max_bytes:
                        raise ValueError("Storage write exceeds file limit")
                    await asyncio.to_thread(target.write, chunk)
                await asyncio.to_thread(target.flush)
                await asyncio.to_thread(os.fsync, target.fileno())
        except BaseException:
            await asyncio.to_thread(path.unlink, missing_ok=True)
            raise

    async def read(self, key: str) -> bytes:
        path = self.path(key)

        def load() -> bytes:
            with path.open("rb") as source:
                result = source.read(self.max_bytes + 1)
            if len(result) > self.max_bytes:
                raise ValueError("Stored file exceeds limit")
            return result

        return await asyncio.to_thread(load)

    async def delete(self, key: str) -> None:
        await asyncio.to_thread(self.path(key).unlink, missing_ok=True)

    async def exists(self, key: str) -> bool:
        return await asyncio.to_thread(self.path(key).is_file)
