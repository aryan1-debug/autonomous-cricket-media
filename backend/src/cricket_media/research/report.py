import json
import os
from datetime import date
from pathlib import Path

from cricket_media.research.storage import ResearchStore
from cricket_media.research.trends import official_api_status


def render_daily_report(
    store: ResearchStore,
    report_date: date,
    output_path: str | Path,
) -> int:
    rows = store.opportunities_for_date(report_date.isoformat(), limit=20)
    lines = [
        f"# Cricket Research Report - {report_date.isoformat()}",
        "",
        "Opportunities are research leads, not verified claims. Verify every "
        "statistic and factual assertion against primary sources before scripting.",
        "",
        f"Google Trends API status: {official_api_status()['status']}. "
        "Manual CSV signals, when present, are labeled separately from live data.",
        "",
        "## Top content opportunities",
        "",
    ]
    if not rows:
        lines.extend(
            [
                "No qualifying opportunities are available for this date. "
                "No news or statistics were fabricated.",
                "",
            ]
        )
    for index, row in enumerate(rows, start=1):
        score_label = (
            "historical archive opportunity score"
            if row["evidence_kind"] == "historical"
            else "news/trend score"
        )
        lines.extend(
            [
                f"### {index}. {row['title']}",
                "",
                f"- **Category:** {row['category']}",
                f"- **Evidence type:** {row['evidence_kind']}",
                f"- **Score:** {row['score']:.2f}/100 ({score_label})",
                f"- **Entities:** {', '.join(json.loads(row['entities_json'])) or 'not extracted'}",
                f"- **Published at:** {row['published_at'] or 'not provided by source'}",
                f"- **Evidence note:** {row['evidence_note']}",
                "- **Sources:**",
            ]
        )
        source_urls = json.loads(row["source_urls_json"])
        if source_urls:
            lines.extend(f"  - <{url}>" for url in source_urls)
        else:
            lines.append("  - No source URL available; this item should not be used.")
        components = json.loads(row["score_components_json"])
        breakdown = ", ".join(
            f"{name}={value:g}" for name, value in components.items()
        )
        lines.extend([f"- **Score components:** {breakdown}", ""])

    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    temporary.write_text("\n".join(lines), encoding="utf-8")
    os.replace(temporary, destination)
    return len(rows)
