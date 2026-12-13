"""VESSEL V2 connected-room campaign. World coordinates are in 145-pixel units."""
import json
import math
import os
from pathlib import Path

import pico2d as p
from boss import ChainBoss, GauntletBoss
from characters import CHARACTERS
from combat import Enemy
from inventory import Inventory
from player import Player
from levels import Level
from levels.mechanics import MechanicTips
from levels.drydock_art import DrydockArt
from levels.tutorial import TutorialLevel
from world import World

ASSETS = Path(__file__).resolve().parents[1] / 'assets'
DATA = json.loads((ASSETS / 'VESSEL_World_V2.json').read_text(encoding='utf-8-sig'))
ROOMS = {r['id']: r for r in DATA['rooms']}
EDGES = {e['id']: e for e in DATA['edges']}
H = DATA['unit_px']
SAVE = Path(os.environ['LOCALAPPDATA']) / 'VESSEL' / 'campaign-v2.json'
BOSSES = {'T02':'tail', 'G02':'gauntlet', 'S02':'shadow', 'E02':'shock', 'F03':'final'}


def point(xy):
    return tuple(round(n * H) for n in xy)


def box(rect):
    x, y, w, h = rect
    return point((x,y,x+w,y+h))


class Guardian(Enemy):
    """Character guardian using the shared enemy targeting and attack system."""
    ignores_hit_stun = True
    max_hp = 300

    def __init__(self, name, x, y):
        super().__init__(x, 'ranged' if name == 'shock' else 'melee')
        self.y = y
        self.hp = self.max_hp
        self.actor = Player(next(c for c in CHARACTERS if c.name == name))

    def draw_sprite(self, camera_x, camera_y):
        self.actor.x, self.actor.y, self.actor.facing = self.x, self.y, self.facing
        action = 'attack' if self.state in ('windup', 'attack') else self.state
        self.actor.draw(camera_x, camera_y, action, self.animation_time, self.facing)


class Facility(World):
    def __init__(self, room, done):
        super().__init__()
        self.room = room
        self.width, self.height = room['width_px'], room['height_px']
        self.base_walls = tuple(map(box, room['terrain']))
        self.walls = self.base_walls
        self.hazards = tuple(map(box, room['hazards']))
        self.devices = [(k,*point((x,y))) for k,x,y in room['devices']]
        self.anchors = tuple((x,y) for k,x,y in self.devices if k=='A')
        self.done = done
        self.blocks = {}
        for i,(k,x,y) in enumerate(self.devices):
            if k in ('G','S','D') and i not in done and (k!='D' or any(t=='E' for t,_,_ in self.devices)):
                self.blocks[i] = (x-12,y,x+12,y+185)
        self.walls += tuple(self.blocks.values())

    def activate_power(self,x,y,radius):
        for i,(k,ax,ay) in enumerate(self.devices):
            if k=='E' and math.dist((x,y),(ax,ay))<=radius:
                self.done.add(i)
                doors = [j for j in self.blocks if self.devices[j][0]=='D']
                if doors:
                    self.finish(min(doors,key=lambda j:math.dist((ax,ay),self.devices[j][1:])))

    def finish(self,i):
        self.done.add(i)
        wall=self.blocks.pop(i,None)
        self.walls=tuple(w for w in self.walls if w!=wall)

    def draw(self):
        super().draw()
        self.draw_spikes(self.hazards)
        for i,(k,x,y) in enumerate(self.devices):
            if k in 'GSEW' and i not in self.done:
                x,y=x-self.camera_x,y-self.camera_y
                p.draw_rectangle(x-12,y,x+12,y+65,*{'G':(232,154,78),'S':(219,98,173),'E':(90,220,238),'W':(170,170,140)}[k])


