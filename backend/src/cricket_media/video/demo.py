import argparse
from pathlib import Path

from cricket_media.video.render import VideoCard, render_video


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Render an original, source-neutral cricket media demo."
    )
    parser.add_argument(
        "--output",
        default="output/cricket-research-demo.mp4",
        help="MP4 output path.",
    )
    args = parser.parse_args(argv)
    cards = (
        VideoCard(
            eyebrow="Cricket media",
            title="Har innings ki kahani",
            body="Cricket ko samjhein, ek nayi nazar se.",
            footer="Original graphics | no match footage",
        ),
        VideoCard(
            eyebrow="Research first",
            title="Har baat, source ke saath",
            body="Research aur context. Bina banaye hue stats ya khabron ke.",
            footer="Demo card | not a news report",
        ),
        VideoCard(
            eyebrow="Clear context",
            title="Purana data, live score nahi",
            body="Historical records aur current match updates alag cheezein hain.",
            footer="No live data is included in this demo",
        ),
        VideoCard(
            eyebrow="Made responsibly",
            title="Cricket stories, zimmedari se",
            body="Original visuals. Verified sources. Rights-respecting production.",
            footer="Silent preview | Hindi voiceover not configured",
        ),
    )
    output = render_video(cards, Path(args.output))
    print(f"Rendered {output.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
