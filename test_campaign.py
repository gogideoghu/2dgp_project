from pathlib import Path
import json
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from campaign import Campaign, RoomEnemy
from campaign_rooms import G, MEDKIT_HP, REGIONS, ROOMS, RegionWorld
from combat import overlaps


class CampaignTests(TestCase):
    def setUp(self):
        images = patch('player.p.load_image')
        images.start()
        self.addCleanup(images.stop)
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.save = Path(directory.name)/'world.json'
        self.game = Campaign(self.save)

    def door(self, dest):
        game = self.game
        door = next(d for d in ROOMS[game.room_id].doors if d.to == dest)
        game.player.x, game.player.y = door.x, door.y
        game.interact()

    def clear(self):
        for enemy in self.game.combat.enemies:
            enemy.hp = 0
        self.game.update(1/120)

    def test_older_saves_preserve_complete_rooms_and_existing_guard_slots(self):
        older = {
            'start': {'status':'complete','goal':True,'hp':[]},
            'outer': {'status':'complete','goal':True,'hp':[0,0]},
            'shock': {'status':'partial','goal':True,'hp':[0,42]},
        }
        self.save.write_text(json.dumps({'rooms':older,'last':'outer'}), encoding='utf-8')
        game = Campaign(self.save)
        game.update(1/120)
        self.assertTrue(game.player.world.safe)
        self.assertFalse(any(e.hp for e in game.combat.enemies))
        game.enter('shock', *game.respawn_position('shock'))
        health = [e.hp for e in game.combat.enemies]
        self.assertEqual(health[:2], [0,42])
        self.assertTrue(all(hp > 0 for hp in health[2:]))

    def test_room_guard_needs_clear_sight_and_keeps_its_footing(self):
        game = self.game
        world = game.player.world
        world.walls = ((400,G,430,G+180),)
        game.player.x, game.player.y = 480,G
        enemy = RoomEnemy(335,'ranged')
        game.combat.enemies = [enemy]
        for _ in range(120):
            enemy.update(1/120, game.combat)
        self.assertFalse(enemy.targets_player)
        self.assertFalse(game.combat.projectiles)
        world.walls = ()
        enemy.update(1/120, game.combat)
        self.assertEqual(enemy.state, 'windup')
        # A wall erected during a telegraph can also intercept the muzzle.
        world.walls = ((380,G,385,G+180),)
        for _ in range(90):
            enemy.update(1/120, game.combat)
        self.assertFalse(game.combat.projectiles)

        ledge_y = G+160
        world.walls = ((250,ledge_y-20,450,ledge_y),)
        enemy = RoomEnemy(420,'melee')
        enemy.y = game.player.y = ledge_y
        game.player.x = 780
        game.combat.enemies = [enemy]
        for _ in range(120):
            enemy.update(1/120, game.combat)
        self.assertGreater(enemy.x, 420)
        self.assertLess(enemy.x, 450)
        self.assertEqual(enemy.y, ledge_y)

    def test_medkit_is_consumed_only_when_healing_and_follows_room_progress(self):
        game = self.game
        kit = ROOMS['start'].medkit
        game.player.x, game.player.y = kit
        game.interact()
        self.assertFalse(game.player.world.medkit_used)
        game.combat.hp -= 1
        game.interact()
        self.assertEqual(game.combat.hp, game.combat.max_hp)
        self.assertTrue(game.player.world.medkit_used)
        game.combat.hp = 10
        game.interact()
        self.assertEqual(game.combat.hp, 10)
        game.enter('outer', *game.respawn_position('outer'))
        self.assertTrue(game.world_for_map('start').medkit_used)
        game.enter('start', *kit)
        self.assertTrue(game.player.world.medkit_used)
        game.respawn()
        self.assertFalse(game.player.world.medkit_used)
        self.assertFalse(self.save.exists())

        self.clear()
        self.door('outer')
        self.clear()
        self.door('start')
        game.player.x, game.player.y = kit
        game.combat.hp = 10
        game.interact()
        self.assertEqual(game.combat.hp, 10 + MEDKIT_HP)
        loaded = Campaign(self.save)
        self.assertEqual(loaded.room_id, 'outer')
        self.assertTrue(loaded.world_for_map('start').medkit_used)
        self.assertFalse(loaded.player.world.medkit_used)

    def test_beacons_have_a_permanent_safe_floor(self):
        from campaign_rooms import checkpoint_position
        for key in ROOMS:
            with self.subTest(room=key):
                world = RegionWorld(key)
                x,y = checkpoint_position(key)
                self.game.player.x,self.game.player.y = x,y
                self.assertFalse(any(overlaps(self.game.player.get_bb(),wall) for wall in world.walls))
                self.assertTrue(y == G or any(l <= x <= r and t == y for l,b,r,t in world.walls))

    def test_latest_clear_controls_resume_and_respawn_even_after_an_object_save(self):
        from campaign_rooms import checkpoint_position
        game = self.game
        self.clear()
        self.door('outer')
        self.clear()
        self.door('hub')
        self.clear()
        game.enter('outer',155)
        game.commit('complete')
        self.assertEqual(game.last,'hub')
        game.enter('tail',155)
        game.respawn()
        self.assertEqual((game.room_id,game.player.x,game.player.y),('hub',*checkpoint_position('hub')))
        loaded = Campaign(self.save)
        self.assertEqual((loaded.room_id,loaded.player.x,loaded.player.y),('hub',*checkpoint_position('hub')))
        self.assertEqual(loaded.records['outer']['status'],'complete')

    def test_all_reciprocal_doors_have_clear_player_space_and_floor(self):
        for name,spec in ROOMS.items():
            world = RegionWorld(name)
            for d in spec.doors:
                with self.subTest(room=name, target=d.to):
                    self.assertTrue(any(r.to == name for r in ROOMS[d.to].doors))
                    self.game.player.x, self.game.player.y = d.x,d.y
                    self.assertFalse(any(overlaps(self.game.player.get_bb(), w) for w in world.walls))
                    self.assertTrue(d.y == G or any(l <= d.x <= r and t == d.y for l,b,r,t in world.walls))

    def test_hub_round_trips_and_five_persistent_unlocks(self):
        self.clear()
        self.door('outer')
        self.door('hub')
        self.assertEqual(self.game.room_id,'outer')
        self.clear()
        self.door('hub')
        self.clear()
        for region in REGIONS:
            self.door(region)
            self.assertEqual(self.game.room_id,region)
            self.clear()
            arena = region+'_boss'
            if region == 'shock':
                self.door(arena)
                self.assertEqual(self.game.room_id,'shock')
                shadow = next(c for c in self.game.inventory.characters if c.name == 'shadow')
                self.game.combat.equip_character(shadow)
                gate = self.game.player.world.sensor_gate
                self.game.player.x,self.game.player.y = gate[0]-45,gate[1]
                self.game.combat.use_skill(0)
                import pico2d as p
                self.game.player.keys.add(p.SDLK_d)
                for _ in range(100):
                    self.game.update(1/120)
                self.assertTrue(self.game.authorized)
            self.door(arena)
            self.assertEqual(self.game.combat.enemies[0].kind,arena)
            self.clear()
            self.door(region)
            self.door('hub')
        saved = Campaign(self.save)
        self.assertEqual(len(saved.inventory.characters),6)
        self.assertEqual(saved.room_id,'shock_boss')
        self.assertFalse(saved.combat.enemies[0].hp)

    def test_bonus_clear_does_not_commit_parent_or_skip_waypoint_conditions(self):
        game = self.game
        game.enter('shock',155)
        game.combat.enemies[0].hp = 0
        self.door('shock_cache')
        self.assertEqual(game.room_id,'shock')
        game.player.world.activate_power(*game.player.world.power_node,1)
        game.update(1/120)
        self.door('shock_cache')
        self.assertEqual(game.room_id,'shock_cache')
        game.player.x = 750
        game.interact()
        game.update(1/120)
        self.assertEqual(game.status,'partial')
        self.assertNotIn('shock',game.records)
        self.clear()
        self.door('shock')
        self.assertEqual(game.combat.enemies[0].hp,0)
        game.warp(4)
        self.assertEqual(game.room_id,'shock')
        self.clear()
        game.combat.quiet_time = 5
        game.warp(4)
        self.assertEqual((game.room_id,game.player.x),('shock_cache',870))

    def test_passages_connect_required_landings_with_actor_clearance(self):
        from floorplan import PLANS
        from campaign_rooms import checkpoint_position
        for key in ('start','outer','hub',*REGIONS):
            with self.subTest(room=key):
                plan = PLANS[key]
                l,t,r,b = plan.bounds
                free = set()
                for u in range(l,r+1,3):
                    for v in range(t,b+1,3):
                        if not any(a<=u<=c and y<=v<=z for a,y,c,z in plan.halls):
                            continue
                        x,h = plan.world(u,v)
                        if not any(overlaps((x-24,h,x+24,h+145),wall) for wall in plan.walls):
                            free.add((u,v))
                def nearest(x,y):
                    u,v = plan.paper(x,y)
                    return min(free,key=lambda pt:(pt[0]-u)**2+(pt[1]-v)**2)
                doors = ROOMS[key].doors
                queue = [nearest(doors[0].x,doors[0].y)]
                seen = set(queue)
                for u,v in queue:
                    for pt in ((u-3,v),(u+3,v),(u,v-3),(u,v+3)):
                        if pt in free and pt not in seen:
                            seen.add(pt)
                            queue.append(pt)
                goals = [(d.x,d.y) for d in doors]+[(x,y) for x,y,_ in ROOMS[key].foes]
                self.assertEqual(len(seen), len(free), 'A corridor is sealed off from the room')
                for x,y in goals+[checkpoint_position(key), ROOMS[key].medkit]:
                    self.assertIn(nearest(x,y),seen)

    def test_floorplan_clicks_and_live_position_round_trip(self):
        from navigation import ATLAS_VIEWS, POINTS, local_view, pick_room, player_marker
        game = self.game
        self.assertEqual(len({view.scale for view in ATLAS_VIEWS.values()}), 1)
        for key, spec in ROOMS.items():
            with self.subTest(room=key):
                door = spec.doors[0]
                game.enter(key,door.x,door.y)
                self.assertEqual(pick_room(game,*POINTS[key]),key)
                atlas = ATLAS_VIEWS[key]
                for l,b,r,t in game.player.world.passages:
                    self.assertEqual(pick_room(game,*atlas.point((l+r)/2,(b+t)/2)),key)
                for view in (atlas,local_view(game.player.world)):
                    x,y = view.marker(door.x,door.y)
                    wx,wy = view.world_point(x,y)
                    self.assertAlmostEqual(wx,door.x)
                    self.assertAlmostEqual(wy,door.y)
                    game.player.x,game.player.y = door.x+36,door.y+18
                    after_x,after_y = view.point(game.player.x,game.player.y)
                    self.assertAlmostEqual(after_x-x,2*(after_y-y))
                    with patch('navigation.line') as stroke:
                        player_marker(game,view)
                    self.assertEqual(stroke.call_args.args[:4], (after_x,after_y,after_x,after_y))

    def test_map_keeps_remote_room_power_and_reverts_unsaved_changes_on_death(self):
        from navigation import contains
        game = self.game
        game.enter('shock',*game.respawn_position('shock'))
        world = game.player.world
        def center(rect):
            l,b,r,t = rect
            return (l+r)/2, (b+t)/2
        def is_air(point):
            return any(contains(rect,*point) for rect in game.world_for_map('shock').passages)
        gate = center(world.power_gate)
        self.assertFalse(is_air(gate))
        old_walls = world.walls
        world.activate_power(*world.power_node,1)
        bridge = center(next(w for w in world.walls if w not in old_walls))
        game.update(1/120)
        cache = next(d for d in ROOMS['shock'].doors if d.bonus)
        for remote in (False,True):
            if remote:
                game.enter('hub',*game.respawn_position('hub'))
            self.assertTrue(is_air(gate))
            self.assertFalse(is_air(bridge))
            self.assertTrue(game.door_open(cache,'shock'))
        game.respawn()
        self.assertFalse(is_air(gate))
        self.assertTrue(is_air(bridge))
        self.assertFalse(game.door_open(cache,'shock'))

    def test_temporary_walls_and_security_gate_change_the_mapped_air(self):
        from navigation import contains
        game = self.game
        game.enter('tail_boss',780)
        world = game.player.world
        empty = world.passages
        self.assertTrue(game.combat.spawn_chain_wall())
        l,b,r,_ = game.combat.chain_walls[0]['bounds']
        point = ((l+r)/2,b+10)
        def free():
            return any(contains(rect,*point) for rect in world.passages)
        self.assertTrue(free())
        game.combat.update_chain_walls(.12)
        self.assertFalse(free())
        game.combat.cancel_chain_skills(clear_walls=True)
        self.assertEqual(world.passages,empty)
        self.assertTrue(free())
        game.enter('shadow',*game.respawn_position('shadow'))
        world = game.player.world
        l,b,r,t = world.sensor_gate
        point = ((l+r)/2,(b+t)/2)
        self.assertFalse(free())
        world.update_sensor(True,game.player.get_bb())
        self.assertTrue(free())
        world.update_sensor(False,game.player.get_bb())
        self.assertFalse(free())

    def test_map_selects_rooms_and_explains_locked_travel(self):
        import pico2d as p
        from types import SimpleNamespace
        from navigation import POINTS, warp_reason

        game = self.game
        press = lambda key: game.event(SimpleNamespace(type=p.SDL_KEYDOWN, key=key))
        press(p.SDLK_m)
        self.assertTrue(game.map_open)
        press(p.SDLK_RIGHT)
        self.assertEqual(game.selected_room, 'outer')
        x, y = POINTS['tail_cache']
        game.event(SimpleNamespace(type=p.SDL_MOUSEBUTTONDOWN, button=p.SDL_BUTTON_LEFT,
                                   x=x, y=719-y))
        self.assertEqual(game.selected_room, 'tail_cache')
        self.assertTrue(warp_reason(game,'tail_cache'))
        press(p.SDLK_RETURN)
        self.assertEqual(game.room_id, 'start')
        press(p.SDLK_ESCAPE)
        self.assertFalse(game.map_open)

    def test_atlas_links_and_door_clicks_use_the_actual_portal_feet(self):
        import navigation as nav
        game = self.game
        with (patch('navigation.box'), patch('navigation.player_marker'),
              patch('navigation.draw_room'), patch('navigation.draw_link') as links):
            nav.draw_atlas(game)
        expected = []
        for key,spec in ROOMS.items():
            for door in spec.doors:
                point = nav.ATLAS_VIEWS[key].point(door.x,door.y)
                self.assertEqual(nav.pick_room(game,*map(round,point)),key,(key,door.to))
                if door.forward:
                    back = next(d for d in ROOMS[door.to].doors if d.to == key)
                    expected.append((point,nav.ATLAS_VIEWS[door.to].point(back.x,back.y)))
        self.assertCountEqual([call.args[:2] for call in links.call_args_list],expected)

    def test_direction_keys_can_select_every_room_from_every_region(self):
        from navigation import direction_room
        for start in ROOMS:
            reachable = {start}
            queue = [start]
            for key in queue:
                for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                    target = direction_room(key,dx,dy)
                    if target not in reachable:
                        reachable.add(target)
                        queue.append(target)
            self.assertEqual(reachable,set(ROOMS),start)

    def test_region_mechanics_and_detector(self):
        game = self.game
        for name in REGIONS:
            game.enter(name,155)
            world = game.player.world
            if name == 'shadow':
                game.player.x,game.player.y = world.scanners[0]
                game.player.x += 90
                game.player.y -= 55
                self.assertTrue(world.detected(game.player))
                game.combat.cloak = 1.
                shield = game.combat.shield
                game.update(1/120)
                self.assertEqual(game.combat.shield,shield)
            elif name == 'tail':
                self.assertGreater(len(world.anchors),1)
            elif name == 'gauntlet':
                self.assertIn(world.fragile_wall,world.walls)
            elif name == 'shock':
                world.activate_power(*world.power_node,1)
                self.assertNotIn(world.power_gate,world.walls)
                from floorplan import PLANS
                plan = PLANS[name]
                self.assertIn((*plan.world(1062,886),*plan.world(1196,882)),world.walls)

