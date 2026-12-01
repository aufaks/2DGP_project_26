from pathlib import Path
import math

from asset_cache import load_image


class ItemSlotUI:
    """The inventory uses the same panel and empty circle as the echo slot."""

    def __init__(self):
        root = Path(__file__).resolve().parent / 'sprite'
        self.panel = load_image(str(root / 'echo_slot_panel.png'))
        self.base = load_image(str(root / 'echo_slot_base.png'))

    def draw(self, item):
        x, y = 1218, 66
        self.panel.draw(x, 64, 108, 106)
        self.base.draw(x, y, 78, 78)
        if item is not None:
            image = item.image
            clip = getattr(item, 'icon_clip', None) or (0, 0, image.w, image.h)
            _, _, width, height = clip
            # Fit the actual illustration, including when it is rotated,
            # inside the circle instead of fitting transparent canvas padding.
            scale = 68 / math.hypot(width, height)
            image.clip_composite_draw(*clip, getattr(item, 'icon_angle', 0.0), '',
                                      x, y, width * scale, height * scale)
