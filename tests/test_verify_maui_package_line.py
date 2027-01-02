"""Unit tests for the MAUI package-line restore guard."""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "verify_maui_package_line.py"
SPEC = importlib.util.spec_from_file_location("verify_maui_package_line", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def valid_assets() -> dict:
    package_ids = [
        "Microsoft.Maui.Controls/9.0.120",
        "Microsoft.Maui.Controls.Build.Tasks/9.0.120",
        "Microsoft.Maui.Controls.Core/9.0.120",
        "Microsoft.Maui.Controls.Xaml/9.0.120",
        "Microsoft.Maui.Core/9.0.120",
        "Microsoft.Maui.Essentials/9.0.120",
        "Microsoft.Maui.Graphics/9.0.120",
        "Microsoft.Maui.Resizetizer/9.0.120",
        "Microsoft.Extensions.Configuration/9.0.9",
        "Microsoft.Extensions.DependencyInjection/9.0.9",
        "Microsoft.Extensions.Logging/9.0.9",
        "Microsoft.Extensions.Logging.Abstractions/9.0.9",
    ]
    return {
        "libraries": {
            package_id: {"type": "package"} for package_id in package_ids
        }
    }


class VerifyMauiPackageLineTests(unittest.TestCase):
    def test_accepts_coherent_maui_9_and_extensions_9_graph(self):
        packages, issues = MODULE.inspect_assets(valid_assets(), "9.0.120", 9)
        self.assertEqual([], issues)
        self.assertEqual(12, len(packages))

    def test_rejects_one_maui_package_from_another_line(self):
        assets = valid_assets()
        assets["libraries"]["Microsoft.Maui.Core/10.0.20"] = {"type": "package"}
        _, issues = MODULE.inspect_assets(assets, "9.0.120", 9)
        self.assertTrue(any("Microsoft.Maui.Core resolved to 10.0.20" in x for x in issues))

    def test_rejects_extensions_10_mixed_into_maui_9_graph(self):
        assets = valid_assets()
        assets["libraries"]["Microsoft.Extensions.DependencyInjection/10.0.0"] = {
            "type": "package"
        }
        _, issues = MODULE.inspect_assets(assets, "9.0.120", 9)
        self.assertTrue(
            any("Microsoft.Extensions.DependencyInjection resolved to 10.0.0" in x for x in issues)
        )

    def test_rejects_missing_required_framework_package(self):
        assets = valid_assets()
        del assets["libraries"]["Microsoft.Maui.Essentials/9.0.120"]
        _, issues = MODULE.inspect_assets(assets, "9.0.120", 9)
        self.assertTrue(any("required MAUI package is missing" in x for x in issues))

    def test_rejects_assets_without_a_library_map(self):
        _, issues = MODULE.inspect_assets({}, "9.0.120", 9)
        self.assertEqual(["project.assets.json has no 'libraries' object"], issues)


if __name__ == "__main__":
    unittest.main()
