#!/usr/bin/env python3
"""Verify that a restored MAUI experiment resolved one coherent framework line.

The SDK/workload version is intentionally independent from MauiVersion. This
check reads NuGet's project.assets.json so a mixed MAUI / Microsoft.Extensions
restore cannot pass as a valid framework-isolation experiment.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED_MAUI_PACKAGES = (
    "Microsoft.Maui.Controls",
    "Microsoft.Maui.Controls.Build.Tasks",
    "Microsoft.Maui.Controls.Core",
    "Microsoft.Maui.Controls.Xaml",
    "Microsoft.Maui.Core",
    "Microsoft.Maui.Essentials",
    "Microsoft.Maui.Graphics",
    "Microsoft.Maui.Resizetizer",
)


def inspect_assets(
    assets: dict[str, Any],
    expected_maui_version: str,
    expected_extensions_major: int,
) -> tuple[list[tuple[str, str]], list[str]]:
    libraries = assets.get("libraries")
    if not isinstance(libraries, dict):
        return [], ["project.assets.json has no 'libraries' object"]

    packages: dict[str, str] = {}
    for library_id, metadata in libraries.items():
        if not isinstance(metadata, dict) or metadata.get("type") != "package":
            continue
        try:
            name, version = library_id.rsplit("/", 1)
        except ValueError:
            continue
        packages[name] = version

    maui_packages = sorted(
        (name, version)
        for name, version in packages.items()
        if name.startswith("Microsoft.Maui.")
    )
    extensions_packages = sorted(
        (name, version)
        for name, version in packages.items()
        if name.startswith("Microsoft.Extensions.")
    )
    issues: list[str] = []

    for required in REQUIRED_MAUI_PACKAGES:
        if required not in packages:
            issues.append(f"required MAUI package is missing: {required}")

    for name, version in maui_packages:
        if version != expected_maui_version:
            issues.append(
                f"{name} resolved to {version}; expected {expected_maui_version}"
            )

    if not extensions_packages:
        issues.append("no Microsoft.Extensions.* packages were found in the restore graph")

    for name, version in extensions_packages:
        try:
            major = int(version.split(".", 1)[0])
        except (TypeError, ValueError):
            issues.append(f"{name} has an unrecognized version: {version}")
            continue
        if major != expected_extensions_major:
            issues.append(
                f"{name} resolved to {version}; expected major {expected_extensions_major}"
            )

    return maui_packages + extensions_packages, issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assets", type=Path, help="path to app obj/project.assets.json")
    parser.add_argument("--maui-version", required=True, help="exact MAUI NuGet version")
    parser.add_argument(
        "--extensions-major",
        type=int,
        default=9,
        help="required Microsoft.Extensions major version (default: 9)",
    )
    args = parser.parse_args(argv)

    try:
        assets = json.loads(args.assets.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        print(f"ERROR: cannot read {args.assets}: {error}", file=sys.stderr)
        return 2

    packages, issues = inspect_assets(
        assets,
        expected_maui_version=args.maui_version,
        expected_extensions_major=args.extensions_major,
    )

    print("Resolved MAUI / Microsoft.Extensions package graph:")
    for name, version in packages:
        print(f"  {name} {version}")

    if issues:
        print("Framework isolation check FAILED:", file=sys.stderr)
        for issue in issues:
            print(f"  - {issue}", file=sys.stderr)
        return 1

    print(
        f"Framework isolation check passed: MAUI {args.maui_version}; "
        f"Microsoft.Extensions {args.extensions_major}.x"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
