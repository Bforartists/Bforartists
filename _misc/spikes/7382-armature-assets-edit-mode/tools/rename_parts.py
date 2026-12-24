# SPDX-License-Identifier: GPL-2.0-or-later
"""One-off (#7382): the user-visible "part" wording becomes "armature asset" / "asset". Exact substrings only; data keys and identifiers stay."""
import os
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bfa_rigging")
MAP = {
    "adjust.py": [("the part as it was built", "the asset as it was built"), ("part collection", "bone collection of the asset"),
                  ("this armature holds no part of the kit that can be adjusted", "this armature holds no armature asset of the kit that can be adjusted"), ("'%d parts'", "'%d assets'"), ('"%d parts"', '"%d assets"')],
    "adjust_ui.py": [("Build the part from the handles (a new part), or apply the moved handles to the rig (rebuilds the parts whose handles changed)",
                      "Build the armature asset from the handles (a new one), or apply the moved handles to the rig (rebuilds the assets whose handles changed)"),
                     ("Show the handles of one part of the kit rig (the part of the active bone, else the first part) and adjust it",
                      "Show the handles of one armature asset of the kit rig (that of the active bone, else the first) and adjust it"),
                     ("Show the handles of every part of the kit rig at once: a shared socket moves both parts; Apply rebuilds the parts that changed",
                      "Show the handles of every armature asset of the kit rig at once: a shared socket moves both; Apply rebuilds the ones that changed"),
                     ("Adjust the part that was just built", "Adjust the armature asset that was just built"),
                     ("A part made in Asset Edit Mode turns half way round its chain; a shipped part has", "An asset made in Asset Edit Mode turns half way round its chain; a shipped asset has"),
                     ("already rigged by another part of the kit", "already rigged by another armature asset of the kit")],
    "build.py": [("missing landmark %s for part %s", "missing landmark %s for asset %s")],
    "contract.py": [("any part that accepts it", "any asset that accepts it"), ('name="Part"', 'name="Asset"'), ('else "Part"', 'else "Asset"'), ('.get(kind, "Part")', '.get(kind, "Asset")'),
                    ("The part has no name. Give it one in the Part popover.", "The asset has no name. Give it one in the Armature Asset popover."),
                    ("The part has no joints yet.", "The asset has no joints yet."), ("where the part attaches to the rest of the rig", "where the asset attaches to the rest of the rig"),
                    ("Choose which sockets the part plugs into.", "Choose which sockets the asset plugs into."), ("The part has no builder", "The asset has no builder"),
                    ("No bone deforms: the part builds", "No bone deforms: the asset builds"), ("A graph part carries its node tree with it", "A graph asset carries its node tree with it"),
                    ("This graph part builds a whole armature only", "This graph asset builds a whole armature only"), ("this part was made by a newer version", "this asset was made by a newer version"),
                    ("The part has %d joint%s", "The asset has %d joint%s"), ("the part %r is not an armature", "the asset %r is not an armature"),
                    ("the part data on %r is damaged", "the asset data on %r is damaged"), ("the part %r is not in this file any more", "the asset %r is not in this file any more")],
    "drop.py": [("release builds the part there", "release builds the asset there"), ("Remove the part that was built last", "Remove the armature asset that was built last"),
                ("bones of earlier parts now hang from", "bones of earlier assets now hang from"), ("Which variant of the part the drop builds", "Which variant of the asset the drop builds"),
                ("this part's builder is a node graph", "this asset's builder is a node graph"), ("parts built before it are moved", "assets built before it are moved"),
                ("from the part's root", "from the asset's root")],
    "guess.py": [("the part's proportion (no bulge in the window)", "the asset's proportion (no bulge in the window)"), ("the part's default shape, please place it", "the asset's default shape, please place it"),
                 ("the part's own shape at the cursor", "the asset's own shape at the cursor")],
    "limb.py": [("too short for the part (%.0f cm)", "too short for this asset (%.0f cm)"), ("too long for this part (%.0f cm): another part,", "too long for this asset (%.0f cm): another limb,"),
                ("a part of a limb or a head", "a piece of a limb or a head")],
    "partedit.py": [("Rig kit part handles", "Rig kit asset handles"), ("Rig Kit User Parts", "Rig Kit User Assets"), ("No parts library folder is set", "No asset library folder is set"),
                    ("Mark the armature as a part first.", "Save the armature as an armature asset first."), ("The part's name: the asset name in the shelf", "The asset's name in the shelf"),
                    ("The label the part gets in a rig", "The label the asset gets in a rig"), ("What the part is:", "What the asset is:"), ("the part's plug goes into", "the asset's plug goes into"),
                    ("the drop uses to place the part on a mesh", "the drop uses to place the asset on a mesh"), ("Parts library folder", "Asset library folder"),
                    ("writes one .blend per part here", "writes one .blend per asset here"), ("This part is read-only.", "This asset is read-only."),
                    ("This part is built from recipes: it opens read-only.", "This asset is built from recipes: it opens read-only."), ("The part is the root of a character", "The asset is the root of a character")],
    "partedit_ui.py": [("correct them and mark the part", "correct them and save the asset"),
                       ("a part made here, a part from a parts library file, or a part dropped into a rig (a shipped part opens read-only)",
                        "one made here, one from an asset library file, or one dropped into a rig (a shipped asset opens read-only)"),
                       ("Make an armature part from this shipped part", "Make an editable armature from this shipped asset"),
                       ("(Save Armature Asset makes it a part you can drop)", "(Save Armature Asset makes it an asset you can drop)"), ("Check the part, write it on the armature", "Check the asset, write it on the armature"),
                       ("start the drop of this part:", "start the drop of this asset:"), ("from the part (the bone stays)", "from the asset (the bone stays)"),
                       ("where the part attaches to the rest of the rig", "where the asset attaches to the rest of the rig"), ("Write the part to your parts library folder", "Write the asset to your asset library folder"),
                       ('a tab "Rig" with the part operators', 'a tab "Rig" with the armature asset operators'), ("'Part'", "'Asset'"), ('"Part"', '"Asset"'),
                       ("References outside the part", "References outside the asset"), ("Parts library folder", "Asset library folder"), ("writes one .blend per part into this folder", "writes one .blend per asset into this folder"),
                       ("A shipped part: read-only. Duplicate to edit makes an armature part from it.", "A shipped asset: read-only. Duplicate to edit makes an editable armature from it."),
                       ("The file is replaced by this part.", "The file is replaced by this asset."), ("Not editing a part", "Not editing an asset"),
                       ("A part dropped into a rig:", "An asset dropped into a rig:"), ("A copy of the shipped part %s as an armature part:", "A copy of the shipped asset %s as an armature:"),
                       ("Keep them in the part,", "Keep them in the asset,"), ("This part points outside itself", "This asset points outside itself"), ("Parts library", "Asset library"),
                       ("A copy of the part in %s: Save Armature Asset makes it a part of this file.", "A copy of the asset in %s: Save Armature Asset makes it an asset of this file.")],
    "refit.py": [("point at bones outside this part", "point at bones outside this asset"), ("read bones outside this part", "read bones outside this asset"),
                 ("have a parent outside this part", "have a parent outside this asset"), ("when the part is refitted", "when the asset is refitted"),
                 ("the part's constraints work in world space", "the asset's constraints work in world space"), ("is not in the part's armature", "is not in the asset's armature")],
    "shelf.py": [("Rig Kit Parts", "Rig Kit Assets")],
}
for name, pairs in MAP.items():
    p = os.path.join(root, name)
    s = open(p, encoding="utf-8", newline="").read()
    for a, b in pairs:
        if a not in s:
            print("MISSING", name, a)
        s = s.replace(a, b)
    open(p, "w", encoding="utf-8", newline="").write(s)
