"""Transient explanations for newly acquired exploration mechanics."""

from collections import deque

import ui_art as ui
from characters import CHARACTERS

EXPLANATIONS = {
    'chain': 'J를 눌러 앞에 벽을 세우고 누름쇠를 작동시키세요.',
    'tail': '고리를 향해 I를 누르면 사슬을 타고 건너갑니다.',
    'gauntlet': '금이 간 벽 앞에서 K를 눌러 벽을 부수세요.',
    'shadow': 'I로 은신하면 2.5초 동안 감지선을 통과할 수 있습니다.',
    'shock': '전극 가까이에서 K를 누르면 전원이 켜집니다.',
    'travel': '완료한 구역에서 M을 눌러 목적지를 고르고 Enter로 이동하세요.',
}
PORTRAITS = {character.name: i for i, character in enumerate(CHARACTERS)}
SECONDS = 5.0


class MechanicTips:
    """Only acquisition events enqueue tips. Never write a separate tutorial save."""

    def __init__(self, known=()):
        self.known = set(known)
        self.queue = deque()
        self.remaining = 0.0

    def acquire(self, name):
        if name in self.known or name not in EXPLANATIONS:
            return
        self.known.add(name)
        self.queue.append(name)
        if len(self.queue) == 1:
            self.remaining = SECONDS

    def update(self, dt):
        if self.queue:
            self.remaining -= dt
            if self.remaining <= 1e-9:
                self.queue.popleft()
                self.remaining = SECONDS if self.queue else 0.0

    def draw(self, font):
        if not self.queue:
            return
        name = self.queue[0]
        line = EXPLANATIONS[name]
        portrait = PORTRAITS.get(name)
        inset = 72 if portrait is not None else 24
        width = sum(20 if ord(c) > 255 else 6 if c == ' ' else 10 for c in line)
        left = (1280 - width - inset - 24) // 2
        ui.panel(left, 628, 1280 - left, 696, 'selected')
        if portrait is not None:
            ui.portrait(portrait, left + 38, 662, 44)
        font.draw(left + inset, 662, line, ui.IVORY)
