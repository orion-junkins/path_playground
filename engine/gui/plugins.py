"""Find the panels and modes, so that adding a file is enough to add one."""

import importlib
import pkgutil


def find(package, class_name):
    """The class with this name from every file in a package, as {title: class}.

    Sorted by the optional `order` of the class, then by title.
    """
    found = []
    for module in pkgutil.iter_modules(importlib.import_module(package).__path__):
        if not module.name.startswith("_"):
            kind = getattr(importlib.import_module(f"{package}.{module.name}"), class_name)
            found.append(kind)
    found.sort(key=lambda kind: (getattr(kind, "order", 100), kind.title))
    return {kind.title: kind for kind in found}
