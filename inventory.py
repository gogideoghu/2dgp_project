"""Character selection and equipment display."""
import pico2d as p
import settings as s
from characters import CHARACTERS, FRAME_SIZE, BODY_ANCHOR
from controls import clear_input, menu_key
import ui_art as art


# Stable display labels for the skill IDs stored by the combat system.
SKILL_NAMES = {
    'blade_wave':'관통 검기', 'rising_slash':'상승 올려베기', 'spinning_advance':'전진 회전베기',
    'chain_rise':'메이스 상승 공격', 'chain_wall':'지면 강타 · 벽 생성', 'chain_dash':'돌진 압박',
    'grapple':'갈고리 사슬', 'wire_spin':'와이어 스핀', 'piercing_dash':'관통 돌진',
    'gauntlet_grab':'적 붙잡기', 'gauntlet_knee':'대시 니킥', 'gauntlet_heavy':'강타',
    'charge_orb':'전기 구체', 'lightning_run':'번개 질주', 'overload':'전력 폭주',
    'shadow_cloak':'그림자 은신', 'shadow_step':'섀도우 스텝', 'execution_cut':'처형 베기',
}


def row_bounds(index):
    bottom = 430-index*54
    return 810,bottom,1170,bottom+52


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
                key = menu_key(event.key)
                if key in (p.SDLK_UP, p.SDLK_DOWN):
                    if len(self.characters) > 1:
                        current = self.characters.index(player.character)
                        step = 1 if key == p.SDLK_DOWN else -1
                        selection = (current + step) % len(self.characters)
                else:
                    number = event.key - p.SDLK_1
                    if 0 <= number < len(self.characters):
                        selection = number
            if event.type == p.SDL_MOUSEBUTTONDOWN and event.button == p.SDL_BUTTON_LEFT:
                y = s.HEIGHT - 1 - event.y
                for index in range(len(self.characters)):
                    l,b,r,t = row_bounds(index)
                    if l <= event.x <= r and b <= y <= t:
                        selection = index
            if selection is not None and combat is not None:
                combat.try_equip_character(self.characters[selection])
            if event.type == p.SDL_KEYDOWN and event.key == p.SDLK_ESCAPE:
                self.is_open = False
            return True
        return False

    def draw(self, player, combat, font, title_font=None):
        if not self.is_open:
            art.panel(1042,10,1267,46)
            font.draw(1070,28,'Tab    캐릭터 교체',art.IVORY)
            return

        title = title_font or font
        art.texture('armory').draw(s.WIDTH/2,s.HEIGHT/2,s.WIDTH,s.HEIGHT)
        character = player.character
        _,frame,reference = character.sprite('idle')
        _,_,width,height = character.content_bounds(frame)
        scale = min(307/reference,350/width,354/height)
        size = FRAME_SIZE*scale
        center_y = 199+(FRAME_SIZE/2-BODY_ANCHOR[1])*scale
        player.images['idle'].clip_composite_draw(*frame,0,'',238,center_y,size,size)
        art.panel(75,60,384,120,'hud')
        title.draw(102,90,character.name.upper(),art.IVORY)
        font.draw(296,89,'장착 중',art.CRYSTAL)

        title.draw(454,625,'캐릭터 교체',art.IVORY)
        font.draw(1020,625,'Tab / Esc    닫기',art.MUTED)
        art.divider(441,1180,582)
        font.draw(454,536,'장착 능력치',art.BRASS)
        rows = (('체력',f'{combat.hp:.0f} / {combat.max_hp}'),
                ('실드',f'{combat.shield:.0f} / {combat.max_shield}'),
                ('스태미나',f'{player.stamina} / {player.max_stamina}'),
                ('이동 속도',f'{character.speed:g}'))
        for i,(label,value) in enumerate(rows):
            y = 489-i*34
            font.draw(454,y,label,art.MUTED)
            font.draw(650,y,value,art.IVORY)
        art.divider(449,766,353)
        font.draw(454,320,'전투 스킬',art.BRASS)
        for i,(key,skill) in enumerate(zip('IJK',character.skills)):
            y = 272-i*43
            art.panel(453,y-16,495,y+16)
            font.draw(470,y,key,art.BRASS)
            font.draw(510,y,SKILL_NAMES.get(skill,skill or '미등록'),art.IVORY)

        font.draw(815,536,f'보유 캐릭터    {len(self.characters)} / {len(CHARACTERS)}',art.BRASS)
        locked = [c for c in CHARACTERS if c not in self.characters]
        for i,c in enumerate((*self.characters,*locked)):
            l,b,r,t = row_bounds(i)
            active = c == character
            available = i < len(self.characters)
            art.panel(l,b,r,t,'selected' if active else 'iron')
            if available:
                art.portrait(CHARACTERS.index(c),l+40,b+26,43)
            font.draw(l+80,b+26,c.name.upper(),art.IVORY if available else art.MUTED)
            tag = '장착' if active else str(i+1) if available else '미해금'
            font.draw(r-66,b+26,tag,art.CRYSTAL if active else art.MUTED)
        weapon = combat.weapon
        font.draw(454,145,f'{weapon.name}   ·   공격 {weapon.damage}    방어 {weapon.defense}    '
                  f'사거리 {weapon.reach:g}    초당 {weapon.attacks_per_second:g}회',art.MUTED)
        art.divider(441,1180,123)
        hint = ('↑ / ↓   교체     숫자 키 / 클릭   직접 선택' if combat.can_switch_character()
                else '교체하려면 전투를 벗어나 지상에 서세요')
        font.draw(454,84,hint,art.IVORY)
