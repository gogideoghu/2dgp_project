from unittest import TestCase
from unittest.mock import patch

import pico2d as p
import settings as s

from campaign_rooms import G, REGIONS, ROOMS, RegionWorld
from characters import CHARACTERS
from combat import overlaps
from floorplan import PLANS
from player import Player


class CampaignLayoutTests(TestCase):
    def test_walks_both_directions_across_floor_joins_without_jumping(self):
        with patch('player.p.load_image'):
            player = Player(CHARACTERS[0])
        strips = (('outer',410,440,573), ('hub',823,848,534), ('chain',480,504,373),
                  ('chain',697,709,373), ('tail',1067,1088,371), ('gauntlet',1165,1182,511),
                  ('shadow',360,389,853), ('shock',868,887,827))
        for room, west, east, floor in strips:
            player.world = RegionWorld(room)
            for start, end in ((west,east),(east,west)):
                with self.subTest(room=room, start=start):
                    player.x, player.y = PLANS[room].world(start,floor)
                    target, y = PLANS[room].world(end,floor)
                    player.keys = {p.SDLK_d if end > start else p.SDLK_a}
                    frames = round(abs(target-player.x)*120/s.MOVE_SPEED)
                    for _ in range(frames):
                        player.update(1/120)
                        self.assertEqual(player.y,y)
                        self.assertTrue(player.is_grounded)
                    self.assertAlmostEqual(player.x,target,delta=s.MOVE_SPEED/120)

    def test_tail_return_door_lands_beside_the_low_platform_at_ground_level(self):
        door = next(d for d in ROOMS['tail'].doors if d.to == 'hub')
        intended_x, ground = PLANS['tail'].world(941,460)
        self.assertEqual(door.y,ground)
        self.assertLessEqual(abs(door.x-intended_x),s.COLLISION_WIDTH/2)

    def test_mapped_passages_cover_exactly_the_air_between_collision_edges(self):
        for room in ROOMS:
            world = RegionWorld(room)
            left,bottom,right,top = world.map_bounds
            xs,ys = {left,right},{bottom,top}
            for l,b,r,t in world.walls:
                xs.update(x for x in (l,r) if left < x < right)
                ys.update(y for y in (b,t) if bottom < y < top)
            xs,ys = sorted(xs),sorted(ys)
            for l,r in zip(xs,xs[1:]):
                x = (l+r)/2
                for b,t in zip(ys,ys[1:]):
                    y = (b+t)/2
                    solid = any(a < x < c and h < y < v for a,h,c,v in world.walls)
                    air = sum(a < x < c and h < y < v for a,h,c,v in world.passages)
                    self.assertEqual(air,int(not solid), (room,x,y))

    def test_encounters_use_safe_ground_and_allow_time_to_read_an_arrival(self):
        self.assertEqual(len(ROOMS['start'].foes), 1)
        self.assertFalse(ROOMS['hub'].foes)
        for name, room in ROOMS.items():
            world = RegionWorld(name)
            if name in REGIONS:
                self.assertGreaterEqual(len(room.foes), 5)
            for x, y, kind in room.foes:
                with self.subTest(room=name, foe=(x, y)):
                    body = (x-23, y, x+23, y+110)
                    self.assertFalse(any(overlaps(body, rect) for rect in (*world.hazards, *world.walls)))
                    self.assertTrue(y == G or any(l <= x <= r and t == y for l, b, r, t in world.walls))
                    # Same-level arrivals have space outside the attacker's strike range.
                    for door in room.doors:
                        if abs(y-door.y) <= 170:
                            self.assertGreater(abs(x-door.x), 380 if kind == 'ranged' else 200)

    def test_end_of_each_side_passage_has_a_guard_or_an_accessible_cabinet(self):
        # Survey the closed ends independently of their assigned encounters.
        ends = {
            'start': ((82,558),), 'outer': ((337,573),), 'hub': ((956,534),),
            'chain': ((292,373),(905,278),(936,229)), 'tail': ((1234,334),(1420,202)),
            'gauntlet': ((866,577),(1327,610)),
            'shadow': ((240,751),(267,686),(442,738),(312,807),(275,890)),
            'shock': ((1047,850),(1044,890)),
        }
        for name, tips in ends.items():
            spec, plan, world = ROOMS[name], PLANS[name], RegionWorld(name)
            x, y = spec.medkit
            body = (x-28, y, x+28, y+s.COLLISION_HEIGHT)
            with self.subTest(room=name):
                self.assertTrue(any(l <= x <= r and y == floor for l,floor,r in plan.standing_floors))
                self.assertFalse(any(overlaps(body, rect) for rect in (*world.walls, *world.hazards)))
                self.assertFalse(any(abs(x-d.x) < 165 and abs(y-d.y) < 120 for d in spec.doors))
            contents = [(x,y)] + [(ex,ey) for ex,ey,_ in spec.foes]
            for tip in tips:
                tx, ty = plan.world(*tip)
                with self.subTest(room=name, tip=tip):
                    self.assertTrue(any(abs(ex-tx) <= 135 and ey == ty for ex,ey in contents))

    def test_shadow_can_reach_its_own_boss_while_its_cache_is_sealed(self):
        with patch('player.p.load_image'):
            player = Player(CHARACTERS[0])
        world = player.world = RegionWorld('shadow')
        entry, boss_door, cache_door = ROOMS['shadow'].doors
        player.x, player.y = entry.x, entry.y
        player.keys.add(p.SDLK_a)
        for _ in range(900):
            if player.x <= boss_door.x:
                player.keys.clear()
            player.update(1/120)
        self.assertAlmostEqual(player.x, boss_door.x, delta=3)
        self.assertEqual(player.y, boss_door.y)
        self.assertIn(world.sensor_gate, world.walls)
        self.assertFalse(world.passed_cache_sensor(player))

        # Cross at the alcove floor, approaching from the main shaft.
        left, floor, _, _ = world.sensor_gate
        start = left-60
        player.x, player.y = cache_door.x, floor
        world.resolve(player, start, floor)
        self.assertAlmostEqual(player.get_bb()[2], left)
        world.update_sensor(True, player.get_bb())
        old_x = player.x
        player.x = cache_door.x
        world.resolve(player, old_x, floor)
        self.assertTrue(world.passed_cache_sensor(player))

    def test_ladder_centrelines_are_clear_for_a_standing_player(self):
        for name in REGIONS:
            world = RegionWorld(name)
            for left, bottom, right, top in world.ladders:
                with self.subTest(room=name, ladder=(left,bottom)):
                    x = (left+right)/2
                    self.assertIsNone(world.ladder_at(left-12,(bottom+top)/2))
                    self.assertIsNone(world.ladder_at(right+12,(bottom+top)/2))
                    for y in range(bottom, top+1, 9):
                        self.assertIsNotNone(world.ladder_at(x, y))
                        body = (x-24, y, x+24, y+145)
                        self.assertFalse(any(overlaps(body, rect) for rect in (*world.walls, *world.hazards)))
