import unittest
import json
import tempfile
from pathlib import Path
from unittest.mock import patch
import server


class RadarDataTests(unittest.TestCase):
    def test_map_aliases(self):
        self.assertEqual(server.map_key('bigmap'), 'customs')
        self.assertEqual(server.map_key('Sandbox_high'), 'ground-zero')
        self.assertEqual(server.map_key('factory4_day'), 'factory')
        self.assertEqual(server.map_key('woods'), 'woods')

    def test_map_metadata_is_available_without_bundled_artwork(self):
        self.assertEqual(len(server.MAPS), 11)
        self.assertTrue((server.ROOT / "maps" / ".gitkeep").exists())
        self.assertEqual(list((server.ROOT / "maps").glob("*.svg")), [])
        for key, entry in server.MAPS.items():
            self.assertTrue(entry["file"].endswith(".svg"), key)
            self.assertTrue(entry["defaultFloor"], key)
            self.assertGreater(len(entry["floors"]), 0, key)

    def test_missing_user_map_artwork_is_not_reported_as_ready(self):
        for key in server.MAPS:
            with self.subTest(map_key=key):
                self.assertIsNone(server.map_svg_path(key))

    def test_interchange_automatic_coordinate_alignment(self):
        entry = server.MAPS['interchange']
        viewbox = [0, 0, 1127.6852, 947.02582]
        self.assertEqual(server.world_to_svg(entry, 598, -442, viewbox), [0, 0])
        bottom_right = server.world_to_svg(entry, -433, 426, viewbox)
        self.assertAlmostEqual(bottom_right[0], 1127.6852, places=4)
        self.assertAlmostEqual(bottom_right[1], 947.02582, places=4)
        sample = server.world_to_svg(entry, 7.86, -27.57, viewbox)
        self.assertAlmostEqual(sample[0], 645.4822, places=3)
        self.assertAlmostEqual(sample[1], 452.1612, places=3)

    def test_all_map_rotation_corner_mappings(self):
        # A neutral viewBox keeps coordinate-transform tests independent from
        # user-provided SVG artwork, which is intentionally not bundled.
        for key, entry in server.MAPS.items():
            viewbox = [0, 0, 1000, 800]
            vx, vy, vw, vh = viewbox
            (x_max, z_min), (x_min, z_max) = entry['bounds']
            rotation = entry['rotation']
            if rotation == 0:
                top_left, bottom_right = (x_min, z_max), (x_max, z_min)
            elif rotation == 90:
                top_left, bottom_right = (x_max, z_min), (x_min, z_max)
            elif rotation == 180:
                top_left, bottom_right = (x_max, z_min), (x_min, z_max)
            else:
                top_left, bottom_right = (x_min, z_max), (x_max, z_min)
            p0 = server.world_to_svg(entry, top_left[0], top_left[1], viewbox)
            p1 = server.world_to_svg(entry, bottom_right[0], bottom_right[1], viewbox)
            self.assertAlmostEqual(p0[0], vx, places=5, msg=key)
            self.assertAlmostEqual(p0[1], vy, places=5, msg=key)
            self.assertAlmostEqual(p1[0], vx + vw, places=5, msg=key)
            self.assertAlmostEqual(p1[1], vy + vh, places=5, msg=key)

    def test_item_groups(self):
        self.assertEqual(server.classify_item(['ammo'], [], 100, False), 'ammo')
        self.assertEqual(server.classify_item(['key'], [], 100, False), 'keys')
        self.assertEqual(server.classify_item(['weapon'], [], 100, False), 'weapons')
        self.assertEqual(server.classify_item(['barter'], ['Valuables'], 100, False), 'valuables')
        self.assertEqual(server.classify_item(['item', 'barter'], ['Items', 'Barter', 'Valuables'], 100, False), 'valuables')
        self.assertEqual(server.classify_item(['barter'], ['Barter'], 100, False), 'barter')
        self.assertEqual(server.classify_item(['ammo'], [], 100, True), 'ammo')

    def test_full_item_category_rules(self):
        cases = [
            (["ammoBox"], [], [], "ammo"),
            (["keys"], [], [], "keys"),
            (["injectors"], [], [], "medical"),
            (["grenade"], [], [], "grenades"),
            (["gun"], [], [], "weapons"),
            (["mods"], [], [], "mods"),
            (["armorPlate"], [], [], "armor"),
            (["backpack"], [], [], "gear"),
            (["provisions"], [], [], "food"),
            (["container"], [], [], "containers"),
            (["poster"], [], [], "collectibles"),
            (["barter"], [], ["Valuables", "Barter"], "valuables"),
            (["barter"], [], ["Barter"], "barter"),
            ([], [], ["Медицинские предметы"], "medical"),
        ]
        for types, categories, handbook, expected in cases:
            with self.subTest(types=types, categories=categories, handbook=handbook):
                self.assertEqual(server.classify_item(types, categories, None, False, handbook), expected)

    def test_trader_and_market_price_calculation(self):
        info = {
            "avg24hPrice": 14500,
            "lastLowPrice": 13000,
            "basePrice": 9000,
            "sellFor": [
                {"source": "therapist", "price": 16000, "priceRUB": 16000, "currency": "RUB"},
                {"source": "prapor", "price": 12000, "priceRUB": 12000, "currency": "RUB"},
                {"source": "fleaMarket", "price": 14000, "priceRUB": 14000, "currency": "RUB"},
            ],
        }
        result = server.normalize_item_prices(info)
        self.assertEqual(result["marketPrice"], 14500)
        self.assertEqual(result["bestTraderPrice"], 16000)
        self.assertEqual(result["price"], 16000)
        self.assertEqual(result["priceSource"], "Терапевт")
        self.assertEqual(result["traderPrices"][0]["trader"], "Терапевт")
        self.assertEqual(result["traderPrices"][0]["priceRUB"], 16000)

    def test_graphql_item_normalization_preserves_category_and_sell_prices(self):
        raw = [{
            "id": "item-graph",
            "name": "Патроны BP",
            "shortName": "BP",
            "normalizedName": "ammo-bp",
            "types": ["ammo"],
            "categories": [{"id": "cat-ammo", "name": "Ammo"}],
            "handbookCategories": [{"id": "handbook-ammo", "name": "Ammunition"}],
            "avg24hPrice": 4200,
            "basePrice": 1000,
            "baseImageLink": "https://assets.tarkov.dev/item-graph-base-image.webp",
            "sellFor": [{"source": "therapist", "price": 5000, "priceRUB": 5000, "currency": "RUB"}],
        }]
        items = server.normalized_item_index(raw)
        item = server.normalize_catalog_item(items["item-graph"])
        self.assertEqual(item["group"], "ammo")
        self.assertEqual(item["categoryPath"], ["Ammunition", "Ammo"])
        self.assertEqual(item["price"], 5000)
        self.assertEqual(item["traderPrices"][0]["trader"], "Терапевт")
        self.assertIn("baseImageLink", item)

    def test_active_quest_items(self):
        state = {
            'active': True,
            'map': 'bigmap',
            'questIds': ['quest-1'],
            'loot': [
                {'id': 'item-1', 'x': 1, 'y': 0, 'z': 2, 'count': 1},
                {'id': 'item-2', 'x': 3, 'y': 0, 'z': 4, 'count': 30},
            ],
        }
        items = {
            'item-1': {'name': 'Quest Part', 'shortName': 'QPart', 'types': ['barter'], 'categories': [{'name': 'Barter'}], 'avg24hPrice': 2000},
            'item-2': {'name': 'Ammo', 'shortName': 'Ammo', 'types': ['ammo'], 'categories': [{'name': 'Ammo'}], 'avg24hPrice': 3000},
        }
        tasks = {'quest-1': {'name': 'Test Quest', 'items': [{'id': 'item-1', 'name': 'QPart'}]}}
        result = server.enrich(state, items, tasks)
        self.assertEqual(result['map'], 'customs')
        self.assertTrue(result['loot'][0]['questRequired'])
        self.assertEqual(result['loot'][0]['group'], 'barter')
        self.assertFalse(result['loot'][1]['questRequired'])
        self.assertEqual(result['loot'][1]['group'], 'ammo')
        self.assertEqual(result['loot'][0]['questNames'], ['Test Quest'])

    def test_local_spt_quest_templates_and_completed_conditions(self):
        with tempfile.TemporaryDirectory() as temp:
            game = Path(temp)
            templates = game / "SPT_Data" / "Server" / "database" / "templates"
            templates.mkdir(parents=True)
            quests = {
                "quest-1": {
                    "_id": "quest-1",
                    "QuestName": "Test local SPT quest",
                    "conditions": {"AvailableForFinish": [
                        {"conditionType": "HandoverItem", "id": "condition-a", "target": ["item-a"], "value": 2},
                        {"conditionType": "FindItem", "id": "condition-b", "target": ["item-b"], "value": 1},
                    ]},
                }
            }
            (templates / "quests.json").write_text(json.dumps(quests), encoding="utf-8")
            with patch.object(server, "CONFIG_FILE", game / "config.json"):
                (game / "config.json").write_text(json.dumps({"gameDir": str(game)}), encoding="utf-8")
                tasks, path = server.load_local_tasks()
            self.assertIn("quest-1", tasks)
            self.assertEqual(len(tasks["quest-1"]["items"]), 2)
            self.assertTrue(path.endswith("quests.json"))

            state = {
                "active": True,
                "activeQuests": [{"id": "quest-1", "completedConditionIds": ["condition-b"]}],
                "loot": [
                    {"id": "item-a", "x": 1, "y": 0, "z": 1},
                    {"id": "item-b", "x": 2, "y": 0, "z": 2},
                ],
            }
            enriched = server.enrich(state, {}, tasks)
            self.assertTrue(enriched["loot"][0]["questRequired"])
            self.assertFalse(enriched["loot"][1]["questRequired"])

    def test_local_item_templates_are_used_as_fallback(self):
        with tempfile.TemporaryDirectory() as temp:
            game = Path(temp)
            templates = game / "SPT_Data" / "Server" / "database" / "templates"
            templates.mkdir(parents=True)
            (templates / "items.json").write_text(json.dumps({
                "item-a": {"_id": "item-a", "_name": "Test Ammo", "_parent": "cat-ammo", "_props": {"ShortName": "Ammo", "HandbookPrice": 1234}}
            }), encoding="utf-8")
            (templates / "handbook.json").write_text(json.dumps({
                "Categories": [{"Id": "cat-ammo", "ParentId": "root", "Name": "Ammo"}],
                "Items": [{"Id": "item-a", "ParentId": "cat-ammo", "Price": 1234}],
            }), encoding="utf-8")
            with patch.object(server, "CONFIG_FILE", game / "config.json"):
                (game / "config.json").write_text(json.dumps({"gameDir": str(game)}), encoding="utf-8")
                items, _ = server.load_local_items()
            self.assertEqual(items["item-a"]["shortName"], "Ammo")
            self.assertEqual(server.classify_item(items["item-a"]["types"], [c["name"] for c in items["item-a"]["categories"]], 1234, False), "ammo")

    def test_json_tarkov_item_and_task_normalization(self):
        raw_items = {"data": {
            "item-1": {"id": "item-1", "name": "item-1 Name", "shortName": "item-1 ShortName", "normalizedName": "ammo-bp", "types": ["ammo"], "avg24hPrice": 5000, "lastLowPrice": 4500, "baseImageLink": "https://assets.tarkov.dev/item-1-base-image.webp"}
        }}
        translations = {"item-1 Name": "Патроны BP", "item-1 ShortName": "BP"}
        items = server.normalized_item_index(raw_items, translations)
        self.assertEqual(items["item-1"]["name"], "Патроны BP")
        self.assertEqual(items["item-1"]["shortName"], "BP")
        self.assertEqual(items["item-1"]["types"], ["ammo"])
        self.assertEqual(items["item-1"]["category"], "Ammo")
        self.assertEqual(items["item-1"]["baseImageLink"], "https://assets.tarkov.dev/item-1-base-image.webp")

        raw_tasks = {"data": {
            "quest-1": {"id": "quest-1", "name": "quest-1 Name", "normalizedName": "test-quest", "objectives": [
                {"id": "condition-1", "type": "Item", "description": "Найти предмет", "items": ["item-1"], "count": 2, "foundInRaid": True,
                 "maps": [{"id": "map-1", "name": "Customs", "normalizedName": "customs"}],
                 "zones": [{"id": "zone-1", "map": {"id": "map-1", "name": "Customs", "normalizedName": "customs"},
                            "position": {"x": 1, "y": 2, "z": 3},
                            "outline": [{"x": 0, "y": 0, "z": 0}, {"x": 2, "y": 0, "z": 0}, {"x": 2, "y": 0, "z": 2}],
                            "top": 4, "bottom": 0}],
                 "possibleLocations": [{"map": {"normalizedName": "customs"}, "positions": [{"x": 4, "y": 1, "z": 5}]}],
                 "distance": {"compareMethod": "greaterThan", "value": 100}, "targetNames": ["Scav"]}
            ]}
        }}
        tasks = server.normalized_task_index(raw_tasks, {"quest-1 Name": "Тестовый квест"})
        self.assertEqual(tasks["quest-1"]["name"], "Тестовый квест")
        self.assertEqual(tasks["quest-1"]["items"][0]["id"], "item-1")
        self.assertEqual(tasks["quest-1"]["items"][0]["conditionId"], "condition-1")
        objective = tasks["quest-1"]["objectives"][0]
        self.assertEqual(objective["maps"], ["customs"])
        self.assertEqual(objective["zones"][0]["mapKey"], "customs")
        self.assertEqual(len(objective["zones"][0]["outline"]), 3)
        self.assertEqual(objective["possibleLocations"][0]["positions"][0]["z"], 5)
        self.assertEqual(objective["distance"]["value"], 100)
        self.assertEqual(objective["targetNames"], ["Scav"])



    def test_task_zone_map_ids_resolve_through_map_catalog(self):
        maps = server.normalized_map_index({"maps": [{
            "id": "opaque-map-id-123", "name": "Interchange", "normalizedName": "interchange"
        }]}, {})
        aliases = server.build_map_aliases(maps)
        tasks = server.normalized_task_index({"data": {
            "quest-opaque": {
                "id": "quest-opaque", "name": "Quest", "objectives": [{
                    "id": "condition-opaque", "type": "TaskObjectiveBasic",
                    "maps": [{"id": "opaque-map-id-123"}],
                    "zones": [{
                        "id": "zone-opaque", "map": {"id": "opaque-map-id-123"},
                        "position": {"x": 12, "y": 1, "z": 34},
                        "outline": [
                            {"x": 10, "y": 1, "z": 30},
                            {"x": 14, "y": 1, "z": 30},
                            {"x": 14, "y": 1, "z": 38},
                        ],
                    }],
                }],
            }
        }}, {}, aliases)
        objective = tasks["quest-opaque"]["objectives"][0]
        self.assertEqual(objective["maps"], ["interchange"])
        self.assertEqual(objective["zones"][0]["mapKey"], "interchange")
        self.assertEqual(server.map_key("The Lab"), "the-lab")
        self.assertEqual(server.map_key("Ground Zero"), "ground-zero")

    def test_progression_data_normalization_and_enrichment(self):
        maps = server.normalized_map_index({
            "maps": [{
                "id": "map-id",
                "name": "map-id Name",
                "normalizedName": "interchange",
                "extracts": [{
                    "id": "extract-1", "name": "Emercom Checkpoint",
                    "faction": "PMC",
                    "position": {"x": 10, "y": 0, "z": 20},
                    "outline": [{"x": 8, "y": 0, "z": 18}, {"x": 12, "y": 0, "z": 18}, {"x": 12, "y": 0, "z": 22}],
                }],
                "transits": [{"id": "transit-1", "name": "Factory", "position": {"x": 30, "y": 0, "z": 40}}],
            }]
        }, {})
        self.assertIn("interchange", maps)
        self.assertEqual(maps["interchange"]["extracts"][0]["position"]["x"], 10)
        self.assertEqual(maps["interchange"]["transits"][0]["kind"], "transit")

        hideout = server.normalized_hideout_index({
            "hideout": [{
                "id": "station-1", "name": "Generator", "normalizedName": "generator", "tarkovDataId": 4,
                "levels": [
                    {"level": 1, "itemRequirements": [{"item": {"id": "fuel-id", "name": "Fuel", "shortName": "Fuel"}, "count": 2}]},
                    {"level": 2, "itemRequirements": [{"item": {"id": "spark-id", "name": "Spark Plug"}, "count": 3}]},
                ],
            }]
        }, {})
        self.assertEqual(hideout["station-1"]["levels"][1]["itemRequirements"][0]["id"], "spark-id")

        tasks = {
            "quest-1": {
                "name": "Active quest",
                "items": [{"id": "quest-item", "conditionId": "c1"}],
                "objectives": [{
                    "id": "c2", "type": "TaskObjectiveBasic", "description": "Go to the room",
                    "maps": ["interchange"],
                    "distance": {"compareMethod": "greaterThan", "value": 100},
                    "targetNames": ["Scav"],
                    "zones": [{
                        "id": "zone-1", "mapKey": "interchange",
                        "position": {"x": 5, "y": 0, "z": 6},
                        "outline": [{"x": 4, "y": 0, "z": 5}, {"x": 6, "y": 0, "z": 5}, {"x": 6, "y": 0, "z": 7}],
                    }],
                    "possibleLocations": [],
                }],
            }
        }
        state = {
            "active": True, "map": "interchange",
            "activeQuests": [{"id": "quest-1", "completedConditionIds": []}],
            "hideoutLevels": {"4": 1, "generator": 1},
            "corpses": [{"x": 12, "y": 0, "z": 14, "ownerKind": "pmc", "ownerType": "bot", "name": "Test PMC"}],
            "loot": [
                {"id": "quest-item", "x": 1, "y": 0, "z": 2},
                {"id": "spark-id", "x": 2, "y": 0, "z": 3},
            ],
        }
        enriched = server.enrich(
            state, {}, tasks, maps, hideout
        )
        self.assertTrue(enriched["loot"][0]["questRequired"])
        self.assertTrue(enriched["loot"][1]["hideoutRequired"])
        self.assertEqual(enriched["loot"][1]["hideoutRequirements"][0]["station"], "Generator")
        self.assertEqual(enriched["extracts"][0]["name"], "Emercom Checkpoint")
        self.assertEqual(enriched["transits"][0]["name"], "Factory")
        self.assertEqual(len(enriched["questObjectives"]), 1)
        self.assertEqual(enriched["questObjectives"][0]["distance"]["value"], 100)
        self.assertEqual(enriched["questObjectives"][0]["targetNames"], ["Scav"])
        self.assertEqual(enriched["questDiagnostics"]["zonesOnMap"], 1)
        self.assertEqual(enriched["questDiagnostics"]["matchedTasks"], 1)
        self.assertEqual(enriched["corpses"][0]["ownerKind"], "pmc")
        self.assertEqual(enriched["corpses"][0]["ownerType"], "bot")
        self.assertEqual(enriched["corpses"][0]["name"], "Test PMC")

    def test_active_quest_matches_alternate_id_and_repairs_cached_map_reference(self):
        maps = server.normalized_map_index({"maps": [{
            "id": "opaque-map-id", "name": "Interchange", "normalizedName": "interchange",
            "extracts": [],
        }]}, {})
        tasks = {
            "tarkov-task-key": {
                "id": "tarkov-task-key", "tarkovDataId": "spt-quest-id",
                "name": "Tracked task", "normalizedName": "tracked-task",
                "objectives": [{
                    "id": "visit-condition", "type": "TaskObjectiveBasic",
                    "maps": ["opaque-map-id"],
                    "zones": [{
                        "id": "cached-zone", "mapKey": "opaque-map-id", "mapName": "Interchange",
                        "position": {"x": 1, "y": 0, "z": 2},
                        "outline": [
                            {"x": 0, "y": 0, "z": 0},
                            {"x": 2, "y": 0, "z": 0},
                            {"x": 2, "y": 0, "z": 2},
                        ],
                    }],
                    "possibleLocations": [],
                }],
            }
        }
        result = server.enrich({
            "active": True, "map": "Interchange",
            "activeQuests": [{"id": "spt-quest-id", "completedConditionIds": []}],
            "loot": [],
        }, {}, tasks, maps)
        self.assertEqual(result["matchedQuestCount"], 1)
        self.assertEqual(result["questObjectives"][0]["zones"][0]["mapKey"], "interchange")
        self.assertEqual(result["questDiagnostics"]["zonesOnMap"], 1)

    def test_demo_contains_typed_corpse_markers(self):
        state = server.demo()
        self.assertGreaterEqual(len(state["corpses"]), 3)
        self.assertEqual({corpse["ownerKind"] for corpse in state["corpses"]}, {"pmc", "scav", "boss"})
        self.assertTrue(all(corpse["ownerType"] == "bot" for corpse in state["corpses"]))
        self.assertTrue(all(corpse["kind"] == "corpse" for corpse in state["corpses"]))

    def test_item_catalog_writes_json_and_csv_tables(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(server, "CATALOG_FILE", Path(temp) / "item_catalog.json"), \
                 patch.object(server, "CATALOG_CSV_FILE", Path(temp) / "item_catalog.csv"):
                catalog = server.write_item_catalog({
                    "ammo-id": {
                        "id": "ammo-id", "name": "Тестовые патроны", "shortName": "Ammo",
                        "types": ["ammo"], "categories": [{"name": "Ammo"}],
                        "properties": {"caliber": "Caliber556x45NATO"},
                        "avg24hPrice": 1000, "basePrice": 100,
                        "sellFor": [{"source": "prapor", "priceRUB": 700, "currency": "RUB"}],
                    }
                })
                self.assertEqual(catalog["ammo-id"]["group"], "ammo")
                self.assertEqual(catalog["ammo-id"]["price"], 1000)
                self.assertEqual(catalog["ammo-id"]["caliberLabel"], "5.56×45")
                self.assertTrue((Path(temp) / "item_catalog.json").exists())
                csv_text = (Path(temp) / "item_catalog.csv").read_text(encoding="utf-8-sig")
                self.assertIn("Тестовые патроны", csv_text)
                self.assertIn("Патроны", csv_text)
                self.assertIn("5.56×45", csv_text)
                self.assertIn("caliberLabel", csv_text)

    def test_ammo_caliber_is_extracted_and_added_to_raid_loot(self):
        item_id = "ammo-ssa-ap-id"
        raw_items = {
            item_id: {
                "id": item_id,
                "name": item_id + " Name",
                "shortName": item_id + " ShortName",
                "normalizedName": "556x45-ssa-ap",
                "types": ["ammo"],
                "properties": {"ammo": {"caliber": "Caliber556x45NATO"}},
            }
        }
        translations = {
            item_id + " Name": "5.56×45 мм SSA AP",
            item_id + " ShortName": "SSA AP",
        }
        indexed = server.normalized_json_item_index(raw_items, translations)
        self.assertEqual(indexed[item_id]["caliber"], "Caliber556x45NATO")
        self.assertEqual(indexed[item_id]["caliberLabel"], "5.56×45")

        state = server.enrich({
            "active": True,
            "map": "interchange",
            "loot": [{"id": item_id, "x": 1, "y": 0, "z": 2, "count": 60}],
        }, indexed, {})
        loot = state["loot"][0]
        self.assertEqual(loot["name"], "SSA AP")
        self.assertEqual(loot["shortName"], "SSA AP")
        self.assertEqual(loot["fullName"], "5.56×45 мм SSA AP")
        self.assertEqual(loot["caliberLabel"], "5.56×45")
        self.assertEqual(loot["group"], "ammo")

    def test_ammo_short_name_fallback_removes_leading_caliber(self):
        item_id = "ammo-fallback"
        indexed = server.normalized_json_item_index({
            item_id: {
                "id": item_id,
                "name": item_id + " Name",
                "shortName": item_id + " ShortName",
                "normalizedName": "556x45-ssa-ap",
                "wikiLink": "https://escapefromtarkov.fandom.com/wiki/5.56x45_mm_SSA_AP",
                "types": ["ammo"],
            }
        }, {})
        self.assertEqual(indexed[item_id]["shortName"], "SSA AP")
        self.assertEqual(indexed[item_id]["name"], "5.56x45 mm SSA AP")
        self.assertEqual(server.compact_item_short_name("gpu", ["barter"]), "GPU")

    def test_format_common_tarkov_calibers(self):
        cases = {
            "Caliber556x45NATO": "5.56×45",
            "Caliber545x39": "5.45×39",
            "Caliber762x39": "7.62×39",
            "Caliber762x51": "7.62×51",
            "Caliber9x19PARA": "9×19",
            "Caliber12g": "12 gauge",
            "Caliber366TKM": ".366 TKM",
        }
        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(server.format_caliber(raw), expected)

    def test_item_icon_is_fetched_and_cached(self):
        import tempfile
        from pathlib import Path
        webp = b"RIFF" + b"0000" + b"WEBP" + b"fake-image"
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(server, "ICON_DIR", Path(temp)), patch.object(server, "fetch", return_value=(webp, "image/webp")) as fetch_mock:
                data, mime = server.item_icon_response(
                    "item-123",
                    {"item-123": {"baseImageLink": "https://assets.tarkov.dev/item-123-base-image.webp"}},
                )
                self.assertEqual(data, webp)
                self.assertEqual(mime, "image/webp")
                self.assertTrue((Path(temp) / "item-123.webp").exists())
                fetch_mock.assert_called_once()
                # A second request is served from the local cache without a network call.
                data2, mime2 = server.item_icon_response("item-123", {})
                self.assertEqual(data2, webp)
                self.assertEqual(mime2, "image/webp")
                fetch_mock.assert_called_once()

    def test_item_icon_rejects_unsafe_ids(self):
        self.assertEqual(server.item_icon_response("../outside", {}), (None, None))

    def test_json_api_extracts_wrapped_items_and_traders(self):
        item_id = "0123456789abcdef01234567"
        item = {
            "id": item_id,
            "name": item_id + " Name",
            "shortName": item_id + " ShortName",
            "normalizedName": "gpu",
            "wikiLink": "https://escapefromtarkov.fandom.com/wiki/Graphics_card",
            "types": ["barter"],
            "categories": [],
            "handbookCategories": ["5b47574386f77428ca22b2f1"],
            "avg24hPrice": 30000,
            "lastLowPrice": 28000,
            "basePrice": 5000,
            "sellToTrader": [{"trader": "therapist-id", "priceRUB": 25000}],
            "iconLink": "https://assets.tarkov.dev/gpu-icon.webp",
        }
        raw_items = {"items": {item_id: item}}
        translations = {
            item_id + " Name": "Видеокарта",
            item_id + " ShortName": "GPU",
        }
        traders = {"therapist-id": {"id": "therapist-id", "normalizedName": "therapist"}}

        extracted_items = server.extract_json_dataset(raw_items, "items")
        self.assertIn(item_id, extracted_items)

        indexed = server.normalized_json_item_index(extracted_items, translations, traders)
        normalized = server.normalize_catalog_item(indexed[item_id])
        self.assertEqual(normalized["name"], "Видеокарта")
        self.assertEqual(normalized["shortName"], "GPU")
        self.assertEqual(normalized["group"], "valuables")
        self.assertEqual(normalized["marketPrice"], 30000)
        self.assertEqual(normalized["bestTraderPrice"], 25000)
        self.assertEqual(normalized["traderPrices"][0]["trader"], "Терапевт")
        self.assertEqual(normalized["traderPrices"][0]["priceRUB"], 25000)
        self.assertEqual(normalized["price"], 30000)
        self.assertEqual(normalized["baseImageLink"], "https://assets.tarkov.dev/gpu-icon.webp")
        barter_item = server.normalize_catalog_item({
            "types": ["barter"],
            "handbookCategories": ["5b47574386f77428ca22b33e"],
            "categories": [],
            "name": "Tool",
            "normalizedName": "tool",
        })
        self.assertEqual(barter_item["group"], "barter")

    def test_catalog_subcategories_use_specific_handbook_names(self):
        for path, expected in (
            (["Barter items", "Building materials"], "Стройматериалы"),
            (["Electronics", "Barter"], "Электроника"),
            (["Бартер", "Инструменты"], "Инструменты"),
            (["Barter items"], "Без подкатегории"),
        ):
            with self.subTest(path=path):
                self.assertEqual(server.item_subcategory("barter", path, "Бартер"), expected)
        item = server.normalize_catalog_item({
            "name": "Bolts", "types": ["barter"],
            "handbookCategories": ["Building materials", "Barter items"],
        })
        self.assertEqual(item["subcategory"], "Стройматериалы")

    def test_json_api_uses_wiki_link_when_translation_is_missing(self):
        item_id = "abcdef0123456789abcdef01"
        indexed = server.normalized_json_item_index({
            item_id: {
                "id": item_id,
                "name": item_id + " Name",
                "shortName": item_id + " ShortName",
                "normalizedName": "colt-m4a1",
                "wikiLink": "https://escapefromtarkov.fandom.com/wiki/Colt_M4A1_5.56x45_assault_rifle",
                "types": ["gun"],
            }
        })
        self.assertEqual(indexed[item_id]["name"], "Colt M4A1 5.56x45 assault rifle")
        self.assertEqual(indexed[item_id]["group"] if "group" in indexed[item_id] else server.classify_item(indexed[item_id]["types"], []), "weapons")

    def test_sync_uses_current_json_api_and_builds_full_table(self):
        with tempfile.TemporaryDirectory() as temp:
            temp_path = Path(temp)
            item_id = "0123456789abcdef01234567"
            raw_items = {}
            for index in range(1000):
                current_id = item_id[:-4] + f"{index:04x}"
                raw_items[current_id] = {
                    "id": current_id,
                    "name": current_id + " Name",
                    "shortName": current_id + " ShortName",
                    "normalizedName": f"test-ammo-{index}",
                    "types": ["ammo"],
                    "avg24hPrice": 7000 + index,
                    "basePrice": 1234,
                }
            payloads = {
                "regular/items": {"items": raw_items},
                "regular/items_ru": {},
                "regular/traders": {},
                "regular/tasks": {"tasks": {
                    "quest-sync": {"id": "quest-sync", "name": "Sync Quest", "normalizedName": "sync-quest",
                                   "objectives": [{"id": "objective-sync", "type": "Basic", "description": "Visit zone",
                                                   "maps": [{"normalizedName": "customs"}],
                                                   "zones": [{"id": "zone-sync", "map": {"normalizedName": "customs"},
                                                              "position": {"x": 1, "y": 0, "z": 2}}]}]}
                }},
                "regular/tasks_ru": {},
                "regular/maps": {"maps": [{
                    "id": "customs-id", "name": "Customs", "normalizedName": "customs",
                    "extracts": [{"id": "exit-sync", "name": "Crossroads", "position": {"x": 1, "y": 0, "z": 2}}]
                }]},
                "regular/maps_ru": {},
                "regular/hideout": {"hideout": [{
                    "id": "generator-id", "name": "Generator", "normalizedName": "generator",
                    "tarkovDataId": 4,
                    "levels": [{"level": 1, "itemRequirements": [{"item": {"id": "fuel-sync", "name": "Fuel"}, "count": 1}]}]
                }]},
                "regular/hideout_ru": {},
            }

            def fake_endpoint(path, limit=100_000_000):
                return payloads[path]

            with patch.object(server, "ITEMS_FILE", temp_path / "items.json"), \
                 patch.object(server, "CATALOG_FILE", temp_path / "item_catalog.json"), \
                 patch.object(server, "CATALOG_CSV_FILE", temp_path / "item_catalog.csv"), \
                 patch.object(server, "TASKS_FILE", temp_path / "tasks.json"), \
                 patch.object(server, "MAP_DATA_FILE", temp_path / "map_data.json"), \
                 patch.object(server, "HIDEOUT_FILE", temp_path / "hideout.json"), \
                 patch.object(server, "load_local_items", return_value=({}, None)), \
                 patch.object(server, "json_endpoint", side_effect=fake_endpoint) as endpoint_mock:
                server.sync()

            items = json.loads((temp_path / "items.json").read_text(encoding="utf-8"))
            catalog = json.loads((temp_path / "item_catalog.json").read_text(encoding="utf-8"))
            csv_text = (temp_path / "item_catalog.csv").read_text(encoding="utf-8-sig")
            self.assertEqual(len(items), 1000)
            self.assertEqual(len(catalog), 1000)
            self.assertEqual(next(iter(catalog.values()))["group"], "ammo")
            self.assertIn("Патроны", csv_text)
            tasks_cache = json.loads((temp_path / "tasks.json").read_text(encoding="utf-8"))
            maps_cache = json.loads((temp_path / "map_data.json").read_text(encoding="utf-8"))
            hideout_cache = json.loads((temp_path / "hideout.json").read_text(encoding="utf-8"))
            self.assertEqual(tasks_cache["quest-sync"]["objectives"][0]["zones"][0]["mapKey"], "customs")
            self.assertEqual(maps_cache["customs"]["extracts"][0]["name"], "Crossroads")
            self.assertEqual(hideout_cache["generator-id"]["levels"][0]["itemRequirements"][0]["id"], "fuel-sync")
            self.assertEqual(
                [call.args[0] for call in endpoint_mock.call_args_list],
                ["regular/items", "regular/items_ru", "regular/traders",
                 "regular/maps", "regular/maps_ru", "regular/tasks", "regular/tasks_ru",
                 "regular/hideout", "regular/hideout_ru"],
            )

    def test_sync_rejects_small_partial_catalog_and_preserves_cache(self):
        with tempfile.TemporaryDirectory() as temp:
            temp_path = Path(temp)
            items_file = temp_path / "items.json"
            valid_cache = {f"valid-{index}": {"id": f"valid-{index}"} for index in range(1000)}
            items_file.write_text(json.dumps(valid_cache), encoding="utf-8")
            payloads = {
                "regular/items": {"items": {
                    "item-a": {"id": "item-a", "normalizedName": "too-small", "types": ["ammo"]}
                }},
                "regular/items_ru": {},
                "regular/traders": {},
            }

            def fake_endpoint(path, limit=100_000_000):
                return payloads[path]

            with patch.object(server, "ITEMS_FILE", items_file), \
                 patch.object(server, "CATALOG_FILE", temp_path / "item_catalog.json"), \
                 patch.object(server, "CATALOG_CSV_FILE", temp_path / "item_catalog.csv"), \
                 patch.object(server, "load_local_items", return_value=({}, None)), \
                 patch.object(server, "json_endpoint", side_effect=fake_endpoint):
                server.sync()

            self.assertEqual(len(json.loads(items_file.read_text(encoding="utf-8"))), 1000)
            self.assertFalse((temp_path / "item_catalog.json").exists())

    def test_sync_discards_pre_hotfix_six_row_cache(self):
        with tempfile.TemporaryDirectory() as temp:
            temp_path = Path(temp)
            items_file = temp_path / "items.json"
            catalog_file = temp_path / "item_catalog.json"
            csv_file = temp_path / "item_catalog.csv"
            partial = {f"old-{index}": {"id": f"old-{index}"} for index in range(6)}
            items_file.write_text(json.dumps(partial), encoding="utf-8")
            catalog_file.write_text(json.dumps(partial), encoding="utf-8")
            csv_file.write_text("id,name\\n", encoding="utf-8")
            payloads = {
                "regular/items": {"items": {
                    "item-a": {"id": "item-a", "normalizedName": "too-small", "types": ["ammo"]}
                }},
                "regular/items_ru": {},
                "regular/traders": {},
            }

            def fake_endpoint(path, limit=100_000_000):
                return payloads[path]

            with patch.object(server, "ITEMS_FILE", items_file), \
                 patch.object(server, "CATALOG_FILE", catalog_file), \
                 patch.object(server, "CATALOG_CSV_FILE", csv_file), \
                 patch.object(server, "load_local_items", return_value=({}, None)), \
                 patch.object(server, "json_endpoint", side_effect=fake_endpoint):
                server.sync()

            self.assertFalse(items_file.exists())
            self.assertFalse(catalog_file.exists())
            self.assertFalse(csv_file.exists())


    def test_hideout_highlight_uses_items_for_next_station_level(self):
        profile_levels = {"generator": 1, "watercollector": 0}
        hideout = {
            "generator": {
                "id": "generator", "name": "Generator", "normalizedName": "generator",
                "levels": [
                    {"level": 1, "itemRequirements": [{"id": "wire", "count": 2}]},
                    {"level": 2, "itemRequirements": [{"id": "wire", "count": 5}, {"id": "motor", "count": 1}]},
                ],
            },
            "watercollector": {
                "id": "watercollector", "name": "Water Collector", "normalizedName": "watercollector",
                "levels": [
                    {"level": 1, "itemRequirements": [{"id": "hose", "count": 1}]},
                ],
            },
        }
        required, matched = server._hideout_requirements(profile_levels, hideout)
        self.assertEqual(matched, 2)
        self.assertEqual(required["wire"], [{"station": "Generator", "level": 2, "count": 5}])
        self.assertEqual(required["motor"], [{"station": "Generator", "level": 2, "count": 1}])
        self.assertEqual(required["hose"], [{"station": "Water Collector", "level": 1, "count": 1}])

if __name__ == '__main__':
    unittest.main()
