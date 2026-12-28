"""Proven-optimal solver for files of 4x4 sliding 15-puzzles.

Search: A* over packed boards (four bits per cell), with the open set
kept as buckets indexed first by f = g + h and then by h.  Within one
f, the smallest h (deepest node) is expanded first, which reaches a
goal with far fewer expansions than a plain FIFO tie-break.

Bound: additive pattern databases.  The fifteen tiles are split, in
five different ways, into three disjoint groups of five.  For a group,
tables.txt stores, for every placement of its five tiles (base-16 index
by cell), how much the group's exact abstract cost exceeds its plain
Manhattan sum.  The abstract cost is the fewest moves of the group's
own tiles that bring them home while other tiles move for free and the
blank starts wherever helps most; it was computed offline by 0-1 BFS
over (blank, five tiles) and then minimised over the blank cell.

For one partition, Manhattan distance plus the three groups' stored
excesses is a lower bound on the true remaining moves: the groups are
disjoint, so each real move is charged to exactly one group and the
sum cannot overshoot.  Reading a partition on the transposed board
(the goal is transpose-symmetric) gives a second bound from the same
tables, so five partitions yield ten admissible bounds and h is their
maximum.  Because the blank minimisation can make h inconsistent, a
board reached again with fewer moves is reopened; a board reached
with more moves than before is dropped.  The first goal expanded
therefore has the fewest possible moves, proven by the search itself.

tables.txt is base64 text of one lzma stream holding fifteen 1 MiB
diff tables (five partitions x three groups), unpacked once per run.
Standard library only; no network, no other language.
"""

import base64
import lzma
import os
import sys

# Five ways to split tiles 1..15 into three disjoint groups of five.
PARTITIONS = (
    ((1, 2, 3, 6, 7), (4, 8, 12, 11, 10), (5, 9, 13, 14, 15)),
    ((1, 2, 5, 9, 13), (3, 4, 7, 8, 12), (6, 10, 11, 14, 15)),
    ((1, 2, 5, 6, 10), (3, 4, 7, 8, 11), (9, 13, 14, 15, 12)),
    ((9, 10, 13, 14, 15), (1, 2, 3, 5, 6), (4, 7, 8, 11, 12)),
    ((1, 2, 3, 4, 5), (6, 7, 8, 9, 10), (11, 12, 13, 14, 15)),
)

# Neighbour cells of each cell (up, down, left, right where they exist).
NEIGHBOURS = tuple(
    tuple(
        q
        for q in (p - 4 if p > 3 else -1, p + 4 if p < 12 else -1,
                  p - 1 if p % 4 else -1, p + 1 if p % 4 < 3 else -1)
        if q >= 0
    )
    for p in range(16)
)

