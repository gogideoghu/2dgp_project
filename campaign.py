"""Playable world-map mode. Run python main.py."""
import pico2d as p
from boss import ChainBoss, GauntletBoss
from campaign_rooms import G, MEDKIT_HP, REGIONS, ROOMS, RegionWorld, checkpoint_position
from characters import CHARACTERS
from combat import Combat, Enemy, overlaps
from controls import clear_input, handle_character_event, menu_key
from display import draw_scene
from inventory import Inventory
from player import Player
from region_boss import RegionBoss
from save_files import SAVE, read_save, write_json
import navigation as nav
import ui_art as art
from floorplan import PLANS
from world import sweep_box
import settings as s


WHITE = (235, 241, 243)
GOLD = (255, 204, 107)


class RoomEnemy(Enemy):
    def draw_sprite(self, cx, cy):
        super().draw_sprite(cx, cy)
        if self.state != 'windup':
            return
        # Place the tell on the weapon side, away from the health bar.
        ranged = self.kind == 'ranged'
        x = self.x - cx + self.facing*(61 if ranged else 45)
        y = self.y - cy + (107 if ranged else 118)
        progress = min(1., self.animation_time/(.68 if ranged else .43))
        radius = 3 + 6 * progress
        nav.diamond(x, y, radius+2, nav.INK)
        nav.diamond(x, y, radius, nav.GOLD)
        nav.box(x-1, y-1, x+1, y+1, nav.PAPER)
        if ranged:
            end = x + self.facing*(12+28*progress)
            nav.line(x+self.facing*(radius+2),y,end,y,nav.GOLD)

    def update(self, dt, arena):
        floor = arena.player.world.walls
        if (self.y > G and self.fall_speed is None
                and not any(l < self.x+23 and r > self.x-23 and abs(t-self.y)<1 for l,_,r,t in floor)):
            self.fall_speed = 0.
        if self.kind == 'melee' and self.hp and arena.hp and self.state == 'attack' and not self.hit:
            self.advance(self.facing * min(dt, max(0., self.timer)) * 250, arena)
        super().update(dt, arena)

    def advance(self, dx, arena):
        walls = arena.player.world.walls
        dx, _, _ = sweep_box(self.get_bb(), dx, 0, walls)
        # Stop at the lip rather than dropping into another encounter below.
        foot = self.x + dx + self.facing * 12
        if self.y > G and not any(l <= foot <= r and abs(t-self.y) < 1 for l,_,r,t in walls):
            return
        for ally in arena.enemies:
            if ally is self or not ally.hp or abs(ally.y-self.y) > 45:
                continue
            gap = (ally.x-self.x)*self.facing
            if 0 < gap < 50 + abs(dx):
                dx = self.facing * min(abs(dx), max(0., gap-50))
        self.x += dx

    def choose_action(self, dt, arena):
        player = arena.player
        dx = player.x-self.x
        ranged = self.kind == 'ranged'
        sight_y = self.muzzle_position()[1] if ranged else self.y+65
        target = player.get_bb()
        if (self.fall_speed is not None or abs(dx) > (620 if ranged else 520)
                or not target[1]-5 <= sight_y <= target[3]+5
                or arena.blocked(self.x, player.x, sight_y-5, sight_y+5)):
            self.set_state('idle')
            return
        self.facing = 1 if dx >= 0 else -1
        if abs(dx) > (405 if ranged else 104):
            self.set_state('chase')
            self.advance(self.facing * (105 if ranged else 150) * dt, arena)
            return
        # Nearby guards take turns committing, leaving a readable first tell.
        if any(ally is not self and ally.hp and ally.state == 'windup'
               and ally.animation_time < .22 and abs(ally.x-self.x) < 270
               and abs(ally.y-self.y) < 80 for ally in arena.enemies):
            self.set_state('chase')
            return
        self.set_state('windup', .68 if ranged else .43)


