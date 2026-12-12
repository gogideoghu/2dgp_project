"""Replay real key events at 120 Hz, without warping, granting skills or editing combat state.
Run without --render to skip loading images. --render samples two frames per simulated second.
"""

import argparse
import sys
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pico2d as p

from display import DisplayFont, game_canvas, game_events
from game_menu import Game
from levels.campaign import CampaignLevel


def replay(route, font):
    game = Game()
    game.start(CampaignLevel)
    level = game.level
    combat = level.combat
    hero = level.player
    tick = 0

    def snapshot():
        return (
            tick,
            round(hero.x),
            round(hero.y),
            round(combat.hp),
            round(combat.shield),
            combat.state,
            hero.character.name,
            len(level.dead),
            level.zone,
            [(u, round(v.x), v.hp, v.state) for u, v in level.encounters.live.items()],
        )

    def key(k, on):
        game.event(
            SimpleNamespace(type=p.SDL_KEYDOWN if on else p.SDL_KEYUP, key=getattr(p, 'SDLK_' + k))
        )

    def tap(k):
        key(k, 1)
        key(k, 0)

    def advance(n):
        nonlocal tick
        for _ in range(int(n)):
            game.update(1 / 120)
            tick += 1
            if font and tick % 60 == 0:
                if any(e.type == p.SDL_QUIT for e in game_events()):
                    raise InterruptedError('Game window closed')
                game.draw(font, font)
                p.update_canvas()
            if not combat.hp:
                raise ValueError(('death', snapshot()))

    def land():
        advance(2)
        for i in range(330):
            if hero.is_grounded:
                return
            advance(1)
        raise ValueError(('airborne', snapshot()))

    def walk_to(x, jump=False, t=38, dash=False):
        d = 'd' if x >= hero.x else 'a'
        key(d, 1)
        if dash:
            tap('LSHIFT')
            advance(3)
        if jump:
            tap('w')
        for i in range(3000):
            if hero.x >= x if d == 'd' else hero.x <= x:
                break
            if jump == 2 and i == t:
                tap('w')
            advance(1)
            if i > 50 and abs(hero.vx) < 0.5 and hero.is_grounded and combat.state == 'idle':
                raise ValueError(('blocked', x, snapshot()))
        else:
            raise ValueError(('timeout', x, snapshot()))
        key(d, 0)
        if jump == 2 and i <= t:
            advance(t - i)
            tap('w')
        land()

    def down(n=1):
        for _ in range(n):
            tap('s')
            land()

    def fight(*indexes):
        for it in indexes:
            uid = it if isinstance(it, str) else f'A{0 if it <= 4 else 1 if it <= 12 else 2}.N{it:02}'
            for i in range(2600):
                if uid in level.dead:
                    break
                actor = level.encounters.live.get(uid)
                box = level.world.view.ix[uid][0]
                x = actor.x if actor else (box[0] + box[2]) / 2
                dx = x - hero.x
                d = 'a' if dx < 0 else 'd'
                a = abs(dx)
                key('a' if d == 'd' else 'd', 0)
                if a > 82:
                    key(d, 1)
                else:
                    key(d, 1)
                    key(d, 0)
                if combat.state == 'idle' and i % 7 == 0:
                    if a < 94:
                        tap('u')
                    elif a < 530 and not combat.skill_cooldowns[0] and hero.character.name == 'dummy':
                        tap('i')
                advance(1)
            if uid not in level.dead:
                raise ValueError(('failed to kill', uid, snapshot()))
            key('a', 0)
            key('d', 0)
            advance(44)

    def switch(name):
        for i in range(720):
            if combat.can_switch_character():
                break
            advance(1)
        tap('TAB')
        tap(str([v.name for v in level.inventory.characters].index(name) + 1))
        tap('TAB')
        if hero.character.name != name:
            raise ValueError(('switch', name, snapshot()))

    def opening():
        walk_to(6840)
        walk_to(7180, 1)
        walk_to(8000)
        fight(1)
        walk_to(6620)
        down()
        fight(2, 3)
        walk_to(7540)
        walk_to(7860, 1)
        fight(4)
        walk_to(8730)
        walk_to(9110, 2)
        fight(5, 6, 7)
        walk_to(9950)
        walk_to(10200, 2)
        walk_to(10540, 1)
        fight(8, 9)
        walk_to(10140, 2)
        walk_to(9690, 2)
        fight(11, 10, 12)
        walk_to(8690, 2)
        walk_to(9000, 2)
        fight(13)
        walk_to(9340)
        walk_to(9630, 1)
        fight(14)
        walk_to(9960)
        walk_to(10580, 1, dash=True)
        fight(15, 16, 17)
        walk_to(11950)
        down(2)
        fight('A3.CHAIN')
        walk_to(11950)
        down(4)
        walk_to(11620)
        switch('chain')
        tap('d')
        tap('j')
        advance(660)
        walk_to(12610)
        down(7)

    def skill(name, key, flag, d='d', n=185):
        switch(name)
        for _ in range(2400):
            if combat.skill_cooldowns['ijk'.index(key)] <= 0:
                break
            advance(1)
        tap(d)
        tap(key)
        advance(n)
        if flag not in level.flags:
            raise ValueError(('skill', flag, snapshot(), level.flags))

    def interact(flag):
        tap('e')
        if flag not in level.flags:
            raise ValueError(('interact', flag, snapshot(), level.flags))

    def stern(all_zones=False):
        switch('dummy')
        advance(620)
        fight('W0.melee306')
        walk_to(8330)
        walk_to(8050, 1)
        fight('W0.melee307')
        if all_zones:
            walk_to(6910)
            walk_to(6630, 2, t=52)
            fight('W0.ranged308')
        walk_to(5655)
        down(2)
        interact('W0')
        advance(1110)
        fight('T0.TAIL')
        walk_to(4060)
        skill('tail', 'i', 'T0.anchor139')
        walk_to(8000)
        walk_to(8320, 1)
        walk_to(13296)
        skill('tail', 'i', 'D0')

    def lower(all_zones=False):
        switch('dummy')
        walk_to(14940)
        down(11)
        fight('G0.melee317')
        advance(1200)
        fight('G0.GAUNTLET')
        if all_zones:
            bonus3()
        walk_to(14650)
        down(9)
        walk_to(12800)
        skill('gauntlet', 'k', 'G1', 'a')

    def stairs(xs):
        for x in xs:
            walk_to(round(x * 145), 2)

    def finish():
        if 'G1' in level.flags and 'G1.melee318' not in level.dead:
            walk_to(12540)
            fight('G1.melee318')
        switch('dummy')
        advance(1200)
        fight('E0.SHOCK')
        walk_to(8640)
        skill('shock', 'k', 'P17.LOCK')
        walk_to(7975)
        skill('shock', 'k', 'R0.RELAY_W', 'a')
        switch('dummy')
        fight('R0.melee321')
        walk_to(5880)
        stairs(
            [
                40.9,
                39,
            ]
        )
        walk_to(30.4 * 145)
        stairs([30, 29])
        walk_to(22.55 * 145)
        stairs([22.5, 21])
        walk_to(15.5 * 145)
        stairs(
            [14.65, 13.3, 14.6, 13.3, 14.6, 13.3, 14.6, 13.3, 14.6, 15.2, 14.6, 13.5, 14.6, 13.5, 14.6]
        )
        fight('R0.ranged323')
        walk_to(15.6 * 145)
        stairs([16.7, 15.3, 16.7, 15.3, 16.7, 16.4])
        fight('R0.melee322')
        walk_to(5075)
        skill('shock', 'k', 'R0.RELAY_N')

    def final(all_zones=False):
        switch('shock')
        walk_to(6590)
        stairs([46, 47.5])
        walk_to(6970)
        walk_to(7210, 2)
        walk_to(7790)
        walk_to(8000, 2)
        walk_to(7620, 2)
        stairs([51.6, 50.1, 51.6, 50.2])
        skill('shock', 'k', 'P19.CAP')
        stairs([51.4])
        walk_to(7500, 2, 53)
        stairs([50, 51.7, 50, 51.7, 52])
        walk_to(8430)
        skill('chain', 'j', 'F0.LOCK_J', n=660)
        switch('dummy')
        fight('F0.melee324')
        if all_zones:
            walk_to(9490, 2, t=52)
            fight('F0.ranged325')
        walk_to(11107)
        skill('tail', 'i', 'F0.anchor142')
        walk_to(13220)
        walk_to(13530, 2)
        walk_to(13775)
        skill('shock', 'k', 'F0.FINAL_K')
        switch('dummy')
        advance(1200)
        fight('F1.CORE')
        assert level.complete and level.opening <= level.dead

    def upper(all_zones=False):
        switch('dummy')
        walk_to(15420)
        walk_to(15740, 1)
        fight('D0.melee312', 'D0.melee313')
        if all_zones:
            walk_to(16220, 1)
            fight('D0.ranged314')
            bonus2()
        walk_to(17700)
        switch('tail')
        walk_to(17835)
        skill('tail', 'i', 'P12.LOCK')
        switch('dummy')
        walk_to(19440)
        stairs([134.6, 133.6, 134.6, 133.6, 134.6])
        fight('S0.melee315')
        walk_to(133 * 145)
        stairs([132.2, 130.5, 131.6, 130.5, 131.6, 130.7, 129.5, 130.5, 129.5])
        fight('S0.ranged316')
        walk_to(131 * 145)
        stairs([131.6, 130.5, 131.6, 131, 131])
        advance(1000)
        fight('S0.SHADOW')

    def shaft(all_zones=False):
        switch('dummy')
        fight('S1.ranged320', 'S1.melee319')
        walk_to(98.25 * 145)
        down(17)
        walk_to(13340)
        switch('shadow')
        key('a', 1)
        tap('i')
        advance(288)
        key('a', 0)
        interact('S1')
        if all_zones:
            walk_to(14100)
            stairs([97.5, 96.8, 97.5, 96.8, 97.5, 96.8, 97.5])
            return
        walk_to(78.6 * 145)
        down(13)

    def bonus1():
        switch('dummy')
        walk_to(10040)
        down(7)
        fight('W1.melee309')
        walk_to(9425)
        interact('W1')
        fight('W1.melee310')
        walk_to(6910)
        walk_to(6600, 1)
        fight('W1.melee311')
        walk_to(6580)
        walk_to(6920, 1)
        walk_to(7415)
        skill('chain', 'j', 'P21.LOCK', n=640)
        walk_to(8100)
        down(7)
        switch('dummy')
        fight('B1.melee326')
        walk_to(8410)
        interact('B1')
        stairs([57, 55.5, 56.4, 55.5, 56.4, 56.4])
        walk_to(10010)
        stairs([69, 68.5, 69, 68.5, 69])

    def bonus2():
        walk_to(17000)
        stairs([118, 118.5, 117.7, 118.5, 117.7, 118.5, 117.7, 116.8])
        walk_to(16820)
        skill('tail', 'i', 'B2.anchor141', 'a')
        walk_to(15805)
        interact('B2')
        walk_to(16840)
        down(8)

    def bonus3():
        walk_to(18180)
        skill('shadow', 'i', 'P23.LOCK', n=35)
        walk_to(18800)
        stairs([130.55, 129.55, 130.55, 129.55, 130.55, 130.55])
        walk_to(19060)
        skill('gauntlet', 'k', 'B3.crack')
        walk_to(19720)
        interact('B3')
        walk_to(18750)
        down(8)

    all_zones = route == 'all'
    try:
        opening()
        if all_zones:
            bonus1()
        stern(all_zones)
        if route != 'gauntlet':
            upper(all_zones)
            shaft(all_zones)
        if route != 'shadow':
            lower(all_zones)
        finish()
        final(all_zones)
        assert ('S0' in level.flags) == (route != 'gauntlet')
        assert ('G0' in level.flags) == (route != 'shadow')
        if all_zones:
            assert level.safe == level.seen == set(level.roster)
            assert level.dead == set.union(*level.roster.values())
            assert set(level.waypoints) == {'S0', 'B1', 'B2', 'B3'}
        if font:
            game.draw(font, font)
            p.update_canvas()
        print(
            'PASS',
            route,
            tick,
            'ticks',
            len(level.dead),
            'kills',
            len(level.safe),
            'complete zones',
            len(level.inventory.characters),
            'heroes',
        )
        game.start(CampaignLevel)
        assert (
            game.level.complete and game.level.safe == level.safe and game.level.dead == level.saved_dead
        )
    finally:
        game.level.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('routes', nargs='*', default=['gauntlet', 'shadow', 'all'])
    parser.add_argument('--render', action='store_true')
    args = parser.parse_args()
    with ExitStack() as stack:
        font = None
        if args.render:
            stack.enter_context(game_canvas(True))
            font = stack.enter_context(DisplayFont('C:/Windows/Fonts/malgun.ttf', 20))
        else:
            stack.enter_context(patch('player.p.load_image', return_value=None))
        for route in args.routes:
            if route not in ('gauntlet', 'shadow', 'all'):
                parser.error('Select gauntlet, shadow or all')
            with TemporaryDirectory() as root, patch('levels.campaign.SAVE', Path(root) / 'slot.json'):
                replay(route, font)


if __name__ == '__main__':
    main()
