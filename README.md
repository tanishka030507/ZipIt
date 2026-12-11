# Zip Solver: Cost Function

A cost function that guides a search algorithm to solve **Zip** puzzles: draw one continuous path through a grid that visits the numbers in order (1, 2, 3, ...) and fills every cell exactly once, without crossing walls.

The search algorithm decides *which states to explore*. This cost function decides *how promising each state is*. It does two jobs:

1. **Prune dead states early.** If a partial path can provably never be completed, it returns a huge cost (`DOOMED = 10**9`) so the search drops it immediately.
2. **Rank the live states.** For states that might still work, it returns a heuristic score (lower is better) that favours paths likely to finish.

A solved state returns `-DOOMED`, so it always sorts first.

## Repository layout

| File | Purpose |
|------|---------|
| `search-2.py` | The `Cost` class (team name `my_team`), which is the whole submission |
| `helpers` | Provided by the framework: `CostFunction` base class and the puzzle `state` object |

## How it works

### 1. Board caching

Everything that never changes during one puzzle (grid size, neighbour lists, where each number sits, edge cells, checkerboard colour of each cell) is computed once in `_learn_board` and reused on every call. Each call then only does work that depends on the current path.

### 2. Dead-state detection

Checks run from cheapest to most expensive, and the first failure returns `DOOMED`:

| Check | Why the state is dead |
|-------|-----------------------|
| **Early finish** | The head already reached the final number's cell with cells still empty. |
| **Degree scan** | An empty cell needs at least 2 open sides to be passed through (the final cell needs 1). |
| **Dead-end neighbours** | The head has no empty neighbour, or two or more neighbours that each have only one way out. |
| **Articulation points** | The head splits the empty space into separate pieces, or a region hanging off one "door" cell doesn't contain the final cell, has its numbers out of order, or fails the colour-balance test below. |
| **Reachability** | Some empty cells can't be reached from the head. |
| **Forced-move propagation** | Cells with exactly as many open sides as they need force those edges. The forced edges are propagated, and the state is dead if this closes a loop, puts numbers out of order on a chain, or joins the head to the end too early. |
| **Number connectivity** | Two consecutive numbers can't be joined through number-free space. |

The colour-balance test uses the checkerboard pattern: a path alternates between light and dark cells, so a region that must be entered and filled in one go needs a matching count of each colour.

### 3. Scoring live states

If nothing proves the state dead, the cost is:

```
cost =  5  * empty_cells
     + 40  * room                      # free space next to the head
     + 80  * |pace|                    # how far filling progress is from number progress
     +  8  * distance(head, last number reached)
     +  6  * distance(head, next number)
     - small bonuses (head has one tight neighbour, head on the edge, closer to the final cell)
```

`pace` compares how much of the grid is filled with how many numbers have been reached, so the search is nudged to fill the board at the same rate it collects numbers. Distances are Manhattan distances.

## Usage

The class plugs into the framework's search through the `CostFunction` interface:

```python
from search_2 import Cost   # adjust the import to match your file name

cost_fn = Cost()
score = cost_fn.cost(state)   # lower = more promising; >= 10**9 = dead end
```

Run it through the framework's own runner or test harness. *(Add the exact command here, for example `python run.py --cost my_team`.)*

## Design notes

- The cost function uses only the board's geometry and the current path. It never uses stored solutions.
- Cost is roughly linear in the number of cells per call, using flat arrays and an iterative (non-recursive) Tarjan pass for speed.
- Pruning is conservative: it only returns `DOOMED` when a state is provably unsolvable, so it never throws away a state that could still lead to a solution.

## Team

**my_team**: *add member names here.*
