# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
The data of the shipped armature assets, the asset library and the Object Mode shelf (#7201).

Run it from the repository root:
    bforartists -b --factory-startup --python-exit-code 1 \
        --python scripts/addons_core/bfa_rigging/tests/test_contract.py
"""

import json
import os
import sys
import tempfile
import types
import unittest

import bpy

ADDONS_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ADDONS_DIR)
sys.dont_write_bytecode = True          # no __pycache__ beside the sources

import bfa_rigging
from bfa_rigging import contract, limb, shelf, tube

# object name in parts.blend -> kind, variant ids, joints of the first variant
ASSETS = {
    "Part Arm": ("arm", ["arm", "chain2", "chain3"], 4),
    "Part Leg": ("leg", ["leg"], 4),
    "Part Spine": ("spine", ["spine"], 5),
}


def library():
    return next((lib for lib in bpy.context.preferences.filepaths.asset_libraries if lib.name == shelf.LIB_NAME), None)


def load_assets(folder):
    with bpy.data.libraries.load(os.path.join(folder, "parts.blend"), assets_only=True) as (src, dst):
        dst.objects = list(src.objects)
    return {o.name: o for o in dst.objects}


def offered_in_object_mode(obj):
    """whether the Object Mode asset shelf lists this object asset"""
    asset = types.SimpleNamespace(id_type='OBJECT', metadata=obj.asset_data)
    return bpy.types.VIEW3D_AST_object.asset_poll(asset)


class TestContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        bfa_rigging.register()
        cls.objects = load_assets(library().path)

    @classmethod
    def tearDownClass(cls):
        for obj in cls.objects.values():
            arm = obj.data
            bpy.data.objects.remove(obj)
            bpy.data.armatures.remove(arm)
        bfa_rigging.unregister()

    def test_add_on_is_off_by_default(self):
        self.assertNotIn("bfa_rigging", bpy.context.preferences.addons)

    def test_library_lists_the_assets(self):
        self.assertEqual(sorted(self.objects), sorted(ASSETS))
        for obj in self.objects.values():
            self.assertTrue(shelf.is_part(types.SimpleNamespace(metadata=obj.asset_data)), obj.name)

    def test_read_shipped_contracts(self):
        for name, (kind, variants, joints) in ASSETS.items():
            with self.subTest(name):
                obj = self.objects[name]
                c = contract.read(obj)
                self.assertEqual(c["kind"], kind)
                self.assertEqual([v["id"] for v in c["variants"]], variants)
                self.assertEqual(len(c["variants"][0]["joints"]), joints)
                errors, _warnings = contract.validate(c)
                self.assertEqual(errors, [])
                defn = contract.definition(obj)
                self.assertEqual(defn["builder"], "recipe")
                self.assertEqual(sorted(defn["recipes"]), sorted(variants))
                self.assertEqual(sorted(defn["finders"]), sorted(variants))
                for vid in variants:
                    self.assertIn(vid, limb.FINDERS)
                    self.assertEqual(vid in tube.SPECS, kind != "spine")

    def test_write_and_read_again(self):
        obj = bpy.data.objects.new("Made", None)
        try:
            c = contract.new_contract("Made", "arm")
            contract.write(obj, c)
            self.assertEqual(contract.read(obj), c)
        finally:
            bpy.data.objects.remove(obj)

    def test_refuse_broken_contract(self):
        obj = bpy.data.objects.new("Broken", None)
        try:
            self.assertIsNone(contract.read(obj))
            with self.assertRaisesRegex(KeyError, "not an armature asset"):
                contract.definition(obj)
            obj[contract.PROP] = "{not json"
            with self.assertRaisesRegex(ValueError, "Broken.*damaged and cannot be read"):
                contract.read(obj)
            obj[contract.PROP] = json.dumps(contract.new_contract())
            obj[contract.PROP_VERSION] = contract.VERSION + 1
            with self.assertRaisesRegex(ValueError, "newer version"):
                contract.read(obj)
            errors, _warnings = contract.validate(contract.new_contract(""))
            self.assertIn("The asset has no name. Give it one in the asset details.", errors)
            self.assertIn("The asset has no joints yet. Click the end of a bone to add one.", errors)
        finally:
            bpy.data.objects.remove(obj)

    def test_object_mode_shelf_leaves_the_assets_out(self):
        for obj in self.objects.values():
            self.assertFalse(offered_in_object_mode(obj), obj.name)
        bfa_rigging.unregister()
        try:
            for obj in self.objects.values():
                self.assertTrue(offered_in_object_mode(obj), obj.name)
        finally:
            bfa_rigging.register()

    def test_library_path_is_refreshed(self):
        libs = bpy.context.preferences.filepaths.asset_libraries
        with tempfile.TemporaryDirectory() as folder:
            library().path = os.path.join(folder, "bfa_rigging")          # the add-on folder of an older install
            bfa_rigging.unregister()
            self.assertIsNotNone(library(), "the entry stays when the add-on is off")
            bfa_rigging.register()
            self.assertEqual(os.path.normcase(os.path.abspath(library().path)), os.path.normcase(shelf.ADDON_DIR))
            self.assertEqual([lib.name for lib in libs].count(shelf.LIB_NAME), 1)

    def test_other_libraries_are_left_alone(self):
        libs = bpy.context.preferences.filepaths.asset_libraries
        ours = library()
        with tempfile.TemporaryDirectory() as folder:
            bfa_rigging.unregister()
            count = len(libs)
            ours.name = "Renamed"
            bfa_rigging.register()
            self.assertEqual(len(libs), count, "a renamed entry is not added a second time")
            bfa_rigging.unregister()
            ours.name = shelf.LIB_NAME
            ours.path = folder          # a library of the artist that has the same name
            bfa_rigging.register()
            try:
                self.assertEqual(os.path.normcase(os.path.abspath(ours.path)), os.path.normcase(folder))
                self.assertEqual(len(libs), count + 1)
            finally:
                libs.remove(libs[-1])
                ours.path = shelf.ADDON_DIR


if __name__ == "__main__":
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(TestContract))
    print("test_contract: %d run, %d failed" % (result.testsRun, len(result.failures) + len(result.errors)))
    sys.exit(not result.wasSuccessful())
