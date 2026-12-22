import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import semantic_search as ss

# Stand-in for the model: each vector counts these words, so ranking is predictable.
WORDS = ("password", "invoice", "video")


class FakeOllama(BaseHTTPRequestHandler):
    seen = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if body["model"] == "missing":
            self.reply(404, {"error": "model not found"})
            return
        FakeOllama.seen.extend(body["input"])
        self.reply(200, {"embeddings": [
            [text.lower().count(word) + 0.01 for word in WORDS] for text in body["input"]
        ]})

    def reply(self, status, payload):
        self.send_response(status)
        self.end_headers()
        self.wfile.write(json.dumps(payload).encode())

    def log_message(self, *args):
        pass


class ChunkTest(unittest.TestCase):
    def test_empty_and_blank_text_give_no_chunks(self):
        self.assertEqual(ss.chunk_text(""), [])
        self.assertEqual(ss.chunk_text("\n \n"), [])

    def test_chunks_overlap_and_cover_every_line(self):
        text = "\n".join(str(n) for n in range(1, 101))
        spans = [(first, last) for first, last, _ in ss.chunk_text(text, 40, 10)]
        self.assertEqual(spans, [(1, 40), (31, 70), (61, 100)])

    def test_exact_size_is_one_chunk(self):
        self.assertEqual(len(ss.chunk_text("\n".join("x" * 40), 40, 10)), 1)


class CosineTest(unittest.TestCase):
    def test_known_angles(self):
        self.assertAlmostEqual(ss.cosine_similarity([1, 0], [5, 0]), 1.0)
        self.assertAlmostEqual(ss.cosine_similarity([1, 0], [0, 1]), 0.0)
        self.assertEqual(ss.cosine_similarity([0, 0], [1, 1]), 0.0)


class SearchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), FakeOllama)
        cls.host = f"http://127.0.0.1:{cls.server.server_port}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        FakeOllama.seen = []
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(self._tmp.name).resolve() / "project"
        self.base.mkdir()
        for name, text in {
            "auth.py": "check the password hash",
            "billing.py": "send the invoice",
            "player.py": "play the video",
            ".env": "password=fake-secret",
        }.items():
            (self.base / name).write_text(text, encoding="utf-8")
        self.cache = ss.open_cache(":memory:")
        self.addCleanup(self.cache.close)

    def find(self, question, model="nomic-embed-text", limit=1):
        chunks = ss.load_chunks(self.base)
        return ss.search(question, chunks, model, self.host, self.cache, limit)

    def test_best_match_comes_first(self):
        self.assertEqual(self.find("where is the password checked")[0]["file"], "auth.py")
        self.assertEqual(self.find("video")[0]["file"], "player.py")

    def test_secret_files_are_never_sent(self):
        self.find("password", limit=10)
        self.assertFalse([text for text in FakeOllama.seen if "fake-secret" in text])

    def test_only_changed_files_are_embedded_again(self):
        self.find("video")
        FakeOllama.seen = []
        (self.base / "billing.py").write_text("refund the invoice", encoding="utf-8")
        self.find("video")
        documents = [t for t in FakeOllama.seen if t.startswith("search_document: ")]
        self.assertEqual(documents, ["search_document: billing.py\nrefund the invoice"])

    def test_prefix_is_only_for_nomic(self):
        self.find("video", model="other-model")
        self.assertIn("video", FakeOllama.seen)

    def test_missing_model_says_how_to_get_it(self):
        with self.assertRaisesRegex(ss.EmbeddingError, "ollama pull missing"):
            self.find("video", model="missing")

    def test_unreachable_server_is_a_clear_error(self):
        with self.assertRaisesRegex(ss.EmbeddingError, "Is Ollama running"):
            ss.request_embeddings(["x"], "m", "http://127.0.0.1:1")


if __name__ == "__main__":
    unittest.main()
