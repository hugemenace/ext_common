#  ██████╗ ██████╗ ███╗   ███╗███╗   ███╗ ██████╗ ███╗   ██╗
# ██╔════╝██╔═══██╗████╗ ████║████╗ ████║██╔═══██╗████╗  ██║
# ██║     ██║   ██║██╔████╔██║██╔████╔██║██║   ██║██╔██╗ ██║
# ██║     ██║   ██║██║╚██╔╝██║██║╚██╔╝██║██║   ██║██║╚██╗██║
# ╚██████╗╚██████╔╝██║ ╚═╝ ██║██║ ╚═╝ ██║╚██████╔╝██║ ╚████║
#  ╚═════╝ ╚═════╝ ╚═╝     ╚═╝╚═╝     ╚═╝ ╚═════╝ ╚═╝  ╚═══╝
# Extension Common: Shared runtime code for Huge Menace's Blender extensions
# Copyright (C) 2026 Tristan S. & Ian J. (Huge Menace)
# ~~~


from types import ModuleType

from . import modules
from .common import registration
from .common.host import Host, Metadata


METADATA: Metadata = {
    "version": (1, 0, 0),
    "hash": None,
    "rev": None,
}

HOST = Host(name="Common Probe", metadata=METADATA, support_url="https://example.com/support")


def _groups() -> list[ModuleType]:
    return registration.discover_groups(modules.__path__, modules.__name__)


def register() -> None:
    registration.register_groups(_groups())


def unregister() -> None:
    registration.unregister_groups(_groups())
