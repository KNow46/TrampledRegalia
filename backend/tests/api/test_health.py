import pytest
from httpx import AsyncClient


pytestmark = pytest.mark.asyncio


class TestHealthRoutes:
    async def test_root_returns_project_metadata(self, client: AsyncClient) -> None:
        response = await client.get("/")

        assert response.status_code == 200
        assert response.json() == {
            "name": "Trampled Regalia Backend",
            "version": "0.1.0",
        }

    async def test_health_returns_ok_status(self, client: AsyncClient) -> None:
        response = await client.get("/health")

        assert response.status_code == 200
        assert response.json() == {"status": "ok"}

    async def test_database_health_returns_ok_status(self, client: AsyncClient) -> None:
        response = await client.get("/health/db")

        assert response.status_code == 200
        assert response.json() == {"database": "ok"}
