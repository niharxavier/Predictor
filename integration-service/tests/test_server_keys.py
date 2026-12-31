"""Test both server key formats without contacting Supabase."""
import os
import unittest
from unittest.mock import patch

from app.services import supabase_client as db


class ServerKeyTests(unittest.TestCase):
    @patch.object(db, "_client", None)
    @patch.dict(os.environ, SUPABASE_URL="https://example.supabase.co/",
                SUPABASE_SERVICE_ROLE_KEY="sb_secret_fixture")
    def test_opaque_key_uses_postgrest(self):
        with patch.object(db, "create_client", side_effect=AssertionError("JWT only")):
            client = db.get_client()
            try:
                request = client.session.build_request("GET", "/simulations")
                self.assertEqual(str(request.url), "https://example.supabase.co/rest/v1/simulations")
                self.assertEqual(request.headers["apikey"], "sb_secret_fixture")
                self.assertNotIn("authorization", request.headers)
                self.assertIs(client, db.get_client())
                self.assertTrue(callable(client.table))
                self.assertFalse(client.session.follow_redirects)
            finally:
                client.session.close()

    @patch.object(db, "_client", None)
    @patch.dict(os.environ, SUPABASE_URL="https://example.supabase.co",
                SUPABASE_SERVICE_ROLE_KEY="legacy.fixture.key")
    def test_existing_jwt_path(self):
        with patch.object(db, "create_client") as create:
            self.assertIs(db.get_client(), create.return_value)
            create.assert_called_once_with("https://example.supabase.co", "legacy.fixture.key")
