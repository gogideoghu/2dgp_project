"""Two-level selection and input routing for the current session."""
import pico2d as p

import settings as s
import ui_art as art
from controls import handle_character_event, menu_key
from levels.campaign import Campaign
from levels.sandbox import SandboxLevel
from levels.tutorial import TutorialLevel
from world import scenery_image


CHOICES = (('튜토리얼 레벨', TutorialLevel), ('기본 테스트맵', SandboxLevel), ('VESSEL 월드 V2', Campaign))


def button_bounds(index):
    top = 442 - index * 99
    return 650, top - 76, 1170, top


class Game:
    def __init__(self, play_sound=None):
        self.play_sound = play_sound
        self.cursor = 0
        self.level = None
        self.factory = None

    def start(self, factory):
        self.factory = factory
        self.level = factory(play_sound=self.play_sound)

    def event(self, event):
        if event.type == p.SDL_QUIT:
            return False
        key = event.key if event.type == p.SDL_KEYDOWN and not getattr(event, 'repeat', False) else None
        level = self.level
        if level is None:
            return self.menu_event(event, menu_key(key))
        if level.inventory and level.inventory.handle_event(event, level.player, level.combat):
            return True
        if isinstance(level, Campaign) and level.event(event):
            return True
        if key == p.SDLK_ESCAPE:
            self.level = self.factory = None
        elif key == p.SDLK_r:
            self.start(self.factory)
        elif not level.complete:
            handle_character_event(event, level.player, level.combat)
        return True

    def menu_event(self, event, key):
        if key == p.SDLK_ESCAPE:
            return False
        if key in (p.SDLK_UP, p.SDLK_DOWN):
            step = 1 if key == p.SDLK_DOWN else -1
            self.cursor = (self.cursor + step) % len(CHOICES)
        elif key in (p.SDLK_RETURN, p.SDLK_KP_ENTER, p.SDLK_SPACE):
            self.start(CHOICES[self.cursor][1])
        elif event.type in (p.SDL_MOUSEMOTION, p.SDL_MOUSEBUTTONDOWN):
            x, y = event.x, s.HEIGHT - 1 - event.y
            for index, (_, factory) in enumerate(CHOICES):
                left, bottom, right, top = button_bounds(index)
                if left <= x <= right and bottom <= y <= top:
                    self.cursor = index
                    if event.type == p.SDL_MOUSEBUTTONDOWN and event.button == p.SDL_BUTTON_LEFT:
                        self.start(factory)
                    break
        return True

    def update(self, dt):
        level = self.level
        if level and not level.complete and not (level.inventory and level.inventory.is_open):
            level.update(dt)

    def draw(self, font, heading_font):
        if self.level:
            level = self.level
            level.draw(font)
            if level.inventory:
                level.inventory.draw(level.player, level.combat, font)
            return
        p.clear_canvas()
        backdrop = scenery_image('vessel_vaults.png')
        p.SDL_SetTextureColorMod(backdrop.texture, *s.BACKGROUND_TINT)
        backdrop.draw(s.WIDTH/2, s.HEIGHT/2, s.WIDTH, s.HEIGHT)
        p.draw_rectangle(0, 0, s.WIDTH, s.HEIGHT, 8, 15, 20, 118, filled=True)
        heading_font.draw(83, 425, 'VESSEL', art.IVORY)
        art.divider(85, 515, 370)
        font.draw(87, 335, '메인 메뉴', art.BRASS)
        for index, (label, _) in enumerate(CHOICES):
            left, bottom, right, top = button_bounds(index)
            art.panel(left, bottom, right, top, 'selected' if index == self.cursor else 'iron')
            font.draw(left + 35, (bottom + top)/2, label, art.IVORY)
        font.draw(86, 65, 'W / S · ↑ / ↓   선택      Enter   시작      Esc   종료', art.MUTED)
