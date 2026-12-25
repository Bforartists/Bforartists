# Weights Test (issue #7356): a sidebar tab to try the researched automatic weighting methods by hand.
# A test package, not an add-on to ship. Must never: save a file, save preferences, write outside its own
# folder, or load character files in a way that runs their scripts.
import sys

sys.dont_write_bytecode = True      # the method folders are read only for this package

from . import cases, compare, controls, posing, ui, view, weigh

_MODULES = (weigh, compare, posing, view, controls, cases, ui)


def register():
    for module in _MODULES:
        module.register()


def unregister():
    for module in reversed(_MODULES):
        module.unregister()
