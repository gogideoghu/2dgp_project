"""Display-only inventory. No equipment mutation or item selection."""
import pico2d as p
import settings as s


class Inventory:
    def __init__(self):
        self.is_open = False
        self.tab_down = False

    def handle_event(self, event, player):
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
            return True
        if self.is_open:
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
        text(90, 584, 'Game paused - equipment preview only', (149, 163, 182))
        for left, right in ((90, 360), (380, 770), (790, 1190)):
            box(left, 145, right, 555, (30, 39, 52))
        text(110, 526, 'CHARACTER')
        height = 240
        width = height * s.PLAYER_FRAME[2] / s.PLAYER_FRAME[3]
        player.image.clip_composite_draw(*s.PLAYER_FRAME, 0, '', 225, 365, width, height)
        text(110, 205, 'Current appearance')
        text(400, 526, 'EQUIPPED')
        text(400, 482, 'ARMOR', (235, 203, 133))
        text(400, 450, 'Not equipped')
        text(400, 418, 'Armor system coming later', (149, 163, 182))
        text(400, 368, 'WEAPON', (235, 203, 133))
        weapon = combat.weapon
        text(400, 336, weapon.name)
        text(400, 304, f'Attack {weapon.damage}   Defense {weapon.defense}')
        text(400, 272, f'Speed  {weapon.attacks_per_second:g} attacks/s')
        text(400, 240, f'Range  {weapon.reach:g} px')
        text(400, 186, 'I / J / K : Not available', (149, 163, 182))
        text(810, 526, 'STORAGE')
        text(810, 491, 'No inventory items yet', (149, 163, 182))
        for row in range(3):
            for col in range(4):
                x, y = 810 + col * 91, 380 - row * 91
                box(x, y, x + 76, y + 76, (21, 29, 40))
                p.draw_rectangle(x, y, x + 76, y + 76, 65, 82, 101)
        text(90, 109, 'Item selection and equipment changes are not implemented.', (149, 163, 182))
