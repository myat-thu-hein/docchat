from fastapi import FastAPI
from httpx import AsyncClient

from app.core.config import Settings
from tests.conftest import HANDBOOK_PDF, create_collection, make_client, register, upload


async def test_pdf_upload_is_processed_to_ready(user_client: AsyncClient) -> None:
    collection = await create_collection(user_client)

    document = await upload(user_client, collection["id"], HANDBOOK_PDF)

    # Celery runs inline in tests, so processing has finished by now.
    status = (await user_client.get(f"/documents/{document['id']}")).json()
    assert status["status"] == "ready", status
    assert status["page_count"] == 6
    assert status["chunk_count"] >= 6
    listed = (await user_client.get(f"/collections/{collection['id']}/documents")).json()
    assert [d["filename"] for d in listed] == [HANDBOOK_PDF.name]
    counts = (await user_client.get(f"/collections/{collection['id']}")).json()
    assert counts["document_count"] == counts["ready_count"] == 1


async def test_text_upload_and_page_viewer(user_client: AsyncClient) -> None:
    collection = await create_collection(user_client)
    text = "# Notes\n\nThe mitochondria is the powerhouse of the cell.\n\nSecond paragraph."

    document = await upload(user_client, collection["id"], name="notes.md", data=text.encode())

    page = (await user_client.get(f"/documents/{document['id']}/pages", params={"page": 1})).json()
    assert page["page_count"] == 1
    assert "powerhouse of the cell" in page["text"]
    missing = await user_client.get(f"/documents/{document['id']}/pages", params={"page": 9})
    assert missing.status_code == 404


async def test_original_file_can_be_downloaded(user_client: AsyncClient) -> None:
    collection = await create_collection(user_client)
    document = await upload(user_client, collection["id"], HANDBOOK_PDF)

    response = await user_client.get(f"/documents/{document['id']}/file")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content == HANDBOOK_PDF.read_bytes()


async def test_unsupported_and_invalid_files_are_rejected(user_client: AsyncClient) -> None:
    collection = await create_collection(user_client)
    url = f"/collections/{collection['id']}/documents"

    exe = await user_client.post(url, files={"file": ("tool.exe", b"MZ...")})
    fake_pdf = await user_client.post(url, files={"file": ("paper.pdf", b"<html>not a pdf</html>")})
    empty = await user_client.post(url, files={"file": ("empty.txt", b"")})

    assert exe.status_code == 415 and exe.json()["error"]["code"] == "unsupported_file"
    assert fake_pdf.status_code == 415
    assert empty.status_code == 400 and empty.json()["error"]["code"] == "empty_file"


async def test_files_over_the_size_limit_are_rejected(
    user_client: AsyncClient, settings: Settings
) -> None:
    settings.max_upload_mb = 1
    collection = await create_collection(user_client)

    response = await user_client.post(
        f"/collections/{collection['id']}/documents",
        files={"file": ("big.txt", b"a" * (1_048_576 + 10))},
    )

    assert response.status_code == 413
    assert "limit is 1 MB" in response.json()["error"]["message"]


async def test_pdf_without_text_fails_with_a_clear_message(user_client: AsyncClient) -> None:
    from io import BytesIO

    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buffer = BytesIO()
    writer.write(buffer)
    collection = await create_collection(user_client)

    document = await upload(user_client, collection["id"], name="scan.pdf", data=buffer.getvalue())

    status = (await user_client.get(f"/documents/{document['id']}")).json()
    assert status["status"] == "failed"
    assert "OCR" in status["error_message"]


async def test_daily_upload_limit(user_client: AsyncClient, settings: Settings) -> None:
    settings.daily_upload_limit = 1
    collection = await create_collection(user_client)
    await upload(user_client, collection["id"], name="one.txt", data=b"first file")

    response = await user_client.post(
        f"/collections/{collection['id']}/documents", files={"file": ("two.txt", b"second")}
    )

    assert response.status_code == 429
    assert response.json()["error"]["code"] == "limit_exceeded"
    assert "daily limit of 1 uploads" in response.json()["error"]["message"]


