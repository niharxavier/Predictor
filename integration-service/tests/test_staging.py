"""Exercise the staging boundary without credentials or a network."""
import json
import os
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import httpx

from stage_api import check, google_read, model_read, owner_allowed


class StagingTests(unittest.IsolatedAsyncioTestCase):
    def test_owner_fails_closed(self):
        with patch.dict(os.environ, {"STAGE_OWNER": ""}):
            self.assertFalse(owner_allowed(""))
            os.environ["STAGE_OWNER"] = "test@example.org"
            self.assertFalse(owner_allowed(None))
            self.assertFalse(owner_allowed("other@example.org"))
            self.assertTrue(owner_allowed("Test@example.org"))

    async def test_read_only_metadata(self):
        for source, resource, fields in (
            ("gmail", "messages", "messages(id)"),
            ("drive", "files", "files(id)"),
            ("calendar", "events", "items(id)"),
        ):
            with self.subTest(source=source):
                connector = MagicMock()
                connector.authenticate = AsyncMock()
                service = connector.service
                if source == "gmail":
                    service = service.users()
                method = getattr(service, resource)().list
                method.return_value.execute.return_value = {}
                self.assertIs(await google_read(connector, source), True)
                connector.authenticate.assert_awaited_once()
                options = method.call_args.kwargs
                self.assertEqual(options["fields"], fields)
                self.assertEqual(options.get("maxResults", options.get("pageSize")), 1)
                method.return_value.execute.assert_called_once_with(num_retries=0)
                method.return_value.execute.side_effect = RuntimeError("private content")
                self.assertIs(await check(google_read(connector, source)), False)

    async def test_only_a_bounded_synthetic_prompt(self):
        calls = []

        def respond(request):
            calls.append(json.loads(request.content))
            self.assertEqual(str(request.url), "https://example.org/v1/chat/completions")
            return httpx.Response(200, json={"choices": [{"message": {"content": "PREDICTOR_OK"}}]})

        with patch.dict(os.environ, LLM_API_KEY="fake", LLM_MODEL_NAME="test",
                        LLM_BASE_URL="https://example.org/v1/"):
            async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
                self.assertTrue(await model_read(client))
                os.environ["LLM_BASE_URL"] = "http://example.org"
                self.assertFalse(await check(model_read(client)))
        self.assertEqual(calls, [{"model": "test", "max_tokens": 32,
                                  "messages": [{"role": "user", "content": "Reply with exactly PREDICTOR_OK"}]}])

    async def test_invalid_response_cannot_pass(self):
        with patch.dict(os.environ, LLM_API_KEY="fake", LLM_MODEL_NAME="test",
                        LLM_BASE_URL="https://example.org"):
            client = AsyncMock()
            for status, body in [(401, {}), (200, {}), (200, {"choices": [{"message": {"content": "no"}}]})]:
                client.post.return_value = httpx.Response(
                    status, json=body, request=httpx.Request("POST", "https://example.org"))
                self.assertFalse(await check(model_read(client)))
