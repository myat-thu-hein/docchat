import json
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.core.config import Settings
from app.services import llm
from app.services.chat_service import NOT_FOUND_MESSAGE, used_citation_numbers
from app.services.retrieval import reciprocal_rank_fusion
from tests.conftest import BEES_PDF, HANDBOOK_PDF, create_collection, make_client, register, upload


def parse_sse(body: str) -> list[tuple[str, Any]]:
    events = []
    for block in body.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((lines["event"], json.loads(lines["data"])))
    return events


async def ask(client: AsyncClient, conversation_id: str, question: str) -> list[tuple[str, Any]]:
    response = await client.post(
        f"/conversations/{conversation_id}/ask", json={"question": question}
    )
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")
    return parse_sse(response.text)


@pytest.fixture
async def library(user_client: AsyncClient) -> dict[str, Any]:
    collection = await create_collection(user_client, "Library")
    handbook = await upload(user_client, collection["id"], HANDBOOK_PDF)
    bees = await upload(user_client, collection["id"], BEES_PDF)
    conversation = (
        await user_client.post("/conversations", json={"collection_id": collection["id"]})
    ).json()
    return {
        "collection": collection,
        "handbook": handbook,
        "bees": bees,
        "conversation": conversation,
    }


async def test_answer_streams_with_citations_to_the_right_page(
    user_client: AsyncClient, library: dict[str, Any]
) -> None:
    events = await ask(
        user_client, library["conversation"]["id"], "How much is the home office stipend?"
    )

    names = [name for name, _ in events]
    assert names[0] == "sources" and names[-1] == "done"
    assert names.count("token") > 1  # streamed in pieces
    sources = events[0][1]["citations"]
    assert 1 <= len(sources) <= 6
    top = sources[0]
    assert top["filename"] == HANDBOOK_PDF.name and top["page_number"] == 3
    assert "stipend" in top["content"]

    done = events[-1][1]
    assert "[1]" in done["message"]["content"]
    assert [c["index"] for c in done["message"]["citations"]] == [1]  # only citations used
    assert done["conversation"]["title"] == "How much is the home office stipend?"


