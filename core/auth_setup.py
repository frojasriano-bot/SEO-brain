"""
One-time Google OAuth setup helper.
Run this ONCE to get your refresh token, then paste it into .env.

Usage:
  python -m core.auth_setup
"""
import json
import os
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow
from core.config import cfg

SCOPES = [
    "https://www.googleapis.com/auth/webmasters.readonly",
    "https://www.googleapis.com/auth/analytics.readonly",
    "https://www.googleapis.com/auth/business.manage",
]


def get_refresh_token():
    """Interactive OAuth flow — opens browser, returns refresh token."""
    client_config = {
        "installed": {
            "client_id": cfg.GOOGLE_CLIENT_ID,
            "client_secret": cfg.GOOGLE_CLIENT_SECRET,
            "redirect_uris": ["http://localhost"],
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
        }
    }

    flow = InstalledAppFlow.from_client_config(client_config, scopes=SCOPES)
    creds = flow.run_local_server(port=0)

    print("\n" + "=" * 60)
    print("✅ Authentication successful!")
    print("=" * 60)
    print(f"\nAdd this to your .env file:\n")
    print(f"GOOGLE_REFRESH_TOKEN={creds.refresh_token}")
    print("\n" + "=" * 60)

    return creds.refresh_token


if __name__ == "__main__":
    if not cfg.GOOGLE_CLIENT_ID or not cfg.GOOGLE_CLIENT_SECRET:
        print("❌ Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env first")
        exit(1)
    get_refresh_token()
