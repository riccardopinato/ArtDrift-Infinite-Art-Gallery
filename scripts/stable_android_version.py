#!/usr/bin/env python3
"""Reserve monotonically increasing Android versionCodes for stable-signed APKs.

Only the manual stable-signing GitHub Actions workflow uses this tool.
Each workflow run receives its own run number; attempts also advance.
No signing credentials are handled or printed by this script.
"""
from pathlib import Path
import os
import re

_BASE = 100_000
_ATTEMPTS_PER_RUN = 1_000
_ANDROID_MAX_VERSION_CODE = 2_100_000_000


def _positive_int(value: str | None, name: str) -> int:
    if value is None or re.fullmatch(r"[0-9]+", value) is None:
        raise ValueError(f"{name} must be a positive decimal integer")
    result = int(value)
    if result < 1:
        raise ValueError(f"{name} must be positive")
    return result


def signed_version_code(run_number: str | None, run_attempt: str | None) -> int:
    """Reserve distinct, ascending codes for runs of this workflow.

    This versioning domain is intentionally disjoint from historical internal
    debug-signed APKs (which used the pubspec code 9).
    """
    number = _positive_int(run_number, "GITHUB_RUN_NUMBER")
    attempt = _positive_int(run_attempt, "GITHUB_RUN_ATTEMPT")
    if attempt >= _ATTEMPTS_PER_RUN:
        raise ValueError("Too many retries for one workflow run")
    code = _BASE + number * _ATTEMPTS_PER_RUN + attempt
    if code > _ANDROID_MAX_VERSION_CODE:
        raise ValueError("Android versionCode limit exceeded")
    return code


def declared_pubspec_code(content: str) -> int:
    match = re.search(r"^version:\s*[^\s+]+\+([0-9]+)\s*$", content, re.MULTILINE)
    if match is None:
        raise ValueError("pubspec.yaml needs an explicit version build number")
    return int(match.group(1))


def main() -> None:
    code = signed_version_code(
        os.environ.get("GITHUB_RUN_NUMBER"),
        os.environ.get("GITHUB_RUN_ATTEMPT"),
    )
    pubspec = Path(__file__).resolve().parents[1] / "pubspec.yaml"
    if code <= declared_pubspec_code(pubspec.read_text(encoding="utf-8")):
        raise SystemExit("STABLE_SIGNING_BLOCKED: versionCode not above pubspec")
    output = os.environ.get("GITHUB_OUTPUT")
    if not output:
        raise SystemExit("STABLE_SIGNING_BLOCKED: only run in a GitHub Actions step")
    with open(output, "a", encoding="utf-8") as handle:
        handle.write(f"version_code={code}\n")
    print(f"STABLE_SIGNED_VERSION_CODE={code}")


if __name__ == "__main__":
    main()
