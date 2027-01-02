"""Hexes in axial coordinates (q, r), as in Territory."""

from collections import deque
from collections.abc import Collection
from math import sqrt

Hex = tuple[int, int]

NEIGHBOURS = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, -1), (-1, 1))


def distance(a: Hex, b: Hex) -> int:
    dq, dr = a[0] - b[0], a[1] - b[1]
    return max(abs(dq), abs(dr), abs(dq + dr))


def plane_position(start: Hex, end: Hex, progress: float) -> tuple[float, float]:
    """A point between two hexes, on a plane where neighbouring hexes are 1 apart."""
    q = start[0] + (end[0] - start[0]) * progress
    r = start[1] + (end[1] - start[1]) * progress
    return q + r / 2, r * sqrt(3) / 2


def find_path(start: Hex, goal: Hex, hexes: Collection[Hex]) -> list[Hex] | None:
    """The shortest way over `hexes`, without `start`, with `goal`. None if there is none.

    Of the equally short ways it takes the one closest to a straight line.
    """

    def off_line(hex_: Hex) -> float:
        # Twice the area of the triangle start - hex - goal.
        return abs((hex_[0] - start[0]) * (goal[1] - start[1]) - (hex_[1] - start[1]) * (goal[0] - start[0]))

    # Searched from the goal, so that each hex learns how far it still has to go.
    left = {goal: 0}
    queue = deque([goal])
    while queue:
        q, r = queue.popleft()
        for dq, dr in NEIGHBOURS:
            near = (q + dq, r + dr)
            if near in hexes and near not in left:
                left[near] = left[q, r] + 1
                queue.append(near)
    if start not in left:
        return None

    path = []
    q, r = start
    while (q, r) != goal:
        closer = [(q + dq, r + dr) for dq, dr in NEIGHBOURS if left.get((q + dq, r + dr)) == left[q, r] - 1]
        q, r = min(closer, key=off_line)
        path.append((q, r))
    return path
