"""Character selection and equipment display."""
import pico2d as p
import settings as s
from characters import CHARACTERS, FRAME_SIZE, REFERENCE_HEIGHT, BODY_ANCHOR
from controls import clear_input


class Inventory:
    def __init__(self, characters=CHARACTERS):
        self.characters = characters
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
                clear_input(player)
                player.down_tap_timer = 0.0
            return True
        if self.is_open:
            selection = None
            if event.type == p.SDL_KEYDOWN and not getattr(event, 'repeat', False):
                selection = {p.SDLK_1 + index: index for index in range(len(self.characters))}.get(event.key)
            if event.type == p.SDL_MOUSEBUTTONDOWN and event.button == p.SDL_BUTTON_LEFT:
                y = s.HEIGHT - 1 - event.y
                for index in range(len(self.characters)):
                    if 810 <= event.x <= 1170 and 430-index*54 <= y <= 482-index*54:
                        selection = index
            if selection is not None and combat is not None:
                combat.try_equip_character(self.characters[selection])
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
        text(90, 584, f'Game paused - click a character or press 1-{len(self.characters)}', (149, 163, 182))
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
        text(400, 450, f'{player.character.name}   HP {combat.hp:.0f}/{combat.max_hp}   Shield {combat.shield:.0f}/{combat.max_shield}   Stamina {player.stamina}/{player.max_stamina}')
        text(400, 418, f'Move speed {player.character.speed:g} px/s', (149, 163, 182))
        text(400, 368, 'WEAPON', (235, 203, 133))
        weapon = combat.weapon
        text(400, 336, weapon.name)
        text(400, 304, f'Attack {weapon.damage}   Defense {weapon.defense}')
        text(400, 272, f'Speed  {weapon.attacks_per_second:g} attacks/s')
        text(400, 240, f'Range  {weapon.reach:g} px')
        for key, skill, y in zip('IJK', player.character.skills, (210, 186, 162)):
            text(400, y, f'{key}: {skill or "Empty"}', (149, 163, 182))
        text(810, 526, 'STORAGE')
        text(810, 491, 'SELECT CHARACTER', (149, 163, 182))
        for index, character in enumerate(self.characters):
            y = 430 - index * 54
            selected = character == player.character
            box(810, y, 1170, y + 52, (57, 67, 78) if selected else (21, 29, 40))
            text(825, y + 32, f'{index+1}  {character.name}' + ('  [ON]' if selected else ''))
            text(825, y + 11, f'Shield {character.max_shield} / Stamina {character.max_stamina} / Speed {character.speed:g}')
        text(90, 109, 'Switching needs ground + no combat; it keeps HP/shield ratio and refills stamina.', (149, 163, 182))