class Campaign:
    def __init__(self, save=SAVE, title_font=None, play_sound=None):
        self.title_font = title_font
        self.play_sound = play_sound
        self.save = save
        data = read_save(save) if save and save.exists() else {}
        self.records = data.get('rooms', {})
        self.last = data.get('last', 'start')
        if self.records.get(self.last, {}).get('status') != 'complete':
            self.last = next((room for room in reversed(self.records)
                              if self.records[room]['status'] == 'complete'), 'start')
        self.checkpoint_character = data.get('checkpoint_character', 'dummy')
        self.session = {}
        self.map_worlds = {}
        self.room_id = self.previous = None
        self.player = self.checkpoint_player()
        self.combat = Combat(self.player, self.play_sound)
        self.inventory = Inventory()
        self.refresh_roster()
        self.map_open = False
        self.landmarks = None
        if data.get('resume'):
            self.restore_manual(data['resume'])
        else:
            self.enter(self.last, *self.respawn_position(self.last))

    def refresh_roster(self):
        names = {'dummy'} | {k for k in REGIONS if self.records.get(k+'_boss', {}).get('status') == 'complete'}
        self.inventory.characters = tuple(c for c in CHARACTERS if c.name in names)

    def checkpoint_player(self):
        character = next((c for c in CHARACTERS if c.name == self.checkpoint_character
                          and self.records.get(c.name+'_boss', {}).get('status') == 'complete'), CHARACTERS[0])
        return Player(character)

    def respawn_position(self, room_id):
        if self.records.get(room_id, {}).get('status') == 'complete':
            return checkpoint_position(room_id)
        if room_id == 'start':
            return PLANS[room_id].landing(132,505)
        door = ROOMS[room_id].doors[0]
        return door.x,door.y

    def snapshot(self):
        world = self.player.world
        return dict(hp=[e.hp for e in self.combat.enemies], broken=world.fragile_wall is None,
                    powered=world.powered, bonus=self.bonus, authorized=self.authorized,
                    goal=self.goal, status=self.status, medkit_used=world.medkit_used)

    def checkpoint_data(self):
        return dict(rooms=self.records, last=self.last, checkpoint_character=self.checkpoint_character)

    def save_to(self, path):
        c, player = self.combat, self.player
        if c.hp <= 0:
            raise ValueError('Cannot save a defeated player')
        data = self.checkpoint_data()
        data['resume'] = dict(room=self.room_id, previous=self.previous,
                              session={**self.session, self.room_id: self.snapshot()},
                              character=player.character.name, x=player.x, y=player.y,
                              facing=player.facing, hp=c.hp, shield=c.shield, stamina=player.stamina,
                              stamina_time=player.stamina_recovery_time,
                              cooldowns=c.skill_cooldowns, dash_cooldown=player.cooldown,
                              quiet_time=c.quiet_time, recovery_time=c.recovery_time)
        write_json(path, data)
        self.save = path

    def restore_manual(self, resume):
        self.session = resume['session']
        player, c = self.player, self.combat
        character = next((ch for ch in self.inventory.characters if ch.name == resume['character']), CHARACTERS[0])
        if character != player.character:
            player.equip_character(character)
        self.enter(resume['room'], resume['x'], resume['y'])
        self.previous = resume['previous']
        world = player.world
        left, bottom, right, top = world.map_bounds
        if (not (left <= player.x <= right and bottom <= player.y <= top)
                or any(overlaps(player.get_bb(), wall) for wall in world.walls)):
            # A temporary skill may have held a security gate open while saving.
            player.x, player.y = self.respawn_position(self.room_id)
        _, _, player.is_grounded = sweep_box(player.get_bb(), 0, -.01, world.walls)
        player.facing = 1 if resume['facing'] >= 0 else -1
        c.hp = min(c.max_hp, resume['hp'])
        c.shield = max(0, min(c.max_shield, resume['shield']))
        player.stamina = max(0, min(player.max_stamina, int(resume['stamina'])))
        player.stamina_recovery_time = resume['stamina_time']
        player.cooldown = resume['dash_cooldown']
        c.skill_cooldowns = resume['cooldowns']
        c.quiet_time, c.recovery_time = resume['quiet_time'], resume['recovery_time']
        world.follow(player)

    def room_memory(self, room_id):
        return self.session.get(room_id, self.records.get(room_id, {}))

    def world_for_map(self, room_id):
        if room_id == self.room_id:
            return self.player.world
        # Inactive rooms only need collision data. No actors or textures are loaded.
        if room_id not in self.map_worlds:
            self.map_worlds[room_id] = RegionWorld(room_id, self.room_memory(room_id))
        return self.map_worlds[room_id]

    def enter(self, dest, x, y=G):
        c = self.combat
        if self.room_id:
            self.session[self.room_id] = self.snapshot()
        c.clear_gauntlet_control()
        c.cancel_chain_skills(clear_walls=True)
        c.cancel_grapple()
        c.reset_vessel_skills()
        c.projectiles.clear()
        c.effects.clear()
        c.state, c.elapsed = 'idle', 0.
        c.parry_waiting = False
        c.parry_success_timer = c.impact_timer = 0.
        c.impact_box = None
        self.previous, self.room_id = self.room_id, dest
        self.selected_room = dest
        self.arrival = 1.8
        self.checkpoint_notice = 0.
        spec = ROOMS[dest]
        self.map_worlds.clear()
        memory = self.room_memory(dest)
        world = RegionWorld(dest, memory)
        self.status = memory.get('status', 'uncleared')
        self.bonus = memory.get('bonus', False)
        self.authorized = memory.get('authorized', False)
        self.goal = memory.get('goal', False)
        player = self.player
        player.world = c.skill_world = world
        player.stop_forced_motion()
        clear_input(player)
        player.x, player.y = x, y
        player.vy, player.is_grounded, player.air_jump_available = 0, True, True
        player.update_animation(0, 0)
        c.enemies = []
        for ex,ey,kind in spec.foes:
            foe = RoomEnemy(ex,kind)
            foe.y = ey
            c.enemies.append(foe)
        if spec.boss:
            if spec.boss == 'chain':
                enemy = ChainBoss(world, 2000, G)
            elif spec.boss == 'gauntlet':
                enemy = GauntletBoss(world, 1100, G)
            else:
                enemy = RegionBoss(world, 1100, spec.boss)
            c.enemies.append(enemy)
        saved_hp = memory.get('hp', ())
        for i, enemy in enumerate(c.enemies):
            if world.safe:
                enemy.hp = 0
            elif i < len(saved_hp):
                enemy.hp = saved_hp[i]
            if enemy.hp <= 0:
                enemy.state, enemy.animation_time = 'dead', 1.
        world.follow(player)
        c.message = ''

    def commit(self, status):
        activated = status == 'complete' and self.status != 'complete'
        self.status = status
        self.player.world.safe = status == 'complete'
        self.records[self.room_id] = self.snapshot()
        if activated:
            self.last = self.room_id
            self.checkpoint_character = self.player.character.name
            self.checkpoint_notice = 3.
        self.refresh_roster()
        if self.save:
            write_json(self.save, self.checkpoint_data())
        self.combat.message = '구역 기록 저장'
        if ROOMS[self.room_id].boss:
            self.combat.message = f'{ROOMS[self.room_id].boss.upper()} 해금  ·  Tab으로 교체'

    def update(self, dt):
        c, player = self.combat, self.player
        world = player.world
        self.arrival = max(0., self.arrival-dt)
        self.checkpoint_notice = max(0., self.checkpoint_notice-dt)
        if c.state == 'idle' and player.dash_remaining <= 0 and world.ladder_at(player.x, player.y):
            player.jump_requested = player.jump_waiting = player.fast_fall_requested = False
            player.landing_jump_buffer = 0.
        c.update(dt)
        if not c.hp:
            return
        spec = ROOMS[self.room_id]
        world.scan_time += dt
        if c.state == 'idle' and player.dash_remaining <= 0:
            world.climb(player,dt)
        if not world.safe and c.hazard_cooldown <= 0:
            hazard = not world.powered and any(overlaps(player.get_bb(), hazard) for hazard in world.hazards)
            if (hazard or (not c.cloak and world.detected(player))) and c.take_damage(15):
                c.hazard_cooldown = 1.
                if not c.hp:
                    return
        just_authorized = (self.room_id == 'shock' and not self.authorized
                           and c.cloak > 0 and player.get_bb()[0] > world.sensor_gate[2]
                           and abs(player.y-world.sensor_gate[1]) < 220)
        if just_authorized:
            self.authorized = True
            world.unlock_sensor()
        bonus_before = self.bonus
        if self.room_id == 'chain' and any(abs(w['bounds'][0]-checkpoint_position('chain')[0]) < 680 for w in c.chain_walls):
            self.bonus = True
        elif self.room_id == 'tail' and c.grapple and c.grapple['phase'] == 'attached':
            self.bonus |= (c.grapple['x'], c.grapple['y']) in world.anchors
        elif self.room_id == 'gauntlet':
            self.bonus |= world.fragile_wall is None
        elif self.room_id == 'shadow':
            self.bonus |= c.cloak > 0 and world.passed_cache_sensor(player)
        elif self.room_id == 'shock':
            self.bonus |= world.powered
        living = any(e.hp for e in c.enemies)
        if not spec.cache:
            self.goal = not living
        if self.goal:
            status = 'partial' if living else 'complete'
            if status != self.status or self.bonus != bonus_before or just_authorized:
                self.commit(status)
        world.track(player, dt)

    def nearby_door(self):
        return next((d for d in ROOMS[self.room_id].doors
                     if abs(self.player.x-d.x) < 85 and abs(self.player.y-d.y) < 75), None)

    def near_medkit(self):
        kit = ROOMS[self.room_id].medkit
        return kit is not None and abs(self.player.x-kit[0]) < 80 and abs(self.player.y-kit[1]) < 45

    def door_open(self, door, room_id=None):
        status, bonus, authorized = self.status, self.bonus, self.authorized
        if room_id is not None and room_id != self.room_id:
            memory = self.room_memory(room_id)
            status = memory.get('status', 'uncleared')
            bonus, authorized = memory.get('bonus', False), memory.get('authorized', False)
        if door.to == 'shock_boss' and not authorized:
            return False
        if door.bonus:
            return bonus
        return not door.forward or status != 'uncleared'

    def interact(self):
        if not self.combat.hp or self.combat.grabbed_by or self.combat.throw_velocity:
            return
        terminal = self.player.world.terminal
        if terminal and abs(self.player.x-terminal[0]) < 85 and abs(self.player.y-terminal[1]) < 80:
            self.goal = True
            return
        door = self.nearby_door()
        if not door:
            world = self.player.world
            if self.near_medkit() and not world.medkit_used and self.combat.hp < self.combat.max_hp:
                self.combat.hp = min(self.combat.max_hp, self.combat.hp + MEDKIT_HP)
                world.medkit_used = True
                if self.status != 'uncleared':
                    self.commit(self.status)
            return
        if not self.door_open(door):
            if door.to == 'shock_boss' and not self.authorized:
                self.combat.message = 'SHADOW I로 붉은 감시선을 통과하세요.'
            else:
                self.combat.message = '구역 능력으로 통로를 여세요.' if door.bonus else '남은 적을 처치하세요.'
            return
        reverse = next(d for d in ROOMS[door.to].doors if d.to == self.room_id)
        self.enter(door.to, reverse.x, reverse.y)

    def warp(self, index):
        dest = tuple(REGIONS)[index]+'_cache'
        self.selected_room = dest
        if not nav.warp_reason(self,dest):
            self.enter(dest, 870)
            self.map_open = False

    def respawn(self):
        dest = self.previous if self.status == 'partial' and self.previous else self.last
        self.session.clear()
        self.room_id = None
        self.player = self.checkpoint_player()
        self.combat = Combat(self.player, self.play_sound)
        self.enter(dest, *self.respawn_position(dest))

    def event(self, event):
        down = event.type == p.SDL_KEYDOWN
        if event.type == p.SDL_QUIT:
            return False
        if not self.combat.hp and down and event.key == p.SDLK_r and not getattr(event, 'repeat', False):
            self.map_open = self.inventory.is_open = False
            self.respawn()
            return True
        if (not self.map_open or not down) and self.inventory.handle_event(event, self.player, self.combat):
            return True
        if self.map_open and event.type == p.SDL_MOUSEBUTTONDOWN and event.button == p.SDL_BUTTON_LEFT:
            x,y = event.x,s.HEIGHT-1-event.y
            selected = nav.pick_room(self,x,y)
            if selected:
                self.selected_room = selected
            elif 983 <= x <= 1254 and 110 <= y <= 160:
                self.travel_selected()
            return True
        if down and not getattr(event, 'repeat', False):
            if event.key == p.SDLK_m or (self.map_open and event.key == p.SDLK_ESCAPE):
                self.map_open = not self.map_open
                self.selected_room = self.room_id
                clear_input(self.player)
                return True
            if self.map_open and p.SDLK_1 <= event.key <= p.SDLK_5:
                self.warp(event.key-p.SDLK_1)
                return True
            if self.map_open:
                directions = {p.SDLK_UP:(0,1),p.SDLK_DOWN:(0,-1),p.SDLK_LEFT:(-1,0),p.SDLK_RIGHT:(1,0)}
                key = menu_key(event.key)
                if key in directions:
                    self.selected_room = nav.direction_room(self.selected_room,*directions[key])
                elif key in (p.SDLK_RETURN, p.SDLK_KP_ENTER):
                    self.travel_selected()
                return True
            if event.key == p.SDLK_e and not self.map_open:
                self.interact()
                return True
        if not self.map_open:
            handle_character_event(event,self.player,self.combat)
        return True

    def travel_selected(self):
        spec = ROOMS[self.selected_room]
        if spec.cache:
            self.warp(tuple(REGIONS).index(spec.region))

    def draw_map(self, font):
        nav.draw_map(self,font)

    def draw_portals(self, cx, cy):
        spec = ROOMS[self.room_id]
        if self.landmarks is None:
            self.landmarks = p.load_image(str(s.IMAGE_PATH.parent/'assets'/'room_landmarks.png'))
        cell = self.landmarks.w//3
        for door in spec.doors:
            x,y = door.x-cx,door.y-cy
            if -100 < x < s.WIDTH+100:
                col = 0 if self.door_open(door) else 1
                self.landmarks.clip_draw(col*cell,0,cell,self.landmarks.h,x,y+99,119,198)
        if self.status == 'complete':
            x,y = checkpoint_position(self.room_id)
            self.landmarks.clip_draw(2*cell,0,cell,self.landmarks.h,x-cx,y-cy+52,62,104)
        if spec.medkit:
            x, y = spec.medkit
            x, y = x-cx, y-cy
            if -32 < x < s.WIDTH+32 and -60 < y < s.HEIGHT:
                art.panel(x-28,y+4,x+28,y+53,'iron')
                nav.box(x-21,y,x-13,y+5,nav.MUTED)
                nav.box(x+13,y,x+21,y+5,nav.MUTED)
                color = nav.MUTED if self.player.world.medkit_used else nav.MEDICAL
                nav.medical_cross(x,y+28,10,color)

    def draw(self, font):
        if self.map_open:
            self.draw_map(font)
            return
        spec = ROOMS[self.room_id]
        world = self.player.world
        draw_scene(self.player,self.combat,font,self.draw_portals,campaign=True)
        if world.terminal:
            x, y = world.terminal[0]-world.camera_x, world.terminal[1]-world.camera_y
            p.draw_rectangle(x-16,y,x+16,y+58,85,162,234,filled=True)
            font.draw(x-36,y+80,'E  기록 단말',WHITE)
        nav.draw_local(self,font)
        nav.draw_arrival(self,font)
        if spec.boss and self.combat.enemies[-1].hp:
            nav.draw_boss_health(self.combat.enemies[-1], font)
        if self.checkpoint_notice:
            art.panel(385,624,895,684,'selected')
            notice = spec.boss.upper()+' 해금   ·   Tab으로 교체' if spec.boss else '체크포인트 등록   ·   '+spec.title
            font.draw(410,655,notice,(133,219,245))
        if not self.combat.hp:
            art.panel(451,298,829,419,'hud')
            (self.title_font or font).draw(496,380,'쓰러졌습니다',nav.PAPER)
            font.draw(496,335,'R    체크포인트에서 재시작',nav.GOLD)
            if self.inventory.is_open:
                self.inventory.draw(self.player,self.combat,font,self.title_font)
            return
        d = self.nearby_door()
        if d:
            label = ROOMS[d.to].title
            art.panel(370,9,925,63)
            font.draw(395,36,label,nav.PAPER)
            if self.door_open(d):
                hint = '[ E ]   진입'
            elif d.to == 'shock_boss' and not self.authorized:
                hint = '은신 인증 필요'
            else:
                hint = nav.SUPPLY_HINT[spec.region] if d.bonus else '적 처치 필요'
            font.draw(647,36,hint,nav.GOLD)
        elif self.near_medkit():
            if world.medkit_used:
                hint = '사용 완료'
            elif self.combat.hp >= self.combat.max_hp:
                hint = '체력이 가득 찼습니다'
            else:
                hint = f'[ E ]   HP {MEDKIT_HP} 회복'
            art.panel(370,9,925,63)
            font.draw(395,36,'응급함',nav.PAPER)
            font.draw(647,36,hint,nav.MEDICAL)
        elif self.room_id == 'shock' and not self.authorized and self.player.x > 1000:
            font.draw(38,36,'보안선   ·   SHADOW I로 은신하여 통과',GOLD)
        elif self.room_id in ('start','outer') and self.status != 'complete':
            fighting = any(enemy.targets_player for enemy in self.combat.enemies)
            if fighting:
                hint = 'U  공격      Space  패링      Shift  회피'
            elif self.room_id == 'start':
                hint = 'A D / ← →  이동      W / ↑  점프      Shift  대시'
            else:
                hint = 'U  공격      I / J / K  장착 캐릭터의 기술'
            art.panel(14,8,490,61,'hud')
            font.draw(36,34,hint,nav.PAPER)
        if self.inventory.is_open or len(self.inventory.characters) > 1:
            self.inventory.draw(self.player,self.combat,font,self.title_font)
