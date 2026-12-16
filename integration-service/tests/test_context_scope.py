"""Exercise the prediction collector on disposable OpenViking directories."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, patch

from app.routers import prediction as api


class ContextScope(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())) / "openviking"
        self.enterContext(patch.object(api, "_LOCAL_ROOT", self.root))
        for user in ("alice", "bob"):
            self.write(user, "emails/inbox/message.md", f"{user}-message")

    def write(self, user, relative, text):
        path = self.root / user / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def collect(self, user="alice", sources=None, relevant=False):
        return api._collect_local_context(user, "Deadline?", sources, use_relevant_context_only=relevant)

    def test_same_relative_path_two_users(self):
        for owner, other in (("alice", "bob"), ("bob", "alice")):
            for sources in (None, ["emails"]):
                with self.subTest(owner=owner, sources=sources):
                    result = self.collect(owner, sources)
                    self.assertIn(owner + "-message", result)
                    self.assertNotIn(other + "-message", result)

    def test_known_sources_only_and_no_duplicate_reads(self):
        self.write("alice", "unknown/private.md", "excluded")
        self.write("alice", "emails/plain.txt", "excluded")
        for source in ("calendar", "drive", "slack", "notion", "voice"):
            self.write("alice", source + "/nested/event.md", source + "-entry")
            self.assertIn(source + "-entry", self.collect())
        self.assertNotIn("excluded", self.collect())
        result = self.collect(sources=["drive", "drive"])
        self.assertEqual(result.count("drive-entry"), 1)
        self.assertNotIn("alice-message", result)
        self.assertIn("No connected personal data", self.collect(sources=[]))

    def test_invalid_selection_rejected_before_read(self):
        with patch.object(Path, "read_text") as read:
            for invalid in ("", ".", "..", "../bob/emails", r"..\bob", "emails/inbox",
                            "unknown", str(self.root / "bob")):
                with self.subTest(invalid=invalid):
                    with self.assertRaises(ValueError):
                        self.collect(sources=["emails", invalid])
            read.assert_not_called()

    def test_invalid_namespace(self):
        for user in ("", ".", "..", "../bob", r"..\bob", str(self.root / "bob")):
            with self.subTest(user=user), self.assertRaises(ValueError):
                self.collect(user)

    def test_linked_namespace_source_subfolder_and_file(self):
        foreign = self.root / "bob" / "emails"
        local = self.root / "alice"
        (self.root / "alias").symlink_to(foreign.parent, target_is_directory=True)
        (local / "drive").symlink_to(foreign, target_is_directory=True)
        (local / "emails" / "archive").symlink_to(foreign, target_is_directory=True)
        (local / "emails" / "alias.md").symlink_to(foreign / "inbox/message.md")
        self.assertNotIn("bob-message", self.collect("alias"))
        result = self.collect()
        self.assertIn("alice-message", result)
        self.assertNotIn("bob-message", result)

    def test_hard_link_is_excluded(self):
        (self.root / "alice/emails/shared.md").hardlink_to(self.root / "bob/emails/inbox/message.md")
        self.assertNotIn("bob-message", self.collect())

    def test_ranked_reads_filter_unrelated_and_foreign_messages(self):
        self.write("bob", "emails/match.md", "Deadline foreign")
        self.write("alice", "drive/match.md", "Deadline excluded")
        self.assertIn("No connected personal data", self.collect(sources=["emails"], relevant=True))
        self.write("alice", "emails/match.md", "Deadline local")
        result = self.collect(sources=["emails"], relevant=True)
        self.assertIn("Deadline local", result)
        for excluded in ("foreign", "excluded", "alice-message"):
            self.assertNotIn(excluded, result)

    def test_pipeline_selects_from_sixteen_documents(self):
        # A separate namespace keeps the inbox at exactly sixteen files.
        for index in range(15):
            self.write("demo", f"emails/{index:02}.md", f"Offer newsletter {index:02}")
        self.write("demo", "emails/15.md", "ACORN offer deadline Friday")
        query = "When is my ACORN offer deadline?"
        for relevant in (True, False):
            with (
                self.subTest(relevant=relevant),
                patch.object(api, "supabase_client"),
                patch.object(api, "MiroFishClient", return_value=AsyncMock()) as client,
                patch.object(api.asyncio, "sleep", new_callable=AsyncMock),
            ):
                worker = client.return_value
                worker.get_run_status.return_value = {"data": {"runner_status": "completed"}}
                request = api.PredictionRequest(query=query, context_filters=["emails"])
                if not relevant:
                    request.use_relevant_context_only = False
                asyncio.run(api._run_pipeline("job", "user", "demo", request))
                worker.generate_ontology.assert_awaited_once()
                context, question = worker.generate_ontology.await_args.args
                self.assertEqual(question, query)
                messages = context.split("=== EMAILS ===\n")[1].splitlines()
                expected = [f"Offer newsletter {i:02}" for i in range(15)]
                if relevant:
                    expected = ["ACORN offer deadline Friday", *expected[:14]]
                self.assertEqual(messages, expected)
