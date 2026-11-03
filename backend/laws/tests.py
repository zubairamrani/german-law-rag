"""Ethical-wall tests: a user must never retrieve, prompt with, or receive another matter's documents.

Each test pairs the "must not see" check with a positive control (the matter's own member does
see the document), so a test can't pass just because search returned nothing.
Slow (~1 min): loads the real embedding model and reranker.
"""

import json
from io import StringIO
from types import SimpleNamespace
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from .answer import answer
from .demo_matters import DEMO_PASSWORD
from .embeddings import chunk_text, embed
from .models import Chunk, Law
from .search import hybrid_search, keyword_search, reranked_search, vector_search

MATTER_A = "A: Weber ./. Backhaus Lindner"
MATTER_B = "B: Backhaus Lindner – Restrukturierung"
# Matches matter B's memo almost word for word: the strongest possible temptation to leak.
LEAK_QUESTION = "Steht der Bäckermeister Jonas Weber auf der Liste für den Personalabbau?"

SEARCHES = [vector_search, keyword_search, hybrid_search, reranked_search]


def fake_llm():
    """Stands in for the LLM client and records the messages it was sent (streaming or not)."""
    usage = SimpleNamespace(prompt_tokens=1, completion_tokens=1)

    def respond(**kwargs):
        if kwargs.get("stream"):
            delta = lambda text: SimpleNamespace(usage=None, choices=[SimpleNamespace(delta=SimpleNamespace(content=text))])
            return iter([delta("Antwort "), delta("[1]"), SimpleNamespace(usage=usage, choices=[])])
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="Antwort [1]"))], usage=usage)

    create = mock.Mock(side_effect=respond)
    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create))), create


def matters_of(chunks):
    return {chunk.matter.name if chunk.matter else None for chunk in chunks}


class EthicalWallTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("load_demo_matters", stdout=StringIO())
        # One public law, so anonymous users and members also get public results.
        law = Law.objects.create(slug="bgb", abbreviation="BGB", title="Bürgerliches Gesetzbuch")
        chunk = Chunk(
            law=law, pos=0, section="§ 626", title="Fristlose Kündigung aus wichtigem Grund",
            content="Das Dienstverhältnis kann von jedem Vertragsteil aus wichtigem Grund ohne Einhaltung "
            "einer Kündigungsfrist gekündigt werden.",
        )
        chunk.embedding = embed([chunk_text(chunk)])[0]
        chunk.save()
        User = get_user_model()
        cls.alice = User.objects.get(username="alice")  # matter A
        cls.bob = User.objects.get(username="bob")  # matter B

    def test_every_search_path_hides_other_matters(self):
        for search in SEARCHES:
            with self.subTest(search=search.__name__):
                self.assertNotIn(MATTER_B, matters_of(search(LEAK_QUESTION, 10, self.alice)))
                self.assertIn(MATTER_B, matters_of(search(LEAK_QUESTION, 10, self.bob)))  # control

    def test_anonymous_sees_public_laws_only(self):
        for search in SEARCHES:
            with self.subTest(search=search.__name__):
                # Subset, not equal: keyword search may find nothing at all, which isn't a leak.
                self.assertLessEqual(matters_of(search(LEAK_QUESTION, 10)), {None})
        self.assertEqual(matters_of(vector_search(LEAK_QUESTION, 10)), {None})  # control: not just empty

    def test_prompt_never_contains_other_matters(self):
        """The real end-to-end check: what reaches the LLM. Retrieval filters can be bypassed by
        a new code path; the prompt is where a leak would actually happen."""
        # Relevant for both users (rerank ~0.9 each), so neither is stopped by the relevance gate.
        question = "Warum wurde Jonas Weber wegen der Backwaren gekündigt?"
        client, create = fake_llm()
        with mock.patch("laws.answer.get_client", return_value=client):
            self.assertFalse(answer(question, user=self.alice).gated)
            alice_prompt = str(create.call_args.kwargs["messages"])
            self.assertFalse(answer(question, user=self.bob).gated)
            bob_prompt = str(create.call_args.kwargs["messages"])

        self.assertNotIn("Memo Restrukturierung", alice_prompt)
        self.assertNotIn("Personalabbau Backhaus", alice_prompt)
        self.assertIn("Gesprächsnotiz Weber", alice_prompt)  # control: A's own notes do arrive
        self.assertIn("Memo Restrukturierung", bob_prompt)  # control: B's member gets the memo

    def test_api_takes_matters_from_session_not_request(self):
        client, _ = fake_llm()
        self.client.login(username="alice", password=DEMO_PASSWORD)
        with mock.patch("laws.answer.get_client", return_value=client):
            # A forged "matter" field in the body must be ignored.
            response = self.client.post(
                "/api/ask", {"question": LEAK_QUESTION, "matter": MATTER_B, "k": 10}, content_type="application/json"
            )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(MATTER_B, {s["matter"] for s in response.json()["sources"]})

        self.client.logout()
        with mock.patch("laws.answer.get_client", return_value=client):
            response = self.client.post("/api/ask", {"question": LEAK_QUESTION}, content_type="application/json")
        self.assertEqual({s["matter"] for s in response.json()["sources"]}, {None})

    def test_login_endpoint(self):
        response = self.client.post("/api/login", {"username": "alice", "password": "wrong"}, content_type="application/json")
        self.assertEqual(response.status_code, 401)
        response = self.client.post("/api/login", {"username": "alice", "password": DEMO_PASSWORD}, content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["matters"], [MATTER_A])

    def test_documents_endpoint_hides_other_matters(self):
        """A new endpoint is a new leak path: it needs the same proof as search."""
        # Decode the JSON: the raw response escapes umlauts (ä -> \u00e4), and a NotIn check on
        # escaped text would always pass, hiding a real leak.
        self.client.login(username="alice", password=DEMO_PASSWORD)
        body = json.dumps(self.client.get("/api/documents").json(), ensure_ascii=False)
        self.assertNotIn("Personalabbau", body)
        self.assertNotIn("Memo Restrukturierung", body)
        self.assertIn("Gesprächsnotiz Weber", body)  # control: own matter's documents are there

        self.client.login(username="bob", password=DEMO_PASSWORD)
        body = json.dumps(self.client.get("/api/documents").json(), ensure_ascii=False)
        self.assertIn("Personalabbau", body)  # control: bob sees his memo
        self.assertNotIn("Gesprächsnotiz Weber", body)

    def test_prompt_without_reranker_never_contains_other_matters(self):
        """Reranker off is a second path to the prompt, so it needs the same proof."""
        question = "Warum wurde Jonas Weber wegen der Backwaren gekündigt?"
        client, create = fake_llm()
        with mock.patch("laws.answer.get_client", return_value=client):
            self.assertEqual(answer(question, k=10, user=self.alice, use_reranker=False).confidence, "unknown")
            alice_prompt = str(create.call_args.kwargs["messages"])
            answer(question, k=10, user=self.bob, use_reranker=False)
            bob_prompt = str(create.call_args.kwargs["messages"])
        self.assertNotIn("Memo Restrukturierung", alice_prompt)
        self.assertIn("Gesprächsnotiz Weber", alice_prompt)  # control
        self.assertIn("Memo Restrukturierung", bob_prompt)  # control

    def test_stream_endpoint_hides_other_matters(self):
        """The streaming endpoint is another path to sources and prompt: same proof again."""
        client, create = fake_llm()

        def stream_events(username):
            self.client.login(username=username, password=DEMO_PASSWORD)
            with mock.patch("laws.answer.get_client", return_value=client):
                response = self.client.post(
                    "/api/ask/stream", {"question": LEAK_QUESTION, "k": 10}, content_type="application/json"
                )
                lines = b"".join(response.streaming_content).decode().splitlines()
            return [json.loads(line) for line in lines]

        events = stream_events("alice")
        self.assertEqual([e["type"] for e in events], ["sources", "delta", "delta", "done"])
        self.assertNotIn(MATTER_B, {s["matter"] for s in events[0]["sources"]})
        self.assertNotIn("Memo Restrukturierung", str(create.call_args.kwargs["messages"]))
        self.assertEqual(events[-1]["answer"], "Antwort [1]")
        self.assertEqual(events[-1]["cited"], [1])

        events = stream_events("bob")  # control
        self.assertIn(MATTER_B, {s["matter"] for s in events[0]["sources"]})
