# ResumeRx K1/K2 Integration

Resource Seeker is designed to feed **ResumeRx Dataset K2 (Resources Library)** directly from **K1 (Skills Taxonomy)**.

## Importing K1 Skills

In the **Skills** tab, click **Import K1 CSV/JSON** and upload your K1 file.
* **CSV columns supported:** `skill_id`, `canonical_name`, `aliases` (pipe `|` or comma separated), `type`, `category`, `description`, `related_roles`.
* **JSON format supported:** An array of skill objects or `{"skills": [...]}`.

![Skills Taxonomy and K1 Import](images/skills.png)

## Human Verification Workflow

Per ResumeRx K2 rules: *"Every link is opened and checked by a person before inclusion."*

1. Run **Crawl** on your skills.
2. Open the **Resources** tab.
3. Click **Open Link** to verify the resource in your browser.
4. Click **Approve (K2)** (sets `status = "approved"` and `human_verified = true`) or **Reject**.

## Exporting K2

Use the **Export K2 JSON** or **Export K2 CSV** buttons in the **Resources** tab, or call the API directly:

```text
GET /api/export/k2?format=json&approved_only=true
GET /api/export/k2?format=csv&approved_only=true
```

Exported fields match the K2 specification: `resource_id`, `skill_id`, `title`, `url`, `provider`, `type`, `level`, `cost`, `est_hours`, `language`, `last_verified`, `notes`.
