"""Character selection and equipment display."""
import pico2d as p
import settings as s
from characters import CHARACTERS, FRAME_SIZE, REFERENCE_HEIGHT, BODY_ANCHOR


class Inventory:
    def __init__(self):
        self.is_open = False
        self.tab_down = False

    def handle_event(self, event, player, combat=None):
        if event.type == p.SDL_KEYUP and event.key == p.SDLK_TAB:
            self.tab_down = False
            return True
        if event.type == p.SDL_WINDOWEVENT and event.event == p.SDL_WINDOWEVENT_FOCUS_LOST:
            self.tab_down = False
        if event.type == p.SDL_KEYDOWN and event.key == p.SDLK_TAB:
            if not self.tab_down:
                self.tab_down = True
                self.is_open = not self.is_open
                player.keys.clear()
                player.jump_requested = player.dash_requested = False
                player.fast_fall_requested = False
                player.down_tap_timer = 0.0
            return True
        if self.is_open:
            selection = None
            if event.type == p.SDL_KEYDOWN and not getattr(event, 'repeat', False):
                selection = {p.SDLK_1 + index: index for index in range(len(CHARACTERS))}.get(event.key)
            if event.type == p.SDL_MOUSEBUTTONDOWN and event.button == p.SDL_BUTTON_LEFT:
                y = s.HEIGHT - 1 - event.y
                for index in range(len(CHARACTERS)):
                    if 810 <= event.x <= 1170 and 430-index*54 <= y <= 482-index*54:
                        selection = index
            if selection is not None and combat is not None:
                combat.equip_character(CHARACTERS[selection])
            if event.type == p.SDL_KEYDOWN and event.key == p.SDLK_ESCAPE:
                self.is_open = False
            return True
        return False

    def draw(self, player, combat, font):
        if not self.is_open:
            font.draw(1030, 27, '[TAB] Inventory', (230, 230, 230))
            return
        def box(x1, y1, x2, y2, color):
            p.draw_rectangle(x1, y1, x2, y2, *color, filled=True)
        def text(x, y, value, color=(220, 226, 235)):
            font.draw(x, y, value, color)

        box(65, 75, 1215, 650, (20, 26, 36))
        p.draw_rectangle(65, 75, 1215, 650, 126, 146, 165)
        text(90, 618, 'VESSEL / INVENTORY', (235, 203, 133))
        text(875, 618, 'TAB / ESC : Close')
        text(90, 584, 'Game paused - click a character or press 1 / 2 / 3 / 4 / 5 / 6', (149, 163, 182))
        for left, right in ((90, 360), (380, 770), (790, 1190)):
            box(left, 145, right, 555, (30, 39, 52))
        text(110, 526, 'CHARACTER')
        height = 240
        frame = player.character.idle_frame
        # The idle body is 128 pixels tall inside a padded 512-pixel cell.
        scale = height / REFERENCE_HEIGHT
        size = FRAME_SIZE * scale
        center_y = 245 + (FRAME_SIZE / 2 - BODY_ANCHOR[1]) * scale
        player.images['idle'].clip_composite_draw(*frame, 0, '', 225, center_y, size, size)
        text(110, 205, 'Current appearance')
        text(400, 526, 'EQUIPPED')
        text(400, 482, 'ARMOR', (235, 203, 133))
        text(400, 450, f'{player.character.name}   HP {combat.hp}/{combat.max_hp}')
        text(400, 418, f'Move speed {player.character.speed:g} px/s', (149, 163, 182))
        text(400, 368, 'WEAPON', (235, 203, 133))
        weapon = combat.weapon
        text(400, 336, weapon.name)
        text(400, 304, f'Attack {weapon.damage}   Defense {weapon.defense}')
        text(400, 272, f'Speed  {weapon.attacks_per_second:g} attacks/s')
        text(400, 240, f'Range  {weapon.reach:g} px')
        text(400, 186, 'I / J / K : Not available', (149, 163, 182))
        text(810, 526, 'STORAGE')
        text(810, 491, 'SELECT CHARACTER', (149, 163, 182))
        for index, character in enumerate(CHARACTERS):
            y = 430 - index * 54
            selected = character == player.character
            box(810, y, 1170, y + 52, (57, 67, 78) if selected else (21, 29, 40))
            text(825, y + 32, f'{index+1}  {character.name}' + ('  [ON]' if selected else ''))
            text(825, y + 11, f'HP {character.max_hp} / Speed {character.speed:g}')
        text(90, 109, 'Switching never heals. Current HP is capped at the new maximum.', (149, 163, 182))
