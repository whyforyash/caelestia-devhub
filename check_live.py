"""Exercise a real refresh in a temporary cache, without printing account data."""

import json
import os
import tempfile
from pathlib import Path

import devhub


def main():
    # Actions authenticates as a bot. Ask for the owner's public activity there.
    # Local runs use the dashboard's normal signed-in viewer query unchanged.
    if os.environ.get("GITHUB_ACTIONS") == "true":
        owner = json.dumps(os.environ["GITHUB_REPOSITORY_OWNER"])
        devhub.QUERY = devhub.QUERY.replace("viewer {", f"viewer: user(login: {owner}) {{", 1)

    with tempfile.TemporaryDirectory() as folder:
        devhub.CACHE = Path(folder) / "snapshot.json"
        result = devhub.load(force=True)
        if result["status"] != "ok":
            raise SystemExit(f"GitHub refresh failed ({result['status']}).")
        if devhub.read_cache() != result["data"]:
            raise SystemExit("The cached snapshot did not match the GitHub response.")
        print("GitHub refresh and cache read passed.")


if __name__ == "__main__":
    main()
