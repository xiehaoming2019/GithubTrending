from __future__ import annotations

import unittest
from unittest.mock import patch

from github_trending_daily.summarize import (
    OpenAISummarizer,
    _parse_json_response,
    _response_text,
)


class SummarizeTests(unittest.TestCase):
    @patch.dict("os.environ", {"OPENAI_API_KEY": "test-key"}, clear=True)
    def test_uses_openai_defaults(self) -> None:
        summarizer = OpenAISummarizer()

        self.assertTrue(summarizer.enabled)
        self.assertEqual("gpt-6.1-terra", summarizer.model)
        self.assertEqual("https://api.openai.com/v1", summarizer.base_url)

    def test_extracts_responses_api_text(self) -> None:
        response = {
            "output": [
                {
                    "type": "message",
                    "content": [
                        {
                            "type": "output_text",
                            "text": '{"summary":"示例"}',
                        }
                    ],
                }
            ]
        }
        self.assertEqual('{"summary":"示例"}', _response_text(response))

    def test_accepts_fenced_json_defensively(self) -> None:
        data = _parse_json_response('```json\n{"summary":"示例"}\n```')
        self.assertEqual("示例", data["summary"])


if __name__ == "__main__":
    unittest.main()
