"""The case names, read from benchlib/cases.py without Blender (issue #7356). Read only."""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))


def all_cases():
    """The case names, read from benchlib/cases.py without importing Blender modules."""
    text = open(os.path.join(HERE, "benchlib", "cases.py")).read()
    bases = re.findall(r'"(\w+)"', text[text.index("BASES = ["):text.index("# name ->")])
    block = text[text.index("CASES.update({"):text.index("class Piece")]
    far = ["%s_%s" % (who, tag) for who in ("biped_light", "body_male", "hand") for tag in ("far8", "far100")]
    extra = ["hand_nudged", "biped_light_nudged", "hand_turned", "hand_closed", "female_legs_touch", "heavy_arm_touch"]
    extra += ["%s_%s" % (who, tag) for who in ("head", "hand") for tag in ("off0p5", "off2", "off5")]
    extra += ["female_turn%d_%s" % (deg, tag) for deg in (7, 30) for tag in ("up", "tilt")]
    extra += ["male_objscale", "heavy_flipped", "dog_groups_other", "female_groups_stale"]
    # Without Blender the names cannot be imported: this list and benchlib/cases.py must be kept together.
    return bases + re.findall(r'^    "(\w+)": \(', block, re.M) + far + extra
