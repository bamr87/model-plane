"""`python -m model_plane` — the model plane's command line (bin/model-plane).

    model-plane [status|json|check|plan|pull|verify|resolve|preset]      the catalog (model_plane.catalog)
    model-plane [profile|specialization|load|eval|env]                  the profiles (model_plane.profiles)
    model-plane account [check|whoami|login|collections]                 the Hub account (model_plane.account)
"""
from __future__ import annotations

import sys

from . import account, catalog


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["account"]:
        return account.main(argv[1:])
    return catalog.main(argv)


if __name__ == "__main__":
    sys.exit(main())
