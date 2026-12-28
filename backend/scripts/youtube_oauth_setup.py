"""One-time local OAuth helper: authorize this app and print a refresh token.

Run on your own computer after downloading an OAuth Desktop app client JSON
from Google Cloud Console. Never commit client_secrets.json or share token output.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--client-secrets", default="client_secrets.json")
    args = parser.parse_args()
    path = Path(args.client_secrets)
    if not path.is_file():
        raise SystemExit(f"OAuth client file not found: {path}")
    flow = InstalledAppFlow.from_client_secrets_file(str(path), SCOPES)
    credentials = flow.run_local_server(host="localhost", port=0, access_type="offline", prompt="consent")
    if not credentials.refresh_token:
        raise SystemExit("Google did not return a refresh token. Revoke this app's prior grant and authorize again.")
    print("\nCopy this refresh token directly into the GitHub Actions secret YOUTUBE_REFRESH_TOKEN.")
    print("Treat it like a password; do not paste it into chat or commit it.")
    print(credentials.refresh_token)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
