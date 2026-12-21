"""Exercise the prediction collector on disposable OpenViking directories."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, patch
from types import SimpleNamespace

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
                patch.object(api.OpenVikingClient, "for_user",
                             return_value=SimpleNamespace(ov_user_id="demo", sdk_available=False)),
                patch.object(api, "MiroFishClient", return_value=AsyncMock()) as client,
                patch.object(api.asyncio, "sleep", new_callable=AsyncMock),
            ):
                worker = client.return_value
                worker.create_simulation.return_value = "sim"
                worker.get_run_status.return_value = {
                    "success": True, "data": {"simulation_id": "sim", "runner_status": "completed"}
                }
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
                self.assertEqual(messages[1::2], expected)
                ids = [15, *range(14)] if relevant else list(range(15))
                self.assertEqual(messages[::2], [f"[source: emails/{i:02}.md]" for i in ids])

    def test_late_evidence_beats_an_early_partial_match(self):
        body = "Offer overview\n" + "routine text " * 1000 + "ACORN offer deadline Friday"
        self.write("demo", "drive/letter.md", body)
        result = api._collect_local_context("demo", "ACORN offer deadline", ["drive"])
        excerpt = result.split("[source: drive/letter.md]\n")[1]
        self.assertIn("ACORN offer deadline Friday", excerpt)
        self.assertLessEqual(len(excerpt), 2000)
        self.assertIn(excerpt, body)

    def test_duplicates_do_not_consume_source_slots(self):
        self.write("demo", "emails/a.md", "Deadline shared")
        for index in range(15):
            self.write("demo", f"drive/{index:02}.md", "Deadline shared\n")
        self.write("demo", "drive/15.md", "Deadline unique")
        self.write("demo", "calendar/event.md", "Deadline shared")
        for relevant in (True, False):
            with self.subTest(relevant=relevant):
                result = self.collect("demo", ["emails", "drive", "calendar"], relevant)
                self.assertEqual(result.count("Deadline shared"), 1)
                self.assertIn("Deadline unique", result)
                self.assertNotIn("=== CALENDAR ===", result)

    def test_total_includes_header_separators_and_partial_last_excerpt(self):
        for source in ("emails", "drive"):
            for index in range(15):
                body = f"Deadline {source} {index:02} " + "é" * 2000
                self.write("demo", f"{source}/{index:02}.md", body)
        for relevant in (True, False):
            with self.subTest(relevant=relevant):
                result = self.collect("demo", ["emails", "drive"], relevant)
                self.assertEqual(len(result), 50000)
                self.assertIn("Deadline drive 09", result)
                self.assertNotIn("Deadline drive 10", result)

    def test_oversized_query_cannot_overflow_fallback_or_context(self):
        query = "Deadline " * 6000
        for sources in ([], ["emails"]):
            result = api._collect_local_context("alice", query, sources,
                                                use_relevant_context_only=False)
            self.assertLessEqual(len(result), 50000)


class AdapterTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())) / "store"
        self.enterContext(patch.object(api, "_LOCAL_ROOT", self.root))
        self.folder = self.root / "alice" / "emails"
        self.folder.mkdir(parents=True)
        self.request = api.PredictionRequest(query="Deadline?", context_filters=["emails"])
        self.base = "viking://user/alice/emails"
        self.sdk = AsyncMock()
        self.enterContext(patch.dict("sys.modules", {"openviking": None}))
        self.storage = api.OpenVikingClient(ov_user_id="alice")
        self.storage.client = self.sdk

    async def collect(self, remote):
        self.storage.sdk_available = remote
        return await api._prediction_context("alice", self.request, self.storage)

    async def test_nested_source_id_survives_both_adapters(self):
        folder = self.folder / "inbox"
        folder.mkdir()
        (folder / "a b.md").write_text("Deadline Friday", encoding="utf-8")
        uri = self.base + "/inbox/a b.md"
        self.sdk.list.side_effect = [
            [{"uri": self.base + "/inbox", "isDir": True}],
            [{"path": uri}],
        ]
        self.sdk.read.return_value = "Deadline Friday"
        local = await self.collect(False)
        self.assertEqual(local, await self.collect(True))
        self.assertIn("[source: emails/inbox/a%20b.md]\nDeadline Friday", local)
        self.assertNotIn("alice", local)
        self.sdk.read.assert_awaited_once_with(uri)

    async def test_empty_and_nonmatching_results_are_not_read_errors(self):
        self.sdk.list.side_effect = [[], FileNotFoundError(), [
            {"path": self.base + "/a.md", "content": "Lunch"}]]
        for remote in (False, True, True, True):
            self.assertIn("No connected personal data", await self.collect(remote))
        self.sdk.read.assert_not_awaited()

    async def test_local_read_and_listing_failures(self):
        (self.folder / "bad.md").write_bytes(bytes([255]))
        with self.assertRaises(api.ContextReadError):
            await self.collect(False)
        with patch.object(Path, "read_text", side_effect=PermissionError("private")):
            with self.assertRaises(api.ContextReadError):
                await self.collect(False)
        with patch.object(api.os, "scandir", side_effect=PermissionError("private")):
            with self.assertRaises(api.ContextReadError):
                await self.collect(False)

    async def test_reject_unscoped_sdk_results_before_read(self):
        for path in ("viking://user/bob/emails/a.md", self.base + "/../drive/a.md",
                     self.base + "/%2e%2e/a.md", self.base + "-other/a.md"):
            self.sdk.list.return_value = [{"path": path}]
            with self.assertRaises(api.ContextReadError):
                await self.collect(True)
        self.sdk.read.assert_not_awaited()

    async def test_failed_sdk_read_never_launches_simulation_or_exposes_details(self):
        self.storage.sdk_available = True
        self.sdk.list.return_value = [{"path": self.base + "/a.md"}]
        self.sdk.read.side_effect = PermissionError("private")
        with (
            patch.object(api.OpenVikingClient, "for_user", return_value=self.storage),
            patch.object(api, "supabase_client") as db,
            patch.object(api, "MiroFishClient", return_value=AsyncMock()) as client,
            self.assertLogs(api.logger, level="ERROR") as logs,
        ):
            await api._run_pipeline("job", "user", "alice", self.request)
            client.return_value.generate_ontology.assert_not_awaited()
            update = db.update_simulation.call_args.kwargs
            self.assertEqual(update["status"], "failed")
            self.assertEqual(update["error"], "Could not read prediction context")
            self.assertNotIn("private", str(logs.output))

    async def test_sdk_listing_failure_does_not_fall_back_to_local(self):
        (self.folder / "a.md").write_text("Deadline Friday", encoding="utf-8")
        self.sdk.list.side_effect = TimeoutError()
        with self.assertRaises(api.ContextReadError):
            await self.collect(True)

    async def test_wrong_namespace_and_empty_filters_make_no_sdk_calls(self):
        self.request.context_filters = []
        self.assertIn("No connected personal data", await self.collect(True))
        self.storage.ov_user_id = "bob"
        with self.assertRaises(api.ContextReadError):
            await self.collect(True)
        self.sdk.list.assert_not_awaited()
        self.sdk.read.assert_not_awaited()
