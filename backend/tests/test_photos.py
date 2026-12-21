import io

from httpx import AsyncClient
from PIL import Image

from app.core.config import get_settings
from app.integrations.storage import get_storage
from tests.conftest import profile, register_owner


def image_bytes(size: tuple[int, int] = (2400, 1200), kind: str = "JPEG") -> bytes:
    exif = Image.Exif()
    exif[0x010F] = "SecretCameraMake"
    out = io.BytesIO()
    Image.new("RGB", size, "teal").save(out, kind, exif=exif)
    return out.getvalue()


async def with_business(client: AsyncClient) -> None:
    await register_owner(client)
    assert (await client.put("/owner/business", json=profile())).status_code == 200


async def test_photo_is_resized_and_metadata_removed(client: AsyncClient) -> None:
    await with_business(client)
    original = image_bytes()
    assert b"SecretCameraMake" in original
    response = await client.post("/owner/photos", content=original)
    assert response.status_code == 201
    assert (response.json()["width"], response.json()["height"]) == (1600, 800)

    served = await client.get(f"/photos/{response.json()['id']}")
    assert served.headers["content-type"] == "image/webp"
    assert b"SecretCameraMake" not in served.content
    assert Image.open(io.BytesIO(served.content)).size == (1600, 800)


async def test_deleting_a_photo_removes_the_file(client: AsyncClient) -> None:
    await with_business(client)
    photo = (await client.post("/owner/photos", content=image_bytes())).json()["id"]
    assert (await client.delete(f"/owner/photos/{photo}")).status_code == 204
    assert (await client.get(f"/photos/{photo}")).status_code == 404
    assert (await client.get("/owner/business")).json()["photos"] == []


async def test_files_that_are_not_photos_are_refused(client: AsyncClient) -> None:
    await with_business(client)
    gif = image_bytes((10, 10), "PNG").replace(b"PNG", b"XXX")
    svg = b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>"
    for body in (b"", svg, gif, image_bytes()[:500]):
        assert (await client.post("/owner/photos", content=body)).status_code == 409
    too_big = b"x" * (get_settings().max_photo_bytes + 1)
    assert (await client.post("/owner/photos", content=too_big)).status_code == 413


async def test_photo_limit(client: AsyncClient) -> None:
    await with_business(client)
    small = image_bytes((20, 20))
    for _ in range(get_settings().max_photos):
        assert (await client.post("/owner/photos", content=small)).status_code == 201
    assert (await client.post("/owner/photos", content=small)).status_code == 409


async def test_photo_needs_a_business(client: AsyncClient) -> None:
    await register_owner(client)
    assert (await client.post("/owner/photos", content=image_bytes())).status_code == 404
    client.cookies.clear()
    assert (await client.post("/owner/photos", content=image_bytes())).status_code == 401
    assert get_storage() is not None
