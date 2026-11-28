"""Walkable rectangles traced in the supplied 1672 x 941 floor plan (y down)."""
from dataclasses import dataclass, field
from functools import cached_property
import settings as s


def open_rectangles(bounds, walls):
    """Return the empty space inside a room, cut from its current solid boxes."""
    left, bottom, right, top = bounds
    solids = [(max(left, l), max(bottom, b), min(right, r), min(top, t))
              for l, b, r, t in walls if l < right and r > left and b < top and t > bottom]
    xs = sorted({left, right, *(x for l, _, r, _ in solids for x in (l, r))})
    result = []
    previous = {}
    for l, r in zip(xs, xs[1:]):
        spans = sorted((b, t) for x, b, end, t in solids if x <= l < end)
        floor = bottom
        current = {}
        for b, t in [*spans, (top, top)]:
            if floor < b:
                span = (floor, b)
                if span in previous:
                    index = previous[span]
                    result[index] = (result[index][0], floor, r, b)
                else:
                    index = len(result)
                    result.append((l, floor, r, b))
                current[span] = index
            floor = max(floor, t)
        previous = current
    return tuple(result)


@dataclass
class Plan:
    halls: tuple
    scale: float = 9
    xscale: float = 0
    ledges: list = field(default_factory=list)

    @cached_property
    def bounds(self):
        return (min(r[0] for r in self.halls),min(r[1] for r in self.halls),
                max(r[2] for r in self.halls),max(r[3] for r in self.halls))

    def world(self,x,y):
        return (round(180+(x-self.bounds[0])*(self.xscale or self.scale)),
                round(s.GROUND_Y+(self.bounds[3]-y)*self.scale))

    def paper(self,x,y):
        return (self.bounds[0]+(x-180)/(self.xscale or self.scale),
                self.bounds[3]-(y-s.GROUND_Y)/self.scale)

    @cached_property
    def world_bounds(self):
        left, top, right, bottom = self.bounds
        return (*self.world(left, bottom), *self.world(right, top))

    @cached_property
    def walls(self):
        # Complement the union column-by-column, merging overlapping passages.
        l,top,r,bottom = self.bounds
        xs = sorted({x for a,b,c,d in self.halls for x in (a,c)})
        blocks = [(l-25,top-24,l,bottom),(r,top-24,r+25,bottom)]
        for a,c in zip(xs,xs[1:]):
            ceiling = top-24
            for b,d in sorted((b,d) for x,b,u,d in self.halls if x<=a<c<=u):
                if b>ceiling:
                    blocks.append((a,ceiling,c,b))
                ceiling = max(ceiling,d)
            if ceiling < bottom:
                blocks.append((a,ceiling,c,bottom))
        return tuple((*self.world(a,d),*self.world(c,b)) for a,b,c,d in blocks+self.ledges)



    @cached_property
    def passages(self):
        return open_rectangles(self.world_bounds, self.walls)

    @cached_property
    def standing_floors(self):
        # A floor can cross several wall boxes and run under different ceilings.
        # Join its headroom first, then leave space for the full standing body.
        levels = {}
        for left, floor, right, ceiling in self.passages:
            if ceiling-floor >= s.COLLISION_HEIGHT:
                levels.setdefault(floor, []).append((left, right))
        floors = []
        half = s.COLLISION_WIDTH // 2
        for floor, spans in levels.items():
            joined = []
            for left, right in sorted(spans):
                if joined and joined[-1][1] == left:
                    joined[-1] = (joined[-1][0], right)
                else:
                    joined.append((left, right))
            floors.extend((left+half, floor, right-half) for left, right in joined
                          if right-left >= s.COLLISION_WIDTH)
        return tuple(floors)

    def landing(self, x, y):
        """Closest supported foot position to a point on the source drawing."""
        px, py = self.world(x, y)
        points = ((max(left, min(px, right)), floor) for left, floor, right in self.standing_floors)
        return min(points, key=lambda pos: (pos[0]-px)**2 + (pos[1]-py)**2)


