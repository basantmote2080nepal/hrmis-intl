"""Deterministic OpenAPI dump → packages/contracts/openapi/openapi.json.

sort_keys + fixed indent + trailing newline ⇒ byte-stable output, so the CI
drift check only fires on real schema changes.
"""

import json
import sys
from pathlib import Path

# Runnable from any CWD (Taskfile invokes from the repo root)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import create_app  # noqa: E402


def main() -> None:
    app = create_app()
    spec = app.openapi()
    out = (
        Path(__file__).resolve().parents[3] / "packages" / "contracts" / "openapi" / "openapi.json"
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(spec, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"OpenAPI written: {out}")


if __name__ == "__main__":
    main()
