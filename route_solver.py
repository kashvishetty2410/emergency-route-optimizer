"""
A* Route Solver for Emergency Response Vehicles
==================================================

Uses A* algorithm with weighted edges to find optimal routes
considering traffic conditions, road closures, and emergencies.

Traffic weights:
    - Clear road:      cost = 1.0
    - Moderate traffic: cost = 2.5
    - Heavy traffic:    cost = 5.0
    - Road closed:      impassable

Heuristic: Manhattan distance (admissible for grid movement).
f(n) = g(n) + h(n) — guarantees optimal path.
"""

import heapq
import random
from dataclasses import dataclass
from typing import Optional
from enum import IntEnum


class CellType(IntEnum):
    ROAD = 0
    BUILDING = 1
    HOSPITAL = 2
    FIRE_STATION = 3
    POLICE_STATION = 4


class TrafficLevel(IntEnum):
    CLEAR = 0
    MODERATE = 1
    HEAVY = 2
    CLOSED = 3


TRAFFIC_COST = {
    TrafficLevel.CLEAR: 1.0,
    TrafficLevel.MODERATE: 2.5,
    TrafficLevel.HEAVY: 5.0,
    TrafficLevel.CLOSED: float('inf'),
}


@dataclass
class RouteState:
    pos: tuple[int, int]
    parent: Optional['RouteState'] = None
    g_cost: float = 0.0
    h_cost: float = 0.0
    f_cost: float = 0.0

    def __hash__(self):
        return hash(self.pos)

    def __eq__(self, other):
        return isinstance(other, RouteState) and self.pos == other.pos

    def __lt__(self, other):
        return self.f_cost < other.f_cost


