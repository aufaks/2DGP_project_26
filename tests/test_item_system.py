import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from item_slot_ui import ItemSlotUI
from item_system import ItemSystem, KeyDoor, StageItem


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

    def test_world_four_restores_two_real_items_to_their_separate_carriers(self):
        self.items.allow_multiple_carriers = True
        other = SimpleNamespace(x=300, y=50, get_collision_box=lambda: (282, 50, 318, 110))
        prism = StageItem('prism', (300, 50, 330, 80), self.image)
        self.items.items.append(prism)
        self.assertTrue(self.items.pickup(self.actor))
        self.assertTrue(self.items.pickup(other))
        saved = self.items.snapshot()
        self.assertIs(self.items.find_source_item('prism'), prism)
        self.items.drop(other)
        self.items.drop(self.actor)
        self.items.restore(saved)
        self.assertEqual(list(self.items.held_items()), [(self.actor, self.item), (other, prism)])
        self.assertFalse(self.items.items)

    def test_passive_and_usable_items(self):
        self.items.pickup(self.actor)
        self.assertFalse(self.items.use(self.actor, object()))
        self.item.use = Mock(return_value=True)
        self.assertTrue(self.items.use(self.actor, object()))

    def test_echo_hologram_is_a_copy_and_expires_with_its_echo(self):
        echo = SimpleNamespace(
            x=200, y=50,
            get_collision_box=lambda: (192, 50, 208, 110),
        )
        hologram = self.items.create_hologram_copy(
            echo, self.item, (78, 184, 255))

        self.assertIsNot(hologram, self.item)
        self.assertIs(self.items.held_for(echo), hologram)
        self.assertIsNone(self.items.held)
        self.assertIn(self.item, self.items.items)
        self.assertEqual(hologram.hologram_color, (78, 184, 255))
        door = KeyDoor((190, 40, 210, 120), 'key', self.image)
        door.update(self.items)
        self.assertTrue(door.opening)

        self.assertTrue(self.items.drop(echo))
        self.assertIn(hologram, self.items.items)
        self.items.remove_echo_items(echo)
        self.assertNotIn(hologram, self.items.items)
        self.assertIn(self.item, self.items.items)

    def test_hologram_draw_tints_and_restores_the_shared_texture(self):
        self.image.texture = object()
        self.item.hologram_color = (78, 184, 255)
        with patch('item_system.SDL_SetTextureColorMod') as set_color, \
                patch('item_system.SDL_SetTextureBlendMode'), \
                patch('item_system.SDL_SetTextureAlphaMod'):
            self.item.draw()

        self.assertEqual(set_color.call_args_list[0].args[1:],
                         (78, 184, 255))
        self.assertEqual(set_color.call_args_list[-1].args[1:],
                         (255, 255, 255))
        self.assertEqual(self.image.draw.call_count, 2)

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
