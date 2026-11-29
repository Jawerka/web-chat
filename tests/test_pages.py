"""Тесты HTML-страниц."""

from httpx import AsyncClient


async def test_chat_page(client: AsyncClient) -> None:
    """GET / отдаёт главную страницу чата."""
    response = await client.get("/")
    assert response.status_code == 200
    assert "web-chat" in response.text
    assert "/static/js/chat.js" in response.text


async def test_static_assets_require_revalidation(client: AsyncClient) -> None:
    """Неверсионированные /static ресурсы не должны залипать в эвристическом кеше."""
    response = await client.get("/static/css/tokens.css")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-cache"
    assert response.headers.get("etag")

    cached = await client.get(
        "/static/css/tokens.css",
        headers={"If-None-Match": response.headers["etag"]},
    )
    assert cached.status_code == 304
    assert cached.headers["cache-control"] == "no-cache"


async def test_pages_version_every_static_reference(client: AsyncClient) -> None:
    """Смена URL сбрасывает ресурсы, уже закешированные браузером без no-cache."""
    import re

    from app.api.static_assets import STATIC_ASSET_REV

    for path in ("/", "/login", "/health"):
        html = (await client.get(path)).text
        refs = re.findall(r'(?:href|src)="(/static/[^"]+)"', html)
        assert refs, path
        assert all("?v=" in ref for ref in refs), [r for r in refs if "?v=" not in r]
    assert f"/static/css/tokens.css?v={STATIC_ASSET_REV}" in (await client.get("/")).text


async def test_public_config(client: AsyncClient) -> None:
    """GET /api/config — публичные лимиты."""
    response = await client.get("/api/config")
    assert response.status_code == 200
    data = response.json()
    assert "max_upload_mb" in data
    assert "max_generated_images_per_turn" in data
    assert "public_base_url" in data
