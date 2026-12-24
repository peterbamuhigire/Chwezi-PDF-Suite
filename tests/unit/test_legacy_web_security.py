"""The localhost web API must not leak the API key or act on client-supplied file paths."""

from io import BytesIO
from pathlib import Path

import pytest

pytest.importorskip("flask")
pytest.importorskip("google.genai")
pytest.importorskip("anthropic")
pytest.importorskip("openai")
pytest.importorskip("reportlab")
pytest.importorskip("PIL")

import web_interface

SECRET = "sk-test-secret-key"


@pytest.fixture
def client(tmp_path: Path, monkeypatch):
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    monkeypatch.setitem(web_interface.app.config, "UPLOAD_FOLDER", uploads)
    monkeypatch.setattr(web_interface, "_server_state", {}, raising=False)
    web_interface.app.config["TESTING"] = True
    with web_interface.app.test_client() as test_client:
        yield test_client


def configure(client, library: Path) -> None:
    response = client.post(
        "/api/settings",
        json={"ebooks_folder": str(library), "provider": "gemini", "api_key": SECRET},
    )
    assert response.status_code == 200


def upload(client, name: str = "book.pdf") -> dict:
    response = client.post(
        "/api/upload",
        data={"files": (BytesIO(b"%PDF-1.4\n"), name)},
        content_type="multipart/form-data",
    )
    [item] = response.get_json()["files"]
    return item


@pytest.mark.security
def test_settings_never_return_the_api_key(client, tmp_path: Path) -> None:
    configure(client, tmp_path / "library")

    response = client.get("/api/settings")

    assert SECRET not in response.get_data(as_text=True)
    assert response.get_json()["has_api_key"] is True
    cookie = response.headers.get("Set-Cookie", "") + client.get_cookie("session").value
    assert SECRET not in cookie


@pytest.mark.security
def test_blank_key_on_save_keeps_existing_key(client, tmp_path: Path) -> None:
    configure(client, tmp_path / "library")
    client.post("/api/settings", json={"ebooks_folder": str(tmp_path), "api_key": ""})

    assert client.get("/api/settings").get_json()["has_api_key"] is True


@pytest.mark.security
def test_cross_origin_writes_are_rejected(client, tmp_path: Path) -> None:
    response = client.post(
        "/api/settings",
        json={"ebooks_folder": str(tmp_path), "api_key": "attacker"},
        headers={"Origin": "https://evil.example"},
    )

    assert response.status_code == 403
    assert client.get("/api/settings").get_json()["has_api_key"] is False


@pytest.mark.security
def test_same_origin_writes_are_allowed(client, tmp_path: Path) -> None:
    response = client.post(
        "/api/settings",
        json={"ebooks_folder": str(tmp_path), "api_key": SECRET},
        headers={"Origin": "http://localhost"},
    )

    assert response.status_code == 200


@pytest.mark.security
def test_upload_response_exposes_no_server_path(client) -> None:
    item = upload(client)

    assert set(item) == {"id", "filename", "size"}


@pytest.mark.security
def test_organize_ignores_client_supplied_paths(client, tmp_path: Path) -> None:
    library = tmp_path / "library"
    configure(client, library)
    victim = tmp_path / "victim.pdf"
    victim.write_bytes(b"do not move")

    response = client.post(
        "/api/organize",
        json={
            "files": [{"id": "forged", "path": str(victim), "filename": "x.pdf", "category": "A"}]
        },
    )

    assert response.get_json()["organized"] == []
    assert victim.read_bytes() == b"do not move"


@pytest.mark.security
def test_organize_contains_hostile_category(client, tmp_path: Path) -> None:
    library = tmp_path / "library"
    configure(client, library)
    item = upload(client)

    response = client.post(
        "/api/organize",
        json={"files": [{**item, "category": "../../escaped", "rename": "..\\..\\evil"}]},
    )

    assert response.get_json()["organized"] == ["book.pdf"]
    moved = list(library.rglob("*.pdf"))
    assert len(moved) == 1
    assert moved[0].resolve().is_relative_to(library.resolve())
    assert not (tmp_path / "escaped").exists()


@pytest.mark.security
def test_sign_ignores_client_supplied_paths(client, tmp_path: Path) -> None:
    from PIL import Image

    png = BytesIO()
    Image.new("RGBA", (40, 20), (255, 0, 0, 255)).save(png, format="PNG")
    png.seek(0)
    client.post(
        "/api/signature/upload-image",
        data={"signature": (png, "sig.png")},
        content_type="multipart/form-data",
    )
    victim = tmp_path / "victim.pdf"
    victim.write_bytes(b"%PDF-1.4\n")

    response = client.post(
        "/api/signature/process",
        json={"files": [{"filename": "victim.pdf", "path": str(victim)}], "config": {}},
    )

    data = response.get_json()
    assert data["signed"] == []
    assert data["failed"][0]["error"] == "File not found"


@pytest.mark.security
@pytest.mark.parametrize("host", ["127.0.0.1:5000", "localhost:5000", "[::1]:5000"])
def test_loopback_hosts_with_matching_origin_are_allowed(client, tmp_path: Path, host) -> None:
    response = client.post(
        "/api/settings",
        json={"ebooks_folder": str(tmp_path), "api_key": SECRET},
        headers={"Host": host, "Origin": f"http://{host}"},
    )

    assert response.status_code == 200


