
from src.services.search_provider import SerpApiGoogleProvider

import os

print("Checking SerpApi configuration...")

if not os.getenv("SERPAPI_API_KEY"):
    print("ERROR: API key not found.")
    raise SystemExit(1)

print("API key detected.")
print("Connecting to Google Search through SerpApi...")

try:
    provider = SerpApiGoogleProvider()

    response = provider.search(
        'site:linkedin.com/posts "job application tips"',
        num_results=3
    )

    print("\nCONNECTION SUCCESSFUL")
    print("Provider:", response.provider)
    print("Results found:", len(response.results))

    for number, result in enumerate(response.results, start=1):
        print(f"\n{number}. {result.title}")
        print("URL:", result.url)
        print("Snippet:", result.snippet)

except Exception as error:
    print("\nSEARCH FAILED")
    print("Error:", error)
