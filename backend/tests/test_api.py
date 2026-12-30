import os
import tempfile
from io import BytesIO
from uuid import uuid4

from fastapi.testclient import TestClient
from PIL import Image

# Keep test accounts out of the real database.
os.environ["AUTH_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")

from app.api.main import app


client = TestClient(app)


def make_image() -> bytes:
    image = Image.new("RGB", (64, 64), (180, 120, 190))
    buffer = BytesIO()
    image.save(buffer, format="JPEG")
    return buffer.getvalue()


def auth_headers() -> dict:
    account = {"name": "Test", "email": f"{uuid4().hex}@example.com", "password": "password123"}
    token = client.post("/auth/signup", json=account).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_auth_flow() -> None:
    account = {"name": "Asha", "email": "asha@example.com", "password": "password123"}
    assert client.post("/auth/signup", json=account).status_code == 201
    assert client.post("/auth/signup", json=account).status_code == 409
    assert client.post("/auth/login", json={**account, "password": "wrongpass1"}).status_code == 401
    token = client.post("/auth/login", json=account).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/auth/me", headers=headers).json()["email"] == account["email"]
    assert client.post("/auth/logout", headers=headers).status_code == 204
    assert client.get("/auth/me", headers=headers).status_code == 401


def test_classify_requires_login() -> None:
    files = {"file": ("sample.jpg", make_image(), "image/jpeg")}
    assert client.post("/classify", files=files).status_code == 401


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_species_lookup() -> None:
    response = client.get("/species/0")
    assert response.status_code == 200
    assert response.json()["name"] == "Staphylococcus aureus"


def test_classify_image() -> None:
    response = client.post(
        "/classify",
        files={"file": ("sample.jpg", make_image(), "image/jpeg")},
        headers=auth_headers(),
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data["top3"]) == 3
    assert data["heatmap_url"].startswith("data:image/png;base64,")
    assert data["clinical_info"]["id"] == data["top3"][0]["class_id"]
