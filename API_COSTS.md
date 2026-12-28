# Research, local video demo, and cloud scheduler costs

**Budget target: ₹0. No paid services or API calls are required by the implementation.**

| Source or dependency | Phase 1 use | Cost / access | Policy |
|---|---|---|---|
| RSS feeds | Headlines, publication times, source links, permitted metadata | No universal API fee; publisher licensing can apply | Disabled by default. Configure only after confirming the source allows the intended commercial use at no charge. |
| BBC Cricket RSS | Example feed inspected during the audit | BBC terms say business use of its metadata requires a licence and may incur a fee | Excluded from defaults under the ₹0 budget. |
| Cricsheet | Historical JSON match archives; no live match data | No API client or paid API used. Current archive terms were not verifiable during this audit. | Local ZIP import only; operator must review current terms and attribution before using `--confirm-terms`. |
| Google Trends | Manual CSV import | No API request or API charge; public API is limited alpha with no general access guaranteed | Official API client is marked unsupported. No `pytrends` or website scraping. |
| Pillow | Original graphics for the silent local demo | Open source; ₹0 | Installed as a lightweight Python dependency. |
| imageio-ffmpeg | Bundled local FFmpeg for MP4 encoding | Open source; ₹0 | CPU-only; no hosted rendering service or paid codec API. |
| Windows Task Scheduler | Daily local research/report run | Included with Windows; ₹0 | Requires this laptop to be powered on; does not provide cloud execution. |
| GitHub Actions | Daily cloud research run at 03:07 Asia/Kolkata | Standard hosted runners are free for public repositories | Best-effort schedule; runner is ephemeral. Public repository workflow and logs are visible. |
| GitHub Actions artifacts | Encrypted SQLite state between runs | GitHub Free includes 500 MB artifact/Packages storage | Fernet-encrypted, seven-day retention, 30 MiB database cap. At the cap, seven daily copies use about 300 MB including encryption overhead. Manual reruns create extra artifacts. No plain research database is uploaded. |
| `cryptography` | Fernet encryption for cloud SQLite state | Open source; ₹0 | Optional `cloud` dependency; key belongs in GitHub Actions Secrets, not source control. |
| SQLite | Local research persistence | Included with Python; ₹0 | No hosted database in Phase 1. |
| Python standard library | RSS/XML, HTTP, ZIP/JSON/CSV parsing, hashing, SQLite | Included with Python; ₹0 | Used instead of paid or heavyweight dependencies. |
| pytest | Offline tests | Open source; ₹0 | Already installed in the workspace virtual environment. |
| LLMs, paid sports-data APIs, cloud compute/storage, online TTS | Not used | Not applicable | No paid service is configured. |

The engine does not have a preapproved zero-cost commercial RSS source configured. Until one is reviewed and configured, RSS collection is disabled and the report may contain only imported historical/manual data—or no opportunities. This is intentional rather than silently accepting a paid feed or copying restricted content.

GitHub Actions is configured for research only. It does not generate narrated videos, authenticate to YouTube, upload, or schedule publication. Workflow notifications use GitHub's built-in notification settings; no paid or external notification service is configured. Public-repository scheduled runs are best-effort and can be delayed or dropped.

## Source references

- [BBC RSS terms](https://www.bbc.co.uk/usingthebbc/terms-of-use/#15metadataandrssfeeds)
- [BBC Cricket RSS endpoint](https://feeds.bbci.co.uk/sport/cricket/rss.xml)
- [Cricsheet downloads](https://cricsheet.org/downloads/)
- [Google Trends API alpha access](https://developers.google.com/search/apis/trends)