PLANS = {
    'start':Plan(((82,526,152,558),(111,452,218,519),(152,481,272,571),
                  (215,499,296,532),(123,510,170,549))),
    'outer':Plan(((298,506,394,532),(337,521,416,573),(391,533,453,573),
                  (434,503,550,573),(516,504,553,573))),
    'hub':Plan(((555,505,835,534),(642,463,784,573),(705,431,733,476),
                (684,570,716,595),(738,568,769,598),(828,505,950,534),(929,461,956,534))),
    'chain':Plan(((704,358,733,430),(690,348,768,373),(496,345,754,373),
                  (357,248,393,373),(292,320,491,373),(358,250,470,276),
                  (431,224,556,256),(525,246,556,303),(525,277,653,303),
                  (622,251,653,359),(395,273,430,373),(473,333,629,373),
                  (621,157,654,252),(624,157,700,192),(675,113,733,192),
                  (704,122,733,367),(697,110,799,140),(743,85,810,140),
                  (750,138,770,305),(750,299,833,326),(795,250,832,322),
                  (810,250,905,278),(825,204,851,264),(838,203,936,229),
                  (677,185,695,348),(750,317,768,373))),
    'tail':Plan(((928,346,958,460),(930,347,1071,371),(1022,254,1065,367),
                 (1030,255,1120,289),(1093,198,1120,289),(1096,199,1226,227),
                 (1151,173,1227,227),(1201,123,1230,227),(1210,123,1317,156),
                 (1293,99,1419,126),(1291,117,1318,201),(1394,119,1420,202),
                 (1404,124,1479,149),(1361,178,1398,330),(1292,278,1396,330),
                 (1293,199,1315,308),(1199,266,1295,296),(1080,305,1234,334),
                 (1203,286,1234,323),(1074,299,1100,371),(1062,348,1090,371))),
    'gauntlet':Plan(((842,506,947,531),(866,541,1035,577),(929,518,958,577),
                     (1007,490,1037,610),(1007,492,1107,523),(1076,433,1107,605),
                     (1092,434,1174,462),(1148,447,1174,511),(1150,477,1249,511),
                     (1224,433,1250,610),(1233,433,1285,461),(1030,581,1229,610),
                     (1112,535,1154,603),(1231,548,1327,610))),
    'shadow':Plan(((541,661,710,692),(541,675,620,738),
                   (442,714,572,738),(534,728,566,853),(438,831,561,853),
                   (404,660,434,853),(378,833,540,853),(267,641,375,686),
                   (291,662,431,686),(145,714,240,751),
                   (144,723,185,824),(146,795,308,824),(281,816,400,853),
                   (283,794,301,832),(384,692,425,853),(167,818,190,890),
                   (168,865,275,890),(284,826,375,853),(183,765,303,807),(252,733,394,789),
                   (312,704,394,807),(174,834,271,888),(454,812,521,853))),
    'shock':Plan(((741,665,843,689),(838,662,871,725),
                  (847,699,877,827),(849,702,1035,723),(875,729,896,827),
                  (881,797,1006,827),(889,823,1047,850),(985,758,1011,847),
                  (991,753,1217,780),(1158,759,1212,890),(1044,860,1209,890),
                  (1200,753,1249,780),(1007,679,1141,710),
                  (1118,704,1137,740),(1126,739,1192,763),(1164,715,1185,747))),
}
# Alternating landings in vertical shafts keep the ascent possible with the base kit.
PLANS['start'].ledges.extend(((158,553,181,556),(196,541,216,544),(250,550,266,553)))
PLANS['outer'].ledges.extend(((341,550,359,553),(372,544,390,547),(502,555,521,558)))
PLANS['hub'].ledges.extend(((645,550,670,553),(691,522,715,525),(658,495,682,498),
                            (705,462,717,465),(928,492,939,495)))
PLANS['tail'].ledges.extend(((928,442,940,445),(947,424,958,427),(928,406,940,409),
                             (947,388,958,391),(1109,327,1131,330),(1161,325,1178,328)))
PLANS['chain'].ledges.extend(((704,411,715,414),(722,392,733,395),(704,373,715,376)))
PLANS['gauntlet'].ledges.extend(((1162,601,1184,604),(1199,600,1218,603)))
# Roof the supply alcove. The upper hall remains open before SHADOW is unlocked.
PLANS['shadow'].ledges.append((572,692,620,696))
# Arena and supply-room interiors keep their own room IDs and save records.
for name, arena, niche in (
    ('chain',(819,51,964,149),(439,225,505,251)),
    ('tail',(1489,65,1631,162),(1318,293,1393,328)),
    ('gauntlet',(1296,415,1466,529),(1150,478,1191,505)),
    ('shadow',(580,757,700,850),(539,664,615,688)),
    ('shock',(1257,722,1390,821),(913,800,1004,828)),
):
    PLANS[name+'_boss'] = Plan((arena,),9,18)
    PLANS[name+'_cache'] = Plan((niche,),14,18)

# The hangar's surviving column gives CHAIN a perch for its leaping slam.
PLANS['chain_boss'].ledges.append((934,117,941,149))

# Foot positions in the drawing, one per side of each connection.
LINKS = (
 ('start','outer',(285,532),(310,532)), ('outer','hub',(539,572),(570,534)),
 ('hub','chain',(716,462),(719,430)), ('hub','tail',(942,493),(941,460)),
 ('hub','gauntlet',(851,533),(852,531)), ('hub','shadow',(699,595),(697,689)),
 ('hub','shock',(753,598),(753,688)),
 ('chain','chain_boss',(800,138),(829,149)), ('tail','tail_boss',(1469,149),(1500,162)),
 ('gauntlet','gauntlet_boss',(1272,461),(1309,529)), ('shadow','shadow_boss',(554,851),(595,850)),
 ('shock','shock_boss',(1238,780),(1270,821)),
 ('chain','chain_cache',(470,256),(450,251)), ('tail','tail_cache',(1373,330),(1330,328)),
 ('gauntlet','gauntlet_cache',(1162,511),(1161,505)), ('shadow','shadow_cache',(585,738),(551,688)),
 ('shock','shock_cache',(987,850),(927,828)),
)

