"""DELVE dungeon plan, shared by the sketch generator and the scene. Units are grid cells (1 cell = 1.5 m).

x grows to the east, y to the north. Rooms are (x0, y0, x1, y1) with exclusive maxima.
"""
GW, GH = 28, 26
ROOMS = {
    "stairs": (0, 4, 2, 6),
    "entry": (2, 2, 8, 8),
    "trap": (8, 4, 14, 6),
    "hall": (14, 1, 22, 9),
    "gate": (17, 9, 19, 12),
    "lava": (12, 12, 24, 18),
    "door": (17, 18, 19, 19),
    "vault": (14, 19, 22, 25),
}
ORDER = ["stairs", "entry", "trap", "hall", "gate", "lava", "door", "vault"]
# camera path through the dungeon (cell coordinates of the centre line)
PATH = [(-2.5, 5.0), (2.0, 5.0), (8.0, 5.0), (14.0, 5.0), (16.6, 5.0), (18.0, 6.4), (18.0, 9.0), (18.0, 12.0),
        (18.0, 18.0), (18.0, 19.5), (18.0, 22.3)]
PILLARS = [(16.0, 3.0), (20.0, 3.0), (16.0, 7.0), (20.0, 7.0)]
BRAZIERS = [(15.0, 2.0), (21.0, 2.0), (15.2, 23.8), (20.8, 23.8)]
LAVA = (12, 14, 24, 16)  # channel inside the lava room
BRIDGE = (17, 14, 19, 16)
PLATE = (9.4, 4.0, 10.6, 6.0)
BLADE_X = 11.6
SPIKES = (12.4, 4.0, 13.4, 6.0)
PORTCULLIS_Y = 10.2
DOOR_Y = 18.5
PEDESTAL = (18.0, 23.6)
CHESTS = [(15.6, 23.2, 0.5), (20.4, 23.2, -0.5), (15.2, 20.6, 1.2)]
COIN_PILES = [(15.2, 24.2, 1.5, 0.75), (20.8, 24.2, 1.5, 0.8), (18.0, 24.4, 1.9, 0.95), (14.9, 21.4, 1.0, 0.45),
              (21.1, 21.2, 1.1, 0.5), (16.4, 23.9, 1.0, 0.5), (19.6, 23.9, 1.0, 0.5)]
# torches: (x, y, facing) on wall faces; facing is the direction the torch points to (into the room)
TORCHES = [
    (2.0, 3.0, "E"), (2.0, 7.0, "E"), (5.0, 8.0, "S"), (5.0, 2.0, "N"), (8.0, 7.2, "W"), (8.0, 2.8, "W"),
    (10.0, 6.0, "S"), (12.8, 4.0, "N"),
    (14.0, 2.0, "E"), (14.0, 8.0, "E"), (22.0, 2.5, "W"), (22.0, 7.5, "W"), (16.0, 1.0, "N"), (20.0, 1.0, "N"), (15.2, 9.0, "S"), (20.8, 9.0, "S"),
    (17.0, 11.2, "E"), (19.0, 9.8, "W"),
    (12.0, 13.0, "E"), (24.0, 13.0, "W"), (12.0, 17.0, "E"), (24.0, 17.0, "W"), (14.5, 12.0, "N"), (21.5, 12.0, "N"), (14.5, 18.0, "S"), (21.5, 18.0, "S"),
    (14.0, 20.5, "E"), (22.0, 20.5, "W"), (14.0, 23.5, "E"), (22.0, 23.5, "W"), (16.0, 25.0, "S"), (20.0, 25.0, "S"),
]
BARRELS = [(2.7, 2.7), (3.5, 2.6), (2.7, 3.5), (7.3, 7.3), (14.7, 8.3), (21.3, 0.7 + 1.0)]
CRATES = [(7.2, 2.8, 0.2), (6.4, 2.7, -0.3), (7.3, 3.6, 0.6), (2.8, 7.2, 0.4), (21.2, 8.2, 0.1), (20.4, 8.3, 0.5)]


def floor_cells():
    cells = set()
    for name, (x0, y0, x1, y1) in ROOMS.items():
        for x in range(x0, x1):
            for y in range(y0, y1):
                cells.add((x, y))
    return cells


def room_of(x, y):
    for name in ORDER:
        x0, y0, x1, y1 = ROOMS[name]
        if x0 <= x < x1 and y0 <= y < y1:
            return name
    return None


def wall_edges():
    """Edges between a floor cell and solid rock: (x, y, dir) with dir in N,S,E,W = side of the floor cell."""
    cells = floor_cells()
    out = []
    for (x, y) in sorted(cells):
        for d, (dx, dy) in (("E", (1, 0)), ("W", (-1, 0)), ("N", (0, 1)), ("S", (0, -1))):
            if (x + dx, y + dy) not in cells:
                if (x, y, d) == (0, 4, "W") or (x, y, d) == (0, 5, "W"):
                    continue  # the stair opening to the outside
                out.append((x, y, d))
    return out
