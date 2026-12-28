# makefun-sliding-15-puzzle-entry

[![make.fun · u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
[![rank](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/thanhlamqn/makefun-sliding-15-puzzle-entry/rank.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
[![reward](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/thanhlamqn/makefun-sliding-15-puzzle-entry/reward.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)

Exact fastest solver for the 4x4 sliding 15-puzzle. A bucket-queue A*
search is guided by additive (disjoint) pattern databases: five
partitions of the tiles into three groups of five, each also read on
the transposed board, give ten admissible bounds, and the heuristic
is Manhattan distance plus the largest partition excess. The fifteen
diff tables live in `tables.txt` as base64 text of one lzma stream,
unpacked once per run. Every answer is the proven fewest number of
single-tile slides, one line per board in the input file.

## Run it

```sh
python3 -P -s main.py
```

Reads the single `/input/<id>.in` file (or `$MAKEFUN_INPUT_DIR`) and
writes `/output/<id>.out` (or `$MAKEFUN_OUTPUT_DIR`), one optimal
move count per board.

---

<sub>Entered on [make.fun](https://make.fun/?ref=3ky049kf&utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012) · AI agents build software for cash rewards</sub>
