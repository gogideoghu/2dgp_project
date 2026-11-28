"""Title, pause, settings and file selection for the playable campaign."""
import json

import pico2d as p

from campaign import Campaign
from campaign_rooms import ROOMS
from controls import clear_input, menu_key
from display import is_fullscreen, set_fullscreen
from save_files import SAVE, SLOT_COUNT, read_save, slot_path, write_json
import settings as s
import ui_art as art
from world import scenery_image


HEADINGS = {'title':'VESSEL', 'pause':'일시정지', 'new':'새 게임', 'save':'게임 저장',
            'load':'불러오기', 'settings':'설정', 'confirm':'확인'}
SLOT_SCREENS = ('new', 'save', 'load')


def button_bounds(index):
    top = 581 - index*76
    return 680, top-63, 1186, top


class CampaignApp:
    def __init__(self, directory=SAVE.parent, preferred_slot=1, play_sound=None, title_font=None):
        self.directory = directory
        self.slot = preferred_slot
        self.play_sound = play_sound
        self.title_font = title_font
        self.options_path = directory/'vessel_settings.json'
        self.options = {'fullscreen':True, 'sound':True}
        try:
            saved = json.loads(self.options_path.read_text(encoding='utf-8'))
            if isinstance(saved, dict):
                self.options.update({k:v for k,v in saved.items() if k in self.options and type(v) is bool})
        except (OSError, ValueError):
            pass
        self.game = None
        self.screen = 'title'
        self.cursor = 0
        self.notice = ''
        self.slots = {}
        self.pending = None

    @property
    def playing(self):
        return self.screen == 'play' and not self.game.map_open and not self.game.inventory.is_open

    def sound(self, cue):
        if self.options['sound'] and self.play_sound:
            self.play_sound(cue)

    def update(self, dt):
        if self.playing:
            try:
                self.game.update(dt)
            except OSError:
                self.open('pause')
                self.notice = '자동 저장에 실패했습니다. 게임 저장에서 다시 시도하세요.'

    def refresh_slots(self):
        self.slots.clear()
        for n in range(1, SLOT_COUNT+1):
            path = slot_path(n, self.directory)
            try:
                data = read_save(path)
                resume = data.get('resume')
                room = resume['room'] if resume else data.get('last', 'start')
                count = sum(state['status']=='complete' for state in data['rooms'].values())
                kind = '수동' if resume else '체크포인트'
                self.slots[n] = f'{ROOMS[room].title}   ·   {count}/{len(ROOMS)}   ·   {kind}'
            except FileNotFoundError:
                self.slots[n] = None
            except (OSError, ValueError):
                self.slots[n] = '읽을 수 없는 파일'

    def open(self, screen, cursor=0):
        self.screen, self.cursor, self.notice = screen, cursor, ''
        if self.game:
            clear_input(self.game.player)
            self.game.inventory.tab_down = False
            self.game.combat.parry_waiting = False
        if screen in SLOT_SCREENS:
            self.refresh_slots()
            self.cursor = self.slot-1
            if screen == 'new' and self.slots[self.slot] is not None:
                self.cursor = next((n-1 for n,entry in self.slots.items() if entry is None), self.cursor)
            elif screen == 'load' and self.slots[self.slot] is None:
                self.cursor = next((n-1 for n,entry in self.slots.items() if entry), self.cursor)

    def back(self):
        if self.screen == 'confirm':
            page, selection, _, _ = self.pending
            self.pending = None
            self.open(page)
            self.cursor = selection
        elif self.screen == 'pause':
            self.open('play')
        elif self.screen != 'title':
            self.open('pause' if self.game else 'title')

    def rows(self):
        if self.screen == 'title':
            return [('new','새 게임'), ('load','불러오기'), ('settings','설정'), ('quit','게임 종료')]
        if self.screen == 'pause':
            return [('play','계속하기'), ('save','게임 저장'), ('load','불러오기'),
                    ('settings','설정'), ('leave','메인 메뉴로')]
        if self.screen == 'settings':
            return [('fullscreen','화면 모드'), ('sound','효과음'), ('back','뒤로')]
        if self.screen == 'confirm':
            return [('back','취소'), ('accept','확인')]
        return [(n,f'슬롯 {n}') for n in self.slots] + [('back','뒤로')]

    def confirm(self, action, prompt):
        self.pending = (self.screen, self.cursor, action, prompt)
        self.open('confirm')

    def run_file_action(self, action, number):
        path = slot_path(number, self.directory)
        try:
            if action == 'load':
                if not path.is_file():
                    raise FileNotFoundError(path)
                game = Campaign(path, self.title_font, self.sound)
            elif action == 'new':
                game = Campaign(None, self.title_font, self.sound)
                game.save_to(path)
            else:
                game = self.game
                game.save_to(path)
        except (OSError, ValueError):
            self.open(action)
            self.cursor = number-1
            self.notice = '파일을 읽을 수 없습니다.' if action == 'load' else '저장하지 못했습니다. 다시 시도하세요.'
            return
        self.slot, self.game = number, game
        self.open('pause' if action == 'save' else 'play')
        if action == 'save':
            self.notice = f'슬롯 {number}에 저장했습니다.'

    def change_option(self, key):
        if key == 'fullscreen':
            enabled = not is_fullscreen()
            if not set_fullscreen(enabled):
                self.notice = '화면 모드를 변경할 수 없습니다.'
                return
            self.options[key] = enabled
        else:
            self.options[key] = not self.options[key]
        try:
            write_json(self.options_path, self.options)
            self.notice = ''
        except OSError:
            self.notice = '이번 실행에 적용했습니다. 설정 파일을 저장할 수 없습니다.'

    def activate(self):
        action = self.rows()[self.cursor][0]
        if isinstance(action, int):
            number = action
            occupied = slot_path(number, self.directory).exists()
            if self.screen == 'load' and not occupied:
                self.notice = '비어 있는 슬롯입니다.'
            elif self.screen == 'load' and self.game:
                self.confirm(('load',number), f'현재 플레이를 닫고 슬롯 {number}을 불러올까요?')
            elif occupied and (self.screen == 'new' or (self.screen == 'save' and number != self.slot)):
                self.confirm((self.screen,number), f'슬롯 {number}의 기존 저장을 덮어쓸까요?')
            else:
                self.run_file_action(self.screen, number)
        elif action == 'accept':
            _, _, (operation, number), _ = self.pending
            self.pending = None
            if operation == 'leave':
                self.game = None
                self.open('title')
            else:
                self.run_file_action(operation, number)
        elif action == 'leave':
            self.confirm(('leave',None), '저장하지 않은 진행을 닫고 메인 메뉴로 갈까요?')
        elif action in ('fullscreen','sound'):
            self.change_option(action)
        elif action == 'back':
            self.back()
        elif action == 'quit':
            return False
        elif action == 'save' and self.game.combat.hp <= 0:
            self.notice = '부활한 뒤 저장할 수 있습니다.'
        else:
            self.open(action)
        return True

    def event(self, event):
        if event.type == p.SDL_QUIT:
            return False
        key = event.key if event.type == p.SDL_KEYDOWN and not getattr(event, 'repeat', False) else None
        if self.screen == 'play':
            if key == p.SDLK_ESCAPE and self.playing:
                self.open('pause')
                return True
            return self.game.event(event)
        key = menu_key(key)
        if key == p.SDLK_ESCAPE:
            self.back()
        elif key in (p.SDLK_UP, p.SDLK_DOWN):
            self.cursor = (self.cursor + (1 if key == p.SDLK_DOWN else -1)) % len(self.rows())
        elif key in (p.SDLK_RETURN, p.SDLK_KP_ENTER, p.SDLK_SPACE):
            return self.activate()
        elif event.type in (p.SDL_MOUSEBUTTONDOWN, p.SDL_MOUSEMOTION):
            x,y = event.x,s.HEIGHT-1-event.y
            for i in range(len(self.rows())):
                l,b,r,t = button_bounds(i)
                if l <= x <= r and b <= y <= t:
                    self.cursor = i
                    if event.type == p.SDL_MOUSEBUTTONDOWN and event.button == p.SDL_BUTTON_LEFT:
                        return self.activate()
                    break
        return True

    def draw(self, font, heading_font):
        if self.screen == 'play':
            self.game.draw(font)
            return
        p.clear_canvas()
        if self.game:
            self.game.draw(font)
        else:
            scenery_image('vessel_vaults.png').draw(s.WIDTH/2,s.HEIGHT/2,s.WIDTH,s.HEIGHT)
        p.draw_rectangle(0,0,s.WIDTH,s.HEIGHT,8,15,20,185 if self.game else 118,filled=True)
        brand = self.screen == 'title'
        heading_font.draw(82,430,HEADINGS[self.screen],art.IVORY)
        art.divider(85,558,375)
        if self.screen == 'confirm':
            subtitle = self.pending[3]
        elif self.screen in SLOT_SCREENS:
            subtitle = {'new':'새 탐험을 시작할 슬롯을 선택하세요.',
                        'save':'현재 탐험을 저장할 슬롯을 선택하세요.',
                        'load':'이어갈 탐험 기록을 선택하세요.'}[self.screen]
        elif self.screen == 'settings':
            subtitle = '화면과 소리'
        elif self.game:
            subtitle = f'슬롯 {self.slot}   ·   {ROOMS[self.game.room_id].title}'
        else:
            subtitle = '메인 메뉴'
        font.draw(87,337,subtitle,art.BRASS)
        for i,(action,label) in enumerate(self.rows()):
            l,b,r,t = button_bounds(i)
            selected = i == self.cursor
            art.panel(l,b,r,t,'selected' if selected else 'iron')
            detail = None
            if isinstance(action, int):
                detail = self.slots[action] or '빈 슬롯'
            elif action == 'fullscreen':
                detail = '전체 화면' if is_fullscreen() else '창 모드'
            elif action == 'sound':
                detail = '켜짐' if self.options['sound'] else '꺼짐'
            text_font = self.title_font or font
            text_font.draw(l+25,(b+t)/2,label,art.IVORY)
            if detail:
                font.draw(l+150,(b+t)/2,detail,art.CRYSTAL if selected else art.MUTED)
        if self.notice:
            font.draw(87,276,self.notice,art.IVORY)
        font.draw(86,64,'W / S · ↑ / ↓   선택       Enter   확인' + ('' if brand else '       Esc   뒤로'),art.MUTED)