# MANHATTAN[tile][cell]: grid distance from cell to the tile's home.
MANHATTAN = tuple(
    tuple(
        abs(cell // 4 - (tile - 1) // 4) + abs(cell % 4 - (tile - 1) % 4)
        if tile else 0
        for cell in range(16)
    )
    for tile in range(16)
)

TRANSPOSE = tuple((p % 4) * 4 + p // 4 for p in range(16))
SHIFT = tuple(4 * p for p in range(16))


def unpack_tables():
    """Return the fifteen diff tables as a list of bytes objects."""
    root = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(root, "tables.txt"), "rb") as handle:
        blob = lzma.decompress(base64.b64decode(handle.read()))
    size = 16 ** 5
    return [blob[i * size:(i + 1) * size] for i in range(15)]


TABLES = unpack_tables()

# Ten partition instances: each partition as written and transposed.
# A flat group number is instance * 3 + group.  GROUP_TILES[g] lists
# (tile, digit shift, transposed?) for the group's five tiles, and
# TILE_GROUPS[tile] lists (flat group, digit shift, transposed?) for
# every instance the tile belongs to (exactly one group per instance).
GROUP_TILES = []
GROUP_TABLE = []
TILE_GROUPS = [[] for _ in range(16)]
for base_no, partition in enumerate(PARTITIONS):
    for transposed in (0, 1):
        for group_no, tiles in enumerate(partition):
            flat = len(GROUP_TILES)
            GROUP_TABLE.append(TABLES[base_no * 3 + group_no])
            members = []
            for digit, tile in enumerate(tiles):
                real_tile = TRANSPOSE[tile - 1] + 1 if transposed else tile
                TILE_GROUPS[real_tile].append((flat, 4 * digit, transposed))
                members.append((real_tile, 4 * digit, transposed))
            GROUP_TILES.append(tuple(members))

# MOVE[(blank << 8) | (source << 4) | tile] precomputes everything a
# slide of `tile` from `source` into `blank` changes: the Manhattan
# delta, then for each of the ten instances the flat group touched,
# the change to that group's base-16 index, and its diff table.  A
# group's index digit for the moving tile goes from its old cell to
# the blank cell (transposed cells for a transposed instance).
MOVE = [None] * 4096
for blank in range(16):
    for source in NEIGHBOURS[blank]:
        for tile in range(1, 16):
            fields = [MANHATTAN[tile][blank] - MANHATTAN[tile][source]]
            for flat, shift, transposed in TILE_GROUPS[tile]:
                step = (TRANSPOSE[blank] - TRANSPOSE[source]
                        if transposed else blank - source)
                fields += (flat, step << shift, GROUP_TABLE[flat])
            MOVE[(blank << 8) | (source << 4) | tile] = tuple(fields)


def optimal_moves(board):
    """Fewest single-tile slides solving one board (16 ints, 0=blank)."""
    position = [0] * 16
    packed = 0
    manhattan = 0
    for cell, tile in enumerate(board):
        position[tile] = cell
        packed |= tile << SHIFT[cell]
        manhattan += MANHATTAN[tile][cell]
    if manhattan == 0:
        return 0

    # Initial group indices and, per instance, the summed diff excess.
    index = [0] * 30
    excess = [0] * 10
    for flat, members in enumerate(GROUP_TILES):
        code = 0
        for tile, shift, transposed in members:
            cell = position[tile]
            code |= (TRANSPOSE[cell] if transposed else cell) << shift
        index[flat] = code
        excess[flat // 3] += GROUP_TABLE[flat][code]

    # buckets[f][h]: stack of nodes; floor[f]: least h worth scanning.
    # Node = (packed, blank, g, manhattan, excess0..excess9, index,
    # previous blank cell).  The previous cell bars the undo move.
    buckets = [None] * 220
    floor = [128] * 220
    h_start = manhattan + max(excess)
    first_row = [[] for _ in range(128)]
    buckets[h_start] = first_row
    first_row[h_start].append(
        (packed, position[0], 0, manhattan, *excess, index, -1))
    floor[h_start] = h_start
    current_f = h_start

    seen = {packed: 0}          # packed board -> fewest g reached with
    seen_get = seen.get
    neighbours = NEIGHBOURS
    move_table = MOVE

    while True:
        # Advance to the next non-empty bucket, smallest f then h.
        while True:
            row = buckets[current_f]
            if row is not None:
                h = floor[current_f]
                while h < 128 and not row[h]:
                    h += 1
                floor[current_f] = h
                if h < 128:
                    break
            current_f += 1
        (packed, blank, g, manhattan,
         e0, e1, e2, e3, e4, e5, e6, e7, e8, e9,
         index, previous) = row[h].pop()
        if seen_get(packed, 999) < g:
            continue            # a cheaper route to this board won
        if manhattan == 0:
            return g            # goal expanded: g is proven optimal
        child_g = g + 1
        move_base = blank << 8
        blank_shift = SHIFT[blank]
        for source in neighbours[blank]:
            if source == previous:
                continue
            source_shift = SHIFT[source]
            tile = (packed >> source_shift) & 15
            child = packed ^ (tile << source_shift) ^ (tile << blank_shift)
            if seen_get(child, 999) <= child_g:
                continue
            (delta,
             g0, d0, t0, g1, d1, t1, g2, d2, t2,
             g3, d3, t3, g4, d4, t4, g5, d5, t5,
             g6, d6, t6, g7, d7, t7, g8, d8, t8,
             g9, d9, t9) = move_table[move_base | (source << 4) | tile]
            child_manhattan = manhattan + delta
            # Refresh each instance's excess for the one group the
            # moving tile belongs to in that instance.
            old = index[g0]; new = old + d0; c0 = e0 + t0[new] - t0[old]
            old = index[g1]; new = old + d1; c1 = e1 + t1[new] - t1[old]
            old = index[g2]; new = old + d2; c2 = e2 + t2[new] - t2[old]
            old = index[g3]; new = old + d3; c3 = e3 + t3[new] - t3[old]
            old = index[g4]; new = old + d4; c4 = e4 + t4[new] - t4[old]
            old = index[g5]; new = old + d5; c5 = e5 + t5[new] - t5[old]
            old = index[g6]; new = old + d6; c6 = e6 + t6[new] - t6[old]
            old = index[g7]; new = old + d7; c7 = e7 + t7[new] - t7[old]
            old = index[g8]; new = old + d8; c8 = e8 + t8[new] - t8[old]
            old = index[g9]; new = old + d9; c9 = e9 + t9[new] - t9[old]
            child_h = child_manhattan + max(
                c0, c1, c2, c3, c4, c5, c6, c7, c8, c9)
            child_f = child_g + child_h
            child_index = index[:]
            child_index[g0] = index[g0] + d0
            child_index[g1] = index[g1] + d1
            child_index[g2] = index[g2] + d2
            child_index[g3] = index[g3] + d3
            child_index[g4] = index[g4] + d4
            child_index[g5] = index[g5] + d5
            child_index[g6] = index[g6] + d6
            child_index[g7] = index[g7] + d7
            child_index[g8] = index[g8] + d8
            child_index[g9] = index[g9] + d9
            seen[child] = child_g
            child_row = buckets[child_f]
            if child_row is None:
                child_row = buckets[child_f] = [[] for _ in range(128)]
            child_row[child_h].append(
                (child, source, child_g, child_manhattan,
                 c0, c1, c2, c3, c4, c5, c6, c7, c8, c9,
                 child_index, blank))
            if child_h < floor[child_f]:
                floor[child_f] = child_h
            if child_f < current_f:
                current_f = child_f


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    names = []
    if os.path.isdir(in_dir):
        names = sorted(n for n in os.listdir(in_dir) if n.endswith(".in"))
    if names:
        with open(os.path.join(in_dir, names[0]), "rb") as handle:
            data = handle.read()
    else:
        # Only for a local sample check; graded runs mount the input.
        data = sys.stdin.buffer.read()
    numbers = list(map(int, data.split()))
    answers = [
        str(optimal_moves(numbers[start:start + 16]))
        for start in range(0, len(numbers), 16)
    ]
    text = "\n".join(answers) + "\n"
    if names:
        os.makedirs(out_dir, exist_ok=True)
        target = os.path.join(out_dir, names[0][:-3] + ".out")
        with open(target, "w", encoding="utf-8") as handle:
            handle.write(text)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
