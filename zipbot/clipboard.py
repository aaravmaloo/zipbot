"""
clipboard.py
Grabs a puzzle screenshot from the system clipboard (e.g. after
Win+Shift+S / Cmd+Shift+Ctrl+4).
"""

import logging
from PIL import Image

log = logging.getLogger("zipbot.clipboard")


def get_clipboard_image():
    """
    Returns a PIL.Image from the clipboard, or raises RuntimeError with a
    clear message if unavailable.
    """
    try:
        from PIL import ImageGrab
    except ImportError as e:
        raise RuntimeError("Pillow's ImageGrab not available on this platform.") from e

    img = ImageGrab.grabclipboard()

    if img is None:
        raise RuntimeError(
            "No image found on the clipboard. Take a screenshot of the "
            "puzzle first (Win+Shift+S on Windows, Cmd+Shift+Ctrl+4 on Mac, "
            "or your Linux screenshot tool set to copy to clipboard)."
        )

    if isinstance(img, list):
        if len(img) == 0:
            raise RuntimeError("Clipboard contained file paths but no readable image.")
        log.info(f"Clipboard held file path(s), loading: {img[0]}")
        return Image.open(img[0]).convert("RGB")

    log.info(f"Grabbed image from clipboard: {img.size}")
    return img.convert("RGB")
