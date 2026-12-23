import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app, settings, MigrationMaintenanceMiddleware
from app.scripts import seed_demo_user, seed_demo_papers


@pytest.mark.asyncio
async def test_maintenance_blocks_api_and_keeps_health(monkeypatch):
    monkeypatch.setattr(settings, "MIGRATION_MAINTENANCE_MODE", True)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        for method, path in [("GET", "/api/v1/papers"), ("POST", "/api/v1/auth/login"), ("POST", "/api/v1/chat")]:
            response = await client.request(method, path)
            assert response.status_code == 503
            assert response.headers["Retry-After"] == "120"
        response = await client.get("/health")
        assert response.status_code == 200
        assert response.json()["maintenance"] is True


@pytest.mark.asyncio
async def test_websocket_is_rejected_in_maintenance(monkeypatch):
    monkeypatch.setattr(settings, "MIGRATION_MAINTENANCE_MODE", True)
    calls = []
    async def fail_app(*args):
        raise AssertionError("Websocket reached app")
    async def send(msg):
        calls.append(msg)
    middleware = MigrationMaintenanceMiddleware(fail_app)
    await middleware({"type": "websocket", "path": "/api/v1/ws/test"}, None, send)
    assert calls == [{"type":"websocket.close","code":1013}]


@pytest.mark.asyncio
async def test_seed_scripts_skip_in_maintenance(monkeypatch):
    monkeypatch.setattr(settings, "MIGRATION_MAINTENANCE_MODE", True)
    async def forbidden():
        raise AssertionError("Seed attempted in maintenance")
    monkeypatch.setattr(seed_demo_user, "seed_demo_user", forbidden)
    monkeypatch.setattr(seed_demo_papers, "seed", forbidden)
    await seed_demo_user.main()
    await seed_demo_papers.main()
