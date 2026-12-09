import json
import unittest
from unittest.mock import patch

from src.services.search_provider import (
    SearchConfigurationError,
    SearchProviderError,
    SerpApiGoogleProvider,
)


class FakeHTTPResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        return self.payload


class TestSerpApiGoogleProvider(unittest.TestCase):

    def setUp(self):
        self.provider = SerpApiGoogleProvider(api_key="test-key")

    def test_missing_api_key(self):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaises(SearchConfigurationError):
                SerpApiGoogleProvider(api_key="")

    def test_rejects_empty_query(self):
        with self.assertRaises(ValueError):
            self.provider.search("   ")

    def test_rejects_invalid_pagination(self):
        with self.assertRaises(ValueError):
            self.provider.search("career advice", page=-1)

        with self.assertRaises(ValueError):
            self.provider.search("career advice", num_results=101)

    @patch("src.services.search_provider.urlopen")
    def test_normalizes_organic_results(self, mocked_urlopen):
        mocked_urlopen.return_value = FakeHTTPResponse({
            "organic_results": [
                {
                    "title": "Example LinkedIn post",
                    "link": "https://www.linkedin.com/posts/example",
                    "snippet": "A useful career tip.",
                    "displayed_link": "linkedin.com",
                    "date": "2 days ago",
                    "position": 1,
                }
            ],
            "serpapi_pagination": {"next": "https://example.com/next"},
            "search_information": {"total_results": 1200},
        })

        response = self.provider.search(
            'site:linkedin.com/posts "career advice"',
            page=0,
            num_results=10,
        )

        self.assertEqual(response.provider, "serpapi_google")
        self.assertEqual(len(response.results), 1)
        self.assertEqual(
            response.results[0].url,
            "https://www.linkedin.com/posts/example",
        )
        self.assertEqual(response.results[0].snippet, "A useful career tip.")
        self.assertTrue(response.has_more)
        self.assertEqual(response.total_results, 1200)

    @patch("src.services.search_provider.urlopen")
    def test_provider_error_is_reported(self, mocked_urlopen):
        mocked_urlopen.return_value = FakeHTTPResponse({
            "error": "Invalid API key"
        })

        with self.assertRaises(SearchProviderError):
            self.provider.search("career advice")


if __name__ == "__main__":
    unittest.main()
