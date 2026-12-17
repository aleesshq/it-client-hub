from contextlib import asynccontextmanager

import httpx
import pytest

from app.main import create_app


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def open_api(tmp_path):
    @asynccontextmanager
    async def open_client():
        app = create_app(tmp_path / "test.sqlite3")
        async with app.router.lifespan_context(app):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
                yield client

    return open_client


@pytest.fixture
async def api(open_api):
    async with open_api() as client:
        yield client