class CityGrid:
    """City grid with roads, buildings, traffic, and emergency stations."""

    MOVES = [(-1, 0), (1, 0), (0, -1), (0, 1)]

    def __init__(self, rows: int = 20, cols: int = 30):
        self.rows = rows
        self.cols = cols
        self.cells: list[list[int]] = [[CellType.ROAD] * cols for _ in range(rows)]
        self.traffic: list[list[int]] = [[TrafficLevel.CLEAR] * cols for _ in range(rows)]
        self.start: tuple[int, int] | None = None
        self.emergency: tuple[int, int] | None = None

    def is_passable(self, r: int, c: int) -> bool:
        if not (0 <= r < self.rows and 0 <= c < self.cols):
            return False
        if self.cells[r][c] == CellType.BUILDING:
            return False
        if self.traffic[r][c] == TrafficLevel.CLOSED:
            return False
        return True

    def get_cost(self, r: int, c: int) -> float:
        return TRAFFIC_COST[self.traffic[r][c]]

    def manhattan_distance(self, pos: tuple[int, int], goal: tuple[int, int]) -> float:
        return abs(pos[0] - goal[0]) + abs(pos[1] - goal[1])

    def solve_astar(self) -> tuple[bool, list[RouteState], dict]:
        """A* Search for emergency vehicle routing."""
        if not self.start or not self.emergency:
            return False, [], {"reason": "Set start and emergency locations"}

        start_state = RouteState(pos=self.start)
        start_state.h_cost = self.manhattan_distance(self.start, self.emergency)
        start_state.f_cost = start_state.h_cost

        counter = 0
        open_list = [(start_state.f_cost, counter, start_state)]
        closed_set: set[tuple[int, int]] = set()
        g_scores: dict[tuple[int, int], float] = {self.start: 0}
        states_explored = 0
        explored_order: list[tuple[int, int]] = []

        while open_list:
            _, _, current = heapq.heappop(open_list)

            if current.pos in closed_set:
                continue
            closed_set.add(current.pos)
            states_explored += 1
            explored_order.append(current.pos)

            if current.pos == self.emergency:
                path = []
                node = current
                while node:
                    path.append(node)
                    node = node.parent
                path.reverse()
                return True, path, {
                    "states_explored": states_explored,
                    "path_length": len(path) - 1,
                    "total_cost": round(current.g_cost, 1),
                    "explored_order": explored_order,
                }

            for dr, dc in self.MOVES:
                nr, nc = current.pos[0] + dr, current.pos[1] + dc
                if self.is_passable(nr, nc) and (nr, nc) not in closed_set:
                    new_g = current.g_cost + self.get_cost(nr, nc)
                    if (nr, nc) not in g_scores or new_g < g_scores[(nr, nc)]:
                        g_scores[(nr, nc)] = new_g
                        neighbor = RouteState(
                            pos=(nr, nc),
                            parent=current,
                            g_cost=new_g,
                            h_cost=self.manhattan_distance((nr, nc), self.emergency),
                        )
                        neighbor.f_cost = neighbor.g_cost + neighbor.h_cost
                        counter += 1
                        heapq.heappush(open_list, (neighbor.f_cost, counter, neighbor))

        return False, [], {
            "states_explored": states_explored,
            "reason": "No route found — destination unreachable",
            "explored_order": explored_order,
        }

    def clear_all(self):
        self.cells = [[CellType.ROAD] * self.cols for _ in range(self.rows)]
        self.traffic = [[TrafficLevel.CLEAR] * self.cols for _ in range(self.rows)]
        self.start = None
        self.emergency = None

    def generate_city(self, building_density: float = 0.25, traffic_chance: float = 0.15):
        """Generate a realistic city layout with buildings and traffic."""
        self.clear_all()

        for r in range(self.rows):
            for c in range(self.cols):
                # Create building blocks (clustered)
                if r % 3 == 1 and c % 4 in (1, 2):
                    if random.random() < building_density * 2.5:
                        self.cells[r][c] = CellType.BUILDING
                elif random.random() < building_density * 0.3:
                    self.cells[r][c] = CellType.BUILDING

        # Add traffic on roads
        for r in range(self.rows):
            for c in range(self.cols):
                if self.cells[r][c] == CellType.ROAD:
                    rnd = random.random()
                    if rnd < traffic_chance * 0.3:
                        self.traffic[r][c] = TrafficLevel.HEAVY
                    elif rnd < traffic_chance:
                        self.traffic[r][c] = TrafficLevel.MODERATE

        # Add a few road closures
        for _ in range(max(1, self.rows * self.cols // 80)):
            r, c = random.randint(0, self.rows - 1), random.randint(0, self.cols - 1)
            if self.cells[r][c] == CellType.ROAD:
                self.traffic[r][c] = TrafficLevel.CLOSED

        # Place a hospital and fire station
        self._place_station(CellType.HOSPITAL)
        self._place_station(CellType.FIRE_STATION)
        self._place_station(CellType.POLICE_STATION)

    def _place_station(self, station_type: int):
        for _ in range(100):
            r = random.randint(1, self.rows - 2)
            c = random.randint(1, self.cols - 2)
            if self.cells[r][c] == CellType.ROAD and self.traffic[r][c] == TrafficLevel.CLEAR:
                self.cells[r][c] = station_type
                self.traffic[r][c] = TrafficLevel.CLEAR
                return

    def add_traffic_zone(self, center_r: int, center_c: int, radius: int = 3,
                         level: int = TrafficLevel.HEAVY):
        """Add a traffic zone around a point."""
        for r in range(max(0, center_r - radius), min(self.rows, center_r + radius + 1)):
            for c in range(max(0, center_c - radius), min(self.cols, center_c + radius + 1)):
                if self.cells[r][c] == CellType.ROAD:
                    dist = abs(r - center_r) + abs(c - center_c)
                    if dist <= radius:
                        if dist <= radius // 2:
                            self.traffic[r][c] = level
                        elif self.traffic[r][c] < TrafficLevel.MODERATE:
                            self.traffic[r][c] = TrafficLevel.MODERATE
