"""Import alias ``heartwise.*`` -> ``heartguard.*`` (P17, T-17.3).

Models saved before the rename were pickled with ``heartwise`` module paths;
this lets ``joblib.load`` find those classes under their new package.
shortcut: alias kept forever; drop it once every saved model has been retrained.
"""

from __future__ import annotations

import importlib
import importlib.abc
import importlib.machinery
import importlib.util
import sys
from types import ModuleType

OLD, NEW = "heartwise", "heartguard"


class _OldNameFinder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(
        self, fullname: str, path: object = None, target: object = None
    ) -> importlib.machinery.ModuleSpec | None:
        if fullname == OLD or fullname.startswith(OLD + "."):
            return importlib.util.spec_from_loader(fullname, self, is_package=True)
        return None

    def create_module(self, spec: importlib.machinery.ModuleSpec) -> ModuleType | None:
        return None

    def exec_module(self, module: ModuleType) -> None:
        # The import system returns whatever sits in sys.modules, so the old name
        # becomes the very same module object as the new one.
        sys.modules[module.__name__] = importlib.import_module(NEW + module.__name__[len(OLD) :])


def install() -> None:
    if not any(isinstance(finder, _OldNameFinder) for finder in sys.meta_path):
        sys.meta_path.insert(0, _OldNameFinder())
