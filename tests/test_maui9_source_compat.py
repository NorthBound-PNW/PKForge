"""Regression checks for the temporary MAUI 9 source-compatibility bridge."""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "src/PKForge.App/PKForge.App.csproj"
ANIMATION = ROOT / "src/PKForge.App/Services/Maui9AnimationCompat.cs"
NAVIGATION = ROOT / "src/PKForge.App/Services/NavigatedFromCompat.cs"


class Maui9SourceCompatTests(unittest.TestCase):
    def test_compatibility_symbol_is_only_enabled_for_ma_ui_9(self):
        project = PROJECT.read_text(encoding="utf-8")
        self.assertIn(
            """<PropertyGroup Condition="'$(MauiVersion)' == '9.0.120'">""",
            project,
        )
        self.assertIn(
            "<DefineConstants>$(DefineConstants);PKFORGE_MAUI9_COMPAT</DefineConstants>",
            project,
        )

    def test_animation_bridge_only_compiles_for_ma_ui_9(self):
        source = ANIMATION.read_text(encoding="utf-8")
        self.assertTrue(source.startswith("#if PKFORGE_MAUI9_COMPAT"))
        self.assertTrue(source.rstrip().endswith("#endif"))
        for method, legacy in (
            ("FadeToAsync", "FadeTo"),
            ("TranslateToAsync", "TranslateTo"),
            ("ScaleToAsync", "ScaleTo"),
        ):
            with self.subTest(method=method):
                self.assertIn(f"Task<bool> {method}(", source)
                self.assertIn(f"=>\n        view.{legacy}(", source)

    def test_navigation_bridge_handles_public_and_internal_maui_properties(self):
        source = NAVIGATION.read_text(encoding="utf-8")
        self.assertIn("#if PKFORGE_MAUI9_COMPAT", source)
        self.assertIn("BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic", source)
        self.assertIn('GetProperty(\n            "NavigationType"', source)
        self.assertIn("return NavigationTypeProperty.GetValue(args)?.ToString();", source)
        self.assertIn("return args.NavigationType.ToString();", source)

    def test_navigation_classifications_preserve_required_actions(self):
        source = NAVIGATION.read_text(encoding="utf-8")
        self.assertIn('Is(args, "Push")', source)
        self.assertIn('Is(args, "Pop", "PopToRoot", "Remove")', source)

    def test_all_navigation_call_sites_use_the_compatibility_helper(self):
        call_sites = {
            "BankPage.cs": "NavigatedFromCompat.IsPopOrPopToRootOrRemove(args)",
            "BoxBrowserPage.cs": "NavigatedFromCompat.IsPush(args)",
            "ItemBankPage.cs": "NavigatedFromCompat.IsPopOrPopToRootOrRemove(args)",
        }
        for file_name, expression in call_sites.items():
            path = ROOT / "src/PKForge.App/Views" / file_name
            source = path.read_text(encoding="utf-8")
            with self.subTest(file=file_name):
                self.assertIn(expression, source)
                self.assertNotIn("args.NavigationType", source)


if __name__ == "__main__":
    unittest.main()
