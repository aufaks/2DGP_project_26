import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from item_slot_ui import ItemSlotUI
from item_system import ItemSystem, StageItem


class ItemSystemTests(unittest.TestCase):
    def setUp(self):
        self.actor = SimpleNamespace(x=100, y=50,
                                     get_collision_box=lambda: (82, 50, 118, 110))
        self.image = SimpleNamespace(w=40, h=20, draw=Mock(), clip_composite_draw=Mock())
        self.item = StageItem('key', (120, 50, 140, 70), self.image)
        self.items = ItemSystem([self.item])

    def test_single_slot_drop_and_restore(self):
        initial = self.items.snapshot()
        self.assertTrue(self.items.pickup(self.actor))
        self.assertFalse(self.items.pickup(self.actor))
        held = self.items.snapshot()
        self.assertTrue(self.items.drop(self.actor))
        self.assertIsNone(self.items.held)
        self.items.restore(held)
        self.assertIs(self.items.held, self.item)
        self.assertEqual(self.items.items, [])
        self.items.restore(initial)
        self.assertIsNone(self.items.held)
        self.assertEqual(self.item.rect, (120, 50, 140, 70))

    def test_passive_and_usable_items(self):
        self.items.pickup(self.actor)
        self.assertFalse(self.items.use(self.actor, object()))
        self.item.use = Mock(return_value=True)
        self.assertTrue(self.items.use(self.actor, object()))

    def test_slot_draws_item_only_when_held(self):
        ui = ItemSlotUI.__new__(ItemSlotUI)
        ui.panel, ui.base = Mock(), Mock()
        ui.draw(None)
        self.image.clip_composite_draw.assert_not_called()
        ui.draw(self.item)
        args = self.image.clip_composite_draw.call_args.args
        self.assertEqual(args[:8], (0, 0, 40, 20, 0.0, '', 1218, 66))
        self.assertAlmostEqual((args[8] ** 2 + args[9] ** 2) ** .5, 68)

    def test_slot_uses_item_icon_crop_and_angle(self):
        ui = ItemSlotUI.__new__(ItemSlotUI)
        ui.panel, ui.base = Mock(), Mock()
        self.item.icon_clip = (10, 5, 20, 10)
        self.item.icon_angle = -.65
        ui.draw(self.item)
        args = self.image.clip_composite_draw.call_args.args
        self.assertEqual(args[:5], (10, 5, 20, 10, -.65))
