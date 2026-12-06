# Troubleshooting

## "No active LLM provider configured"
Open the **LLMs** tab, add a provider, ensure **Set as Default Active Provider** is checked, and click **Test Connection**.

## Low Yield (`low_yield` status / fewer than 2 resources)
* Check **Resources** with **Eligible Only** unchecked to see why candidates failed.
* If `Concept Coverage` rejected good resources, lower `min_concept_coverage` slightly (e.g., from `0.70` to `0.55`) in **Settings**.
* Ensure multiple platforms are enabled in **Settings**.

## YouTube Transcripts Missing
Some videos disable captions. When transcripts are unavailable, the YouTube adapter falls back to the video's title and description. Adding a **YouTube Data API v3 Key** in **Settings** ensures full descriptions, exact durations, and view/like statistics are always retrieved.

## GitHub API Rate Limits
Unauthenticated GitHub search allows 10 requests/minute. Add a **GitHub Personal Access Token** (no special scopes needed for public repos) in **Settings** to raise the limit.
