#
#     ▗ ▐▖  ▂▏  ▃▅ ▄▇▛▀▔
#    ▕█▁█▏▟▘▓▌▗▓▀▁ █▙▅▏
#    ▟█▜▓▕█▕█▘▓▘▝▒▏█▒▃▄▖ ▂           ▁  ▂▂▃▅▆▇▛
#    ▟▌▟▌▕█▓▀ ▜▅▆▛ ▀▀▔▔ ▟▓▏  ▅▅   ▄▇█▓▀▐██▛▀▀▔
#    ▔▏▓▘▕▃   ▁▂▂▄▄ ▃  ▗█▛  ▟█▓ ▕██▀▔  ▓█▂▃▖
#   ▗▆▖  ▓█▏▗▇█▒▛▀▔▐█▙ ▟▓▏ ▟█▜█▂▟█▏    ██▀▀▔
#   ███▏▟██▏▟█▒▂▂  ▓██▌█▛▗▆███▒▛▜█▄▂▂▃▃█▙▄▄▄▄▏
#  ▗██▒▓███▏██▓▛▘ ▕█████▌▐█▀▔▐█▙ ▀▜▓▛▀▔▀▀▀▀▔▔
#  ▟█▘██▛▓█▏█▙▂▂▃▃▕██░██▏▝▘  ▕██
#  █▌ ▝▘ ██▏▜▛▛▀▀▔ ▔▔ ▐█▏
#  ▝▏    ▜█▖
#        ▝█▏
#
# Extension Common: Shared runtime code for Huge Menace's Blender extensions
# Copyright (C) 2026 Tristan S. & Ian J. (Huge Menace)
# ~~~


import os
import bpy
import shutil
import tempfile
import numpy as np

from typing import Any
from bpy.types import Image
from numpy.typing import NDArray


# Blender stores every image's pixels as RGBA, whatever its file format.
PIXEL_CHANNELS = 4

DATA_COLORSPACE = "Non-Color"

# A generated image has to be saved in a file format before it can be packed.
PACKED_FORMAT = "PNG"


def image_size(image: Image) -> tuple[int, int]:
    width, height = image.size[0], image.size[1]

    return int(width), int(height)


def read_pixels(image: Image) -> NDArray[np.float32]:
    width, height = image_size(image)
    pixels = np.empty(width * height * PIXEL_CHANNELS, dtype=np.float32)
    _pixels(image).foreach_get(pixels)

    return pixels


# Alpha is cleared too, so pixels that are not written later can be told apart from pixels written as black.
def clear_pixels(image: Image) -> None:
    width, height = image_size(image)
    _pixels(image).foreach_set(np.zeros(width * height * PIXEL_CHANNELS, dtype=np.float32))


# A data image holds one value per pixel. The value is stored in red, green and
# blue, so the Image Editor shows it as grey. The image has a fake user, because
# nothing else in the file uses it and Blender does not save an image with no users.
def create_data_image(name: str, width: int, height: int, value: float) -> Image:
    image = bpy.data.images.new(name, width, height, alpha=False, float_buffer=False, is_data=True)

    # If the colour space of a generated image is set after its pixels are written, Blender
    # regenerates the pixels and the values are lost. So the colour space is set first, and only once.
    colorspace: Any = image.colorspace_settings
    colorspace.name = DATA_COLORSPACE
    image.use_fake_user = True

    write_data_values(image, np.full(width * height, value, dtype=np.float32))

    return image


def read_data_values(image: Image) -> NDArray[np.float32]:
    return np.ascontiguousarray(read_pixels(image).reshape(-1, PIXEL_CHANNELS)[:, 0])


def write_data_values(image: Image, values: NDArray[np.float32]) -> None:
    pixels = np.ones((values.size, PIXEL_CHANNELS), dtype=np.float32)
    pixels[:, 0:3] = values.reshape(-1, 1)

    # Blender stores pixels with premultiplied alpha. If alpha is 0, the
    # pixels read as black when the file is reopened, so alpha is set to 1.
    _pixels(image).foreach_set(pixels.ravel())
    image.update()
    keep_image(image)


# If a generated image is not packed, Blender generates it again when the file is reopened, and anything painted on
# it is lost. Only an image that has been saved to a file can be packed. So a generated image is saved to a
# temporary folder and packed, and its path is set to where an unpack would write it. Any other image is only
# written if it has unsaved changes: a packed image is packed again, and an image from a file is saved to that file.
def keep_image(image: Image) -> None:
    if image.source == "GENERATED":
        directory = tempfile.mkdtemp()

        try:
            image.filepath_raw = os.path.join(directory, f"{image.name}.{PACKED_FORMAT.lower()}")
            image.file_format = PACKED_FORMAT
            image.save()
            image.pack()
        finally:
            shutil.rmtree(directory, ignore_errors=True)

        image.filepath_raw = f"//{image.name}.{PACKED_FORMAT.lower()}"

        return

    if not image.is_dirty:
        return

    if image.packed_file is not None:
        image.pack()
    else:
        image.save()


# Generated and packed images are stored in the .blend file. Any other image is read from a file on disk.
def is_in_blend_file(image: Image) -> bool:
    return image.source == "GENERATED" or image.packed_file is not None


# `fake-bpy-module` types `Image.pixels` as one float. It is an array of floats, with `foreach_get` and `foreach_set`.
def _pixels(image: Image) -> Any:
    return image.pixels