async def test_delete_document(user_client: AsyncClient) -> None:
    collection = await create_collection(user_client)
    document = await upload(user_client, collection["id"], name="a.txt", data=b"some text")

    assert (await user_client.delete(f"/documents/{document['id']}")).status_code == 204
    assert (await user_client.get(f"/documents/{document['id']}")).status_code == 404


async def test_documents_are_private(app: FastAPI, user_client: AsyncClient) -> None:
    collection = await create_collection(user_client)
    document = await upload(user_client, collection["id"], name="secret.txt", data=b"secret")

    async with make_client(app) as other:
        await register(other)
        assert (await other.get(f"/documents/{document['id']}/file")).status_code == 404
        response = await other.post(
            f"/collections/{collection['id']}/documents", files={"file": ("x.txt", b"x")}
        )
        assert response.status_code == 404


async def test_failed_document_can_be_retried(user_client: AsyncClient, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    collection = await create_collection(user_client)
    from app.services import processing

    real_download = processing.storage.download_bytes
    monkeypatch.setattr(
        processing.storage,
        "download_bytes",
        lambda key: (_ for _ in ()).throw(RuntimeError("S3 down")),
    )
    document = await upload(
        user_client, collection["id"], name="notes.txt", data=b"The launch is on March 14."
    )
    assert (await user_client.get(f"/documents/{document['id']}")).json()["status"] == "failed"

    monkeypatch.setattr(processing.storage, "download_bytes", real_download)
    response = await user_client.post(f"/documents/{document['id']}/retry")

    assert response.status_code == 202
    assert (await user_client.get(f"/documents/{document['id']}")).json()["status"] == "ready"
    again = await user_client.post(f"/documents/{document['id']}/retry")
    assert again.status_code == 400 and again.json()["error"]["code"] == "not_failed"


async def test_inline_mode_processes_without_a_worker(
    user_client: AsyncClient, settings: Settings
) -> None:
    """BACKGROUND_MODE=inline (free hosting): processing runs in an API thread."""
    import asyncio

    settings.background_mode = "inline"
    collection = await create_collection(user_client)
    document = await upload(
        user_client, collection["id"], name="inline.txt", data=b"Inline processing works."
    )

    for _ in range(50):
        status = (await user_client.get(f"/documents/{document['id']}")).json()["status"]
        if status == "ready":
            break
        await asyncio.sleep(0.1)
    assert status == "ready"
    health = (await user_client.get("/health")).json()
    assert health["redis"] == "skipped" and health["status"] == "ok"


async def test_inline_mode_resumes_queued_jobs_and_fails_interrupted_ones(
    user_client: AsyncClient, settings: Settings
) -> None:
    import asyncio

    from app.db.session import sync_session
    from app.models import Document, DocumentStatus
    from app.workers.background import resume_unfinished_jobs

    collection = await create_collection(user_client)
    queued = await upload(user_client, collection["id"], name="q.txt", data=b"Waiting in line.")
    cut = await upload(user_client, collection["id"], name="cut.txt", data=b"Cut off mid-way.")
    with sync_session() as db:  # simulate a restart: one waiting, one halfway through
        db.get(Document, queued["id"]).status = DocumentStatus.QUEUED  # type: ignore[union-attr]
        db.get(Document, cut["id"]).status = DocumentStatus.EMBEDDING  # type: ignore[union-attr]
        db.commit()

    settings.background_mode = "inline"
    assert resume_unfinished_jobs() >= 1
    for _ in range(50):
        if (await user_client.get(f"/documents/{queued['id']}")).json()["status"] == "ready":
            break
        await asyncio.sleep(0.1)
    assert (await user_client.get(f"/documents/{queued['id']}")).json()["status"] == "ready"

    failed = (await user_client.get(f"/documents/{cut['id']}")).json()
    assert failed["status"] == "failed"
    assert "Retry" in failed["error_message"]
