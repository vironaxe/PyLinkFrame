import io
from typing import Tuple

from PIL import Image


def encode_jpeg(
    image: Image.Image,
    quality: int = 60,
) -> bytes:
    """
    Encode a PIL image as JPEG bytes.
    """
    buffer = io.BytesIO()

    image.save(
        buffer,
        format="JPEG",
        quality=quality,
        optimize=False,
    )

    return buffer.getvalue()


def decode_jpeg(image_bytes: bytes) -> Image.Image:
    """
    Decode JPEG bytes into a PIL image.
    """
    buffer = io.BytesIO(image_bytes)
    image = Image.open(buffer)
    return image.convert("RGB")


def resize_to_fit(
    image: Image.Image,
    max_width: int,
    max_height: int,
) -> Tuple[Image.Image, float]:
    """
    Resize an image to fit within max_width x max_height while preserving aspect ratio.

    Returns:
        resized_image, scale
    """
    width, height = image.size

    if width <= max_width and height <= max_height:
        return image, 1.0

    scale = min(max_width / width, max_height / height)

    new_width = max(1, int(width * scale))
    new_height = max(1, int(height * scale))

    resized = image.resize((new_width, new_height), Image.Resampling.BILINEAR)
    return resized, scale