"""Exercise the prediction collector on disposable OpenViking directories."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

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

    def collect(self, user="alice", sources=None):
        return api._collect_local_context(user, "Deadline?", sources)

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