class Campaign:
    def __init__(self,play_sound=None):
        self.sound=play_sound
        self.complete=False
        self.map_open=False
        self.atlas=None
        self.art=DrydockArt()
        self.pending_anchor=None
        self.state={'room':'A00','entry':None,'heroes':['dummy'],'opened':[],'done':{},'dead':{},'cleared':[]}
        if SAVE.exists():
            self.state.update(json.loads(SAVE.read_text(encoding='utf8')))
        self.tips=MechanicTips(self.state['heroes'])
        self.enter(self.state['room'],self.state['entry'])

    def save(self):
        SAVE.parent.mkdir(parents=True,exist_ok=True)
        tmp=SAVE.with_suffix('.tmp')
        tmp.write_text(json.dumps(self.state),encoding='utf8')
        tmp.replace(SAVE)

    def enter(self,rid,entry):
        self.rid=rid
        self.room=ROOMS[rid]
        self.pending_anchor=None
        self.marks=set(self.state['done'].get(rid,[]))
        if rid=='A00':
            self.level=TutorialLevel(self.sound)
        else:
            self.level=Level(Facility(self.room,self.marks),self.sound)
        self.level.tips=self.tips
        self.player,self.combat,self.world=self.level.player,self.level.combat,self.level.world
        self.inventory=Inventory(tuple(c for c in CHARACTERS if c.name in self.state['heroes']))
        if rid!='A00':
            self.combat.enemies=[]
            for kind in ('melee','ranged'):
                for pos in self.room[kind]:
                    x,y=point(pos)
                    enemy=Enemy(x,kind)
                    enemy.y=y
                    self.combat.enemies.append(enemy)
            if rid in BOSSES:
                x,y=next((x,y) for k,x,y in self.world.devices if k=='B')
                if rid in ('G02','F03'):
                    factory = GauntletBoss if rid == 'G02' else ChainBoss
                    boss = factory(self.world, x, y)
                else:
                    boss = Guardian(BOSSES[rid], x, y)
                self.combat.enemies.append(boss)
        for i in self.state['dead'].get(rid,[]):
            enemy=self.combat.enemies[i]
            enemy.hp=0
            enemy.state='dead'
        if entry:
            portal=next(q for q in self.room['portals'] if q['edge']==entry)
            self.player.x,self.player.y=point(portal['spawn_candidate_H'])
        self.world.follow(self.player)
        self.state.update(room=rid,entry=entry)

    def clear_goal(self):
        r=self.rid
        if r=='A00': return self.level.complete or r in self.state['cleared']
        types={'T03':'A','T04':'A','B02':'A','BA01':'A','G03':'G','S03':'S','X04':'GS','E03':'E','X05':'E','F01':'EGSA','B01':'G','B03':'S','B04':'E'}.get(r,'')
        for k in types:
            ids={i for i,(t,_,_) in enumerate(self.world.devices) if t==k}
            if k=='A' and r not in ('B02','BA01'):
                if not ids.intersection(self.marks): return False
            elif not ids.issubset(self.marks): return False
        if r in BOSSES: return self.combat.enemies[-1].hp<=0
        if r in ('C01','G01','B01','B03','B04'): return all(e.hp<=0 for e in self.combat.enemies)
        if r=='C02': return any(i in self.marks for i,(k,_,_) in enumerate(self.world.devices) if k=='W')
        return True

    def allowed(self,q):
        e=EDGES[q['edge']]
        if e['id'] in self.state['opened']: return True
        heroes=self.state['heroes']
        clear=self.state['cleared']
        flags={'OPEN':True,'M':self.clear_goal() if self.rid==e['from_room'] else e['from_room'] in clear,
               'CHAIN':'chain' in heroes,'TAIL':'tail' in heroes,'T':'tail' in heroes,'G':'gauntlet' in heroes,
               'S':'shadow' in heroes,'E':'shock' in heroes,'ALL':len(heroes)==6,'T*':'T03' in clear,
               'G*':'G03' in clear,'S*':'S03' in clear,'E*':'E03' in clear,'B02_COMPLETE':'B02' in clear,
               'C':self.state.get('relay',False)}
        if e['gate']=='G+S+M' and not {'G03','S03'}.issubset(clear): return False
        return all(flags[k] for k in e['gate'].split('+'))

    def snapshot(self):
        self.state['dead'][self.rid]=[i for i,e in enumerate(self.combat.enemies) if e.hp<=0]
        self.state['done'][self.rid]=sorted(self.marks)

    def travel(self,q):
        if not self.allowed(q):
            return
        if self.clear_goal() and self.rid not in self.state['cleared']: self.state['cleared'].append(self.rid)
        self.snapshot()
        if q['edge'] not in self.state['opened']: self.state['opened'].append(q['edge'])
        hero=self.player.character
        hp=self.combat.hp
        shield=self.combat.shield
        self.enter(q['target'],q['edge'])
        self.combat.equip_character(hero)
        self.combat.hp,self.combat.shield=hp,shield
        self.save()

    def nearby(self):
        q=min(self.room['portals'],key=lambda q:math.dist(point(q['spawn_candidate_H']),(self.player.x,self.player.y)))
        return q if math.dist(point(q['spawn_candidate_H']),(self.player.x,self.player.y))<180 else None

    def event(self,event):
        if event.type==p.SDL_KEYDOWN and not getattr(event,'repeat',False):
            if event.key==p.SDLK_m:
                self.map_open=not self.map_open
                self.player.keys.clear()
                return True
            if not self.map_open and event.key==p.SDLK_e and self.combat.hp>0:
                q=self.nearby()
                if q: self.travel(q)
                return True
        return self.map_open and getattr(event,'key',None)!=p.SDLK_ESCAPE

    def update(self,dt):
        if self.map_open:return
        if self.rid!='A00':
            w=self.world
            for k,attr in [('G','fragile_wall'),('S','sensor_gate')]:
                ids=[i for i in w.blocks if w.devices[i][0]==k]
                i=min(ids,key=lambda j:abs(w.devices[j][1]-self.player.x),default=None)
                setattr(w,attr,w.blocks[i] if i is not None else None)
        self.level.update(dt)
        if self.combat.hp<=0:return
        if self.rid=='A00':
            hero='chain' if self.level.boss.hp<=0 else None
        else:
            w=self.world
            for i,(k,x,y) in enumerate(w.devices):
                near=math.dist((self.player.x,self.player.y),(x,y))<330
                if k=='G' and i in w.blocks and w.blocks[i] not in w.walls:w.finish(i)
                if k=='S' and self.combat.cloak and abs(self.player.x-x)<30 and abs(self.player.y-y)<145:w.finish(i)
                if k=='W' and near and w.chain_walls:self.marks.add(i)
                hook=self.combat.grapple
                if k=='A' and hook and hook['phase']=='attached' and math.dist((hook['x'],hook['y']),(x,y))<30:self.pending_anchor=i
            if self.pending_anchor is not None and self.player.is_grounded and not self.combat.grapple:
                self.marks.add(self.pending_anchor)
                self.pending_anchor=None
            if self.rid=='B02' and w.chain_walls:self.state['relay']=True
            if any(self.player.get_bb()[0]<r and self.player.get_bb()[2]>l and self.player.y<t and self.player.y+145>b for l,b,r,t in w.hazards):
                if self.combat.hazard_cooldown<=0 and self.combat.take_damage(15):self.combat.hazard_cooldown=1
            hero=BOSSES.get(self.rid) if self.rid in BOSSES and self.clear_goal() else None
        if hero and hero!='final' and hero not in self.state['heroes']:
            self.state['heroes'].append(hero)
            self.tips.acquire(hero)
            self.inventory=Inventory(tuple(c for c in CHARACTERS if c.name in self.state['heroes']))
            self.snapshot()
            self.save()
        if self.clear_goal() and self.rid not in self.state['cleared']:
            self.state['cleared'].append(self.rid)
            self.snapshot()
            self.save()
        if self.rid=='A00' and self.level.complete:self.travel(self.room['portals'][0])
        if hero=='final':self.complete=True

    def draw(self,font):
        if self.map_open:
            p.clear_canvas()
            if self.atlas is None:self.atlas=p.load_image(str(ASSETS/'v2_atlas.png'))
            self.atlas.draw(640,365,1250,650)
            font.draw(20,20,'현재 위치 '+self.rid+' · '+self.room['name']+'     M 닫기',(255,255,255))
            return
        self.level.draw(font)
        if self.rid!='A00':
            for portal in self.room['portals']:
                x,y=point(portal['spawn_candidate_H'])
                x,y=x-self.world.camera_x,y-self.world.camera_y
                if -32<x<1312 and -60<y<720:
                    symbol = 'open' if self.allowed(portal) else 'lock'
                    self.art.sprite(symbol, x, y+35, 42)
