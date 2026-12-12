"""Campaign selection and input routing."""
import pico2d as p

import settings as s
import ui_art as art
from controls import handle_character_event, menu_key
from levels.campaign import CampaignLevel
from levels.drydock_art import DrydockArt
from levels.sandbox import SandboxLevel
from levels.tutorial import TutorialLevel


def legacy_campaign(play_sound=None):
    from levels.legacy_v2 import Campaign
    return Campaign(play_sound=play_sound)


CHOICES = (('본편 · 7번 건선거', CampaignLevel), ('기본 테스트맵', SandboxLevel),
           ('튜토리얼 레벨', TutorialLevel), ('VESSEL 월드 V2', legacy_campaign))


def button_bounds(index):
    top = 515 - index * 98
    return 650, top - 76, 1170, top


class Game:
    def __init__(self, play_sound=None):
        self.play_sound = play_sound
        self.cursor = 0
        self.menu_art = DrydockArt()
        self.confirm_new = False
        self.save_error = False
        self.level = None
        self.factory = None

    def start(self, factory):
        if isinstance(self.level, CampaignLevel):
            self.level.close()
        self.factory = factory
        self.level = factory(play_sound=self.play_sound)
        if isinstance(self.level, CampaignLevel):
            self.level.world.art.images.update(self.menu_art.images)
        self.menu_art.images.clear()
        self.menu_art.used.clear()

    def event(self, event):
        if event.type == p.SDL_QUIT:
            self.menu_art.images.clear()
            if isinstance(self.level, CampaignLevel):
                self.level.close()
            return False
        key = event.key if event.type == p.SDL_KEYDOWN and not getattr(event, 'repeat', False) else None
        level = self.level
        if level is None:
            return self.menu_event(event, menu_key(key))
        if isinstance(level, CampaignLevel) and level.map_open:
            return level.event(event)
        if level.inventory and level.inventory.handle_event(event, level.player, level.combat):
            return True
        if hasattr(level, 'event') and level.event(event):
            return True
        if key == p.SDLK_ESCAPE:
            if isinstance(level, CampaignLevel):
                level.close()
            self.level = self.factory = None
        elif key == p.SDLK_r:
            retry = getattr(level, 'retry_position', None)
            self.start(self.factory)
            if retry:
                self.level.place(retry)
        elif not level.complete:
            handle_character_event(event, level.player, level.combat)
        return True

    def menu_event(self, event, key):
        from levels.campaign import SAVE
        if self.confirm_new:
            if key == p.SDLK_ESCAPE:
                self.confirm_new = False
            elif key in (p.SDLK_RETURN, p.SDLK_KP_ENTER):
                self.confirm_new = False
                try:
                    if SAVE.exists():
                        from datetime import datetime
                        stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
                        SAVE.rename(SAVE.with_name(f'campaign-v4-{stamp}.bak'))
                    self.start(CampaignLevel)
                except OSError:
                    self.save_error = True
            return True
        if key == p.SDLK_n and self.cursor == 0 and SAVE.exists():
            self.save_error = False
            self.confirm_new = True
            return True
        if key == p.SDLK_ESCAPE:
            self.menu_art.images.clear()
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
            if level.inventory and level.inventory.is_open and not getattr(level, 'map_open', False):
                level.inventory.draw(level.player, level.combat, font)
            return
        p.clear_canvas()
        backdrop = self.menu_art.texture('deck')
        p.SDL_SetTextureColorMod(backdrop.texture, *s.BACKGROUND_TINT)
        backdrop.draw(s.WIDTH/2, s.HEIGHT/2, s.WIDTH, s.HEIGHT)
        p.draw_rectangle(0, 0, s.WIDTH, s.HEIGHT, 8, 15, 20, 118, filled=True)
        heading_font.draw(83, 425, 'VESSEL', art.IVORY)
        art.divider(85, 515, 370)
        font.draw(87, 326, '7번 건선거', art.BRASS)
        self.menu_art.sprite('bonus', 300, 370, 32)
        from levels.campaign import SAVE
        for index, (label, factory) in enumerate(CHOICES):
            left, bottom, right, top = button_bounds(index)
            art.panel(left, bottom, right, top, 'selected' if index == self.cursor else 'iron')
            if factory is CampaignLevel:
                label += '    이어하기' if SAVE.exists() else '    새 게임'
            icon = ('grapple', 'swap', 'parry', 'book')[index]
            self.menu_art.sprite(icon, left+48, (bottom+top)/2, 35, 36)
            font.draw(left+88, (bottom+top)/2, label, art.IVORY)
        if self.confirm_new:
            art.panel(208, 268, 1072, 452, 'selected')
            font.draw(265, 399, '기존 진행을 백업하고 새 게임을 시작할까요?', art.IVORY)
            font.draw(265, 325, 'Enter   백업 후 시작         Esc   취소', art.BRASS)
        elif self.save_error:
            font.draw(87, 262, '저장 파일 백업 실패', art.BRASS)
        elif self.cursor == 0 and SAVE.exists():
            font.draw(87, 262, 'N    진행 기록을 백업하고 새 게임', art.IVORY)
        font.draw(86, 65, 'W / S · ↑ / ↓   선택      Enter   시작      Esc   종료', art.MUTED)
