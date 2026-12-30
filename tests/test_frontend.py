import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class FrontendReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        cls.js = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        cls.css = (ROOT / "web" / "style.css").read_text(encoding="utf-8")
        cls.plugin = (ROOT / "plugin" / "Plugin.cs").read_text(encoding="utf-8")
        cls.setup = (ROOT / "Setup.ps1").read_text(encoding="utf-8-sig")
        cls.setup_bytes = (ROOT / "Setup.ps1").read_bytes()
        cls.install_bytes = (ROOT / "Install.ps1").read_bytes()
        cls.setup_cmd = (ROOT / "SETUP.cmd").read_text(encoding="ascii")

    def test_release_controls_are_present(self):
        for element_id in (
            "sidebarToggle", "sidebarResizeHandle", "entitiesMaster",
            "lootTextSize", "priceInput", "lootPanel", "botPanel",
            "corpsePanel", "questPanel",
        ):
            with self.subTest(element_id=element_id):
                self.assertIn(f'id="{element_id}"', self.html)

    def test_catalog_and_subcategory_controls_are_wired(self):
        for element_id in ("catalogPanel", "catalogSearch", "catalogCategory",
                           "catalogFavoritesOnly", "catalogList", "catalogMore",
                           "catalogSubcategories", "raidSubcategories"):
            self.assertIn(f'id="{element_id}"', self.html)
        self.assertIn("api('/api/items')", self.js)
        self.assertIn("matchesSubcategory(item, raidSelections, category)", self.js)
        self.assertIn("renderCatalog();", self.js)

    def test_vertical_indicator_is_a_large_full_marker_arrow(self):
        self.assertIn("function drawVerticalBadge", self.js)
        self.assertIn("const halfHead = r * 0.82", self.js)
        self.assertIn("Math.max(baseRadius, 8.5)", self.js)
        self.assertNotIn("function drawVerticalLootArrow", self.js)
        self.assertIn("drawVerticalBadge(verticalDelta(a), radius)", self.js)

    def test_corpses_use_skull_icon(self):
        self.assertIn("function drawCorpseSkull", self.js)
        self.assertIn("marker.textContent = '☠'", self.js)
        self.assertNotIn("ctx.moveTo(x - 3, y - 3); ctx.lineTo(x + 3, y + 3)", self.js)

    def test_hideout_highlight_has_visible_legend(self):
        self.assertIn('class="hideout-legend"', self.html)
        self.assertIn("#58d8e8", self.css)
        self.assertIn("следующего уровня убежища", self.html)

    def test_quest_markers_use_magnifier(self):
        self.assertIn("function drawQuestMagnifier", self.js)
        self.assertIn("drawQuestMagnifier(x, y, questColor, 8)", self.js)
        self.assertNotIn("ctx.fillText('Q', x, y + 0.5)", self.js)

    def test_price_input_and_slider_are_synchronized(self):
        self.assertIn("$('priceInput').addEventListener('input'", self.js)
        self.assertIn("slider.step = '1'", self.js)

    def test_sidebar_resize_and_collapsible_panels_are_wired(self):
        self.assertIn("function initSidebarControls()", self.js)
        self.assertIn("function initCollapsiblePanels()", self.js)
        self.assertIn("sidebar-collapsed", self.css)
        self.assertIn("#sidebarResizeHandle", self.css)

    def test_independent_loot_text_size_is_persisted(self):
        self.assertIn("lootTextSize: Number($('lootTextSize').value)", self.js)
        self.assertIn("Number($('lootTextSize')?.value)", self.js)

    def test_guided_setup_restores_builds_and_installs(self):
        self.assertTrue((ROOT / "SETUP.cmd").is_file())
        self.assertIn("$prebuiltDll", self.setup)
        self.assertIn("if (Test-Path $dll)", self.setup)
        self.assertIn("dotnet restore", self.setup)
        self.assertIn("dotnet build", self.setup)
        self.assertIn("$winget.Source install", self.setup)
        self.assertIn("SPTWebRadar.dll", self.setup)
        self.assertIn("--sync", self.setup)
        self.assertIn("1.0.4 — SETUP", self.setup)
        self.assertIn("готовую DLL", self.setup)

    def test_powershell_scripts_are_windows_powershell_51_utf8(self):
        self.assertTrue(self.setup_bytes.startswith(bytes([239, 187, 191])))
        self.assertTrue(self.install_bytes.startswith(bytes([239, 187, 191])))
        self.assertIn("chcp 65001 >nul", self.setup_cmd)
        self.assertIn("import sys; print(sys.version_info)", self.setup)
        self.assertNotIn('print("Python"', self.setup)
        self.assertNotIn("print('Python'", self.setup)

    def test_plugin_version_is_1_0_4(self):
        self.assertIn('"1.0.4"', self.plugin)


if __name__ == "__main__":
    unittest.main()