async def test_unclear_matches_are_sent_flagged_as_uncertain(
    user_client: AsyncClient, library: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Nothing scores as clearly relevant: instead of refusing outright, the model gets the
    best few passages with a note telling it to say "couldn't find" if they don't answer."""
    seen: list[str] = []

    class Spy:
        async def stream(self, system: str, messages: list[dict[str, str]]):  # type: ignore[no-untyped-def]
            seen.append(messages[-1]["content"])
            yield NOT_FOUND_MESSAGE

    monkeypatch.setattr("app.services.chat_service.get_llm", lambda: Spy())

    events = await ask(
        user_client,
        library["conversation"]["id"],
        "Explain quantum chromodynamics gluon confinement",
    )

    assert 1 <= len(events[0][1]["citations"]) <= 4
    assert "wasn't sure these passages match" in seen[0]
    assert events[-1][1]["message"]["content"] == NOT_FOUND_MESSAGE
    assert events[-1][1]["message"]["citations"] == []


async def test_empty_collection_answers_not_found_without_calling_the_model(
    user_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    collection = await create_collection(user_client)
    conversation = (
        await user_client.post("/conversations", json={"collection_id": collection["id"]})
    ).json()

    class MustNotBeCalled:
        async def stream(self, system: str, messages: list[dict[str, str]]):  # type: ignore[no-untyped-def]
            raise AssertionError("the model must not be called")
            yield ""  # pragma: no cover

    monkeypatch.setattr("app.services.chat_service.get_llm", lambda: MustNotBeCalled())
    events = await ask(user_client, conversation["id"], "Anything?")

    assert events[0] == ("sources", {"citations": []})
    assert events[-1][1]["message"]["content"] == NOT_FOUND_MESSAGE


def test_follow_up_questions_are_searched_with_the_previous_question() -> None:
    from app.services.retrieval import search_text

    previous = "How many vacation days do employees get?"
    assert search_text("And how many can be carried over?", previous).startswith(previous)
    assert search_text("Explain it in more detail", previous).startswith(previous)
    standalone = "What are the security rules for public Wi-Fi on company laptops?"
    assert search_text(standalone, previous) == standalone
    assert search_text("Short one?", None) == "Short one?"


async def test_follow_up_finds_the_right_passage(
    user_client: AsyncClient, library: dict[str, Any]
) -> None:
    conversation_id = library["conversation"]["id"]
    await ask(user_client, conversation_id, "How many vacation days do employees get?")

    events = await ask(user_client, conversation_id, "And what about carried over ones?")

    top = events[0][1]["citations"][0]
    assert "carried over" in top["content"]


async def test_conversation_scoped_to_selected_documents(
    user_client: AsyncClient, library: dict[str, Any]
) -> None:
    scoped = await user_client.post(
        "/conversations",
        json={
            "collection_id": library["collection"]["id"],
            "document_ids": [library["bees"]["id"]],
        },
    )
    assert scoped.status_code == 201

    events = await ask(user_client, scoped.json()["id"], "What does the waggle dance communicate?")

    assert {s["document_id"] for s in events[0][1]["citations"]} == {library["bees"]["id"]}


async def test_scope_rejects_documents_from_other_collections(
    user_client: AsyncClient, library: dict[str, Any]
) -> None:
    other = await create_collection(user_client)
    response = await user_client.post(
        "/conversations",
        json={"collection_id": other["id"], "document_ids": [library["bees"]["id"]]},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_documents"


async def test_history_is_saved_in_order(user_client: AsyncClient, library: dict[str, Any]) -> None:
    conversation_id = library["conversation"]["id"]
    await ask(user_client, conversation_id, "How many vacation days do employees get?")
    await ask(user_client, conversation_id, "And how many can be carried over?")

    messages = (await user_client.get(f"/conversations/{conversation_id}/messages")).json()

    assert [m["role"] for m in messages] == ["user", "assistant", "user", "assistant"]
    assert messages[0]["content"] == "How many vacation days do employees get?"
    assert messages[1]["citations"][0]["page_number"] >= 1


async def test_conversation_rename_list_and_delete(
    user_client: AsyncClient, library: dict[str, Any]
) -> None:
    conversation_id = library["conversation"]["id"]
    collection_id = library["collection"]["id"]

    renamed = await user_client.patch(
        f"/conversations/{conversation_id}", json={"title": "Benefits"}
    )
    listed = (
        await user_client.get("/conversations", params={"collection_id": collection_id})
    ).json()

    assert renamed.json()["title"] == "Benefits"
    assert [c["title"] for c in listed] == ["Benefits"]
    assert (await user_client.delete(f"/conversations/{conversation_id}")).status_code == 204
    assert (await user_client.get(f"/conversations/{conversation_id}")).status_code == 404


async def test_daily_question_limit(
    user_client: AsyncClient, library: dict[str, Any], settings: Settings
) -> None:
    settings.daily_question_limit = 1
    conversation_id = library["conversation"]["id"]
    await ask(user_client, conversation_id, "What are the core hours?")

    response = await user_client.post(
        f"/conversations/{conversation_id}/ask", json={"question": "Another one?"}
    )
    usage = (await user_client.get("/usage")).json()

    assert response.status_code == 429
    assert response.json()["error"]["code"] == "limit_exceeded"
    assert usage["questions_today"] == 1 and usage["question_limit"] == 1
    assert usage["uploads_today"] == 2


async def test_missing_api_key_fails_before_saving_anything(
    user_client: AsyncClient, library: dict[str, Any], settings: Settings
) -> None:
    settings.llm_provider = "anthropic"
    settings.anthropic_api_key = None
    llm.get_llm.cache_clear()
    try:
        conversation_id = library["conversation"]["id"]
        response = await user_client.post(
            f"/conversations/{conversation_id}/ask", json={"question": "Anything?"}
        )
        messages = (await user_client.get(f"/conversations/{conversation_id}/messages")).json()
    finally:
        llm.get_llm.cache_clear()

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "llm_not_configured"
    assert messages == []


async def test_llm_failure_mid_stream_becomes_an_error_event(
    user_client: AsyncClient, library: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    class Broken:
        async def stream(self, system: str, messages: list[dict[str, str]]):  # type: ignore[no-untyped-def]
            yield "Partial "
            raise llm.LLMError(
                "The AI provider is busy (rate limited). Please try again in a moment."
            )

    monkeypatch.setattr("app.services.chat_service.get_llm", lambda: Broken())

    events = await ask(user_client, library["conversation"]["id"], "What is the stipend?")

    assert events[-1][0] == "error"
    assert "rate limited" in events[-1][1]["message"]


async def test_conversations_are_private(app: FastAPI, library: dict[str, Any]) -> None:
    async with make_client(app) as other:
        await register(other)
        conversation_id = library["conversation"]["id"]
        response = await other.post(
            f"/conversations/{conversation_id}/ask", json={"question": "hi"}
        )
        assert response.status_code == 404
        assert (await other.get(f"/conversations/{conversation_id}/messages")).status_code == 404


async def test_question_validation(user_client: AsyncClient, library: dict[str, Any]) -> None:
    url = f"/conversations/{library['conversation']['id']}/ask"

    assert (await user_client.post(url, json={"question": "   "})).status_code == 422
    assert (await user_client.post(url, json={"question": "x" * 2001})).status_code == 422


def test_lenticular_citations_are_normalized() -> None:
    from app.services.chat_service import normalize_citations

    text = normalize_citations("Stipend is EUR 750【1】. Also【2†L3-L5】 and【3, 4】.")

    assert text == "Stipend is EUR 750[1]. Also[2] and[3, 4]."
    assert used_citation_numbers(text) == {1, 2, 3, 4}


def test_citation_parsing() -> None:
    assert used_citation_numbers("A [1]. B [2][3]. C [4, 5]. Not [x].") == {1, 2, 3, 4, 5}


def test_reciprocal_rank_fusion_rewards_agreement() -> None:
    a, b, c = "a", "b", "c"
    scores = reciprocal_rank_fusion([a, b], [b, c])  # type: ignore[list-item]

    assert max(scores, key=scores.__getitem__) == b


@pytest.mark.parametrize(
    "question",
    [
        "take out notes",
        "Summarize the key points of these documents.",
        "What is this PDF about?",
        "Explain this homework",
        "solve all the questions",
        "walk me through this assignment",
        "What is it about?",
    ],
)
def test_broad_requests_are_detected(question: str) -> None:
    from app.services.retrieval import is_broad_request

    assert is_broad_request(question)


def test_specific_questions_are_not_broad() -> None:
    from app.services.retrieval import is_broad_request

    assert not is_broad_request("How much is the home office stipend?")


async def test_notes_request_uses_passages_from_every_document(
    user_client: AsyncClient, library: dict[str, Any]
) -> None:
    # "take out notes" shares no words with the documents: a lookup would find nothing.
    events = await ask(user_client, library["conversation"]["id"], "take out notes")

    sources = events[0][1]["citations"]
    assert len(sources) >= 4
    assert {s["document_id"] for s in sources} == {library["handbook"]["id"], library["bees"]["id"]}
    assert events[-1][1]["message"]["content"] != NOT_FOUND_MESSAGE


async def test_notes_request_respects_document_scope(
    user_client: AsyncClient, library: dict[str, Any]
) -> None:
    scoped = await user_client.post(
        "/conversations",
        json={
            "collection_id": library["collection"]["id"],
            "document_ids": [library["bees"]["id"]],
        },
    )

    events = await ask(user_client, scoped.json()["id"], "Summarize this document")

    assert {s["document_id"] for s in events[0][1]["citations"]} == {library["bees"]["id"]}


async def test_failed_answer_removes_the_question_and_refunds_the_quota(
    user_client: AsyncClient, library: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    class Broken:
        async def stream(self, system: str, messages: list[dict[str, str]]):  # type: ignore[no-untyped-def]
            raise llm.LLMError("The AI provider is temporarily unavailable.")
            yield ""  # pragma: no cover

    monkeypatch.setattr("app.services.chat_service.get_llm", lambda: Broken())
    conversation_id = library["conversation"]["id"]

    events = await ask(user_client, conversation_id, "What is the stipend?")

    assert events[-1][0] == "error"
    assert (await user_client.get(f"/conversations/{conversation_id}/messages")).json() == []
    assert (await user_client.get("/usage")).json()["questions_today"] == 0