@pytest.mark.security
def test_dns_rebinding_host_is_rejected(client, tmp_path: Path) -> None:
    response = client.post(
        "/api/settings",
        json={"ebooks_folder": str(tmp_path), "api_key": "attacker"},
        headers={"Host": "evil.example:5000", "Origin": "http://evil.example:5000"},
    )

    assert response.status_code == 403


@pytest.mark.security
def test_organize_tolerates_non_object_items(client, tmp_path: Path) -> None:
    configure(client, tmp_path / "library")

    response = client.post("/api/organize", json={"files": ["not-an-object", 7]})

    assert response.status_code == 200
    assert len(response.get_json()["failed"]) == 2


@pytest.mark.security
def test_content_analysis_defaults_off_and_is_stored(client, tmp_path: Path) -> None:
    assert client.get("/api/settings").get_json()["content_analysis"] is False

    client.post("/api/settings", json={"ebooks_folder": str(tmp_path), "content_analysis": True})

    assert client.get("/api/settings").get_json()["content_analysis"] is True


@pytest.mark.security
def test_idle_sessions_are_evicted_with_their_uploads(client, monkeypatch) -> None:
    item = upload(client)
    [state] = web_interface._server_state.values()
    upload_path = state["uploads"][item["id"]]
    assert upload_path.exists()

    clock = [web_interface.time.monotonic() + web_interface.SESSION_IDLE_SECONDS + 1]
    monkeypatch.setattr(web_interface.time, "monotonic", lambda: clock[0])
    with web_interface.app.test_client() as other:
        other.get("/api/settings")

    assert state not in web_interface._server_state.values()
    assert not upload_path.exists()


def test_local_preview_uses_original_unicode_upload_name(client, tmp_path):
    from pypdf import PdfWriter

    client.post(
        "/api/settings", json={"ebooks_folder": str(tmp_path / "library"), "provider": "local"}
    )
    doc = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(200, 200)
    writer.write(doc)
    doc.seek(0)
    [file] = client.post("/api/upload", data={"files": (doc, "Café___Menus.pdf")}).get_json()[
        "files"
    ]
    [row] = client.post("/api/analyze", json={"files": [file]}).get_json()["results"]
    assert row["filename"] == "Café___Menus.pdf"
    assert row["rename"] == "Café Menus.pdf"
    assert client.post("/api/organize", json={"files": [row]}).get_json()["moved_ids"] == [
        file["id"]
    ]
    assert len(list((tmp_path / "library").rglob("Café Menus.pdf"))) == 1


def test_same_name_signed_uploads_have_distinct_downloads(client, tmp_path):
    from PIL import Image
    from pypdf import PdfWriter

    png = BytesIO()
    Image.new("RGB", (40, 20), "black").save(png, "PNG")
    png.seek(0)
    client.post("/api/signature/upload-image", data={"signature": (png, "sig.png")})
    uploads = []
    for count in (1, 2):
        writer = PdfWriter()
        for _ in range(count):
            writer.add_blank_page(400, 550)
        data = BytesIO()
        writer.write(data)
        data.seek(0)
        uploads.append((data, "minutes.pdf"))
    files = client.post("/api/signature/upload-pdfs", data={"files": uploads}).get_json()["files"]
    signed = client.post("/api/signature/process", json={"files": files}).get_json()["signed"]
    assert len({item["download_id"] for item in signed}) == 2
    for count, item in enumerate(signed, 1):
        from pypdf import PdfReader

        url = "/api/signature/download/" + item["download_id"]
        with client.get(url) as response:
            assert len(PdfReader(BytesIO(response.data)).pages) == count
        with web_interface.app.test_client() as other:
            assert other.get(url).status_code == 404


def test_sign_only_rejects_empty_selection_and_applies_skip_list(client):
    from PIL import Image
    from pypdf import PdfReader, PdfWriter

    png = BytesIO()
    Image.new("RGB", (100, 40), "black").save(png, "PNG")
    png.seek(0)
    client.post("/api/signature/upload-image", data={"signature": (png, "mark.png")})
    writer = PdfWriter()
    for _ in range(6):
        writer.add_blank_page(595, 842)
    data = BytesIO()
    writer.write(data)
    data.seek(0)
    files = client.post(
        "/api/signature/upload-pdfs", data={"files": (data, "agreement.pdf")}
    ).get_json()["files"]
    url = "/api/signature/process"
    invalid = client.post(url, json={"files": files, "config": {"pages": ""}})
    assert invalid.status_code == 400
    config = {"pages": "1,3-5", "skipPages": "4", "xOffset": 3, "yOffset": 5}
    result = client.post(url, json={"files": files, "config": config}).get_json()
    assert result["signed"][0]["pages_signed"] == 3
    with client.get("/api/signature/download/" + result["signed"][0]["download_id"]) as response:
        pages = PdfReader(BytesIO(response.data)).pages
        assert [n for n, page in enumerate(pages, 1) if "/Contents" in page] == [1, 3, 5]
