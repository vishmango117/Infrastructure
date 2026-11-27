"""Container healthcheck: exit 0 when HEALTH_URL answers 200."""
import os
import sys
import urllib.request


def main():
    url = os.environ["HEALTH_URL"]
    headers = {}
    token_file = os.environ.get("HEALTH_TOKEN_FILE")
    if token_file:
        with open(token_file) as handle:
            headers["Authorization"] = "Bearer " + handle.read().strip()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=4) as response:
            return 0 if response.status == 200 else 1
    except Exception as exc:
        print(f"unhealthy: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
