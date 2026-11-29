import heapq

grid = [
    [1, 5, 2, 1],
    [3, 0, 8, 2],
    [4, 6, 7, 1],
    [2, 3, 5, 2],
]


def heuristic(row, col):
    ROWS = len(grid)
    COLS = len(grid[0])
    best_cell = max(max(row) for row in grid)
    
    steps_left = (ROWS - 1 - row) + (COLS - 1 - col)
    
    return steps_left * best_cell


def maximum_reward():
    """Return the maximum reward that can be collected on a path from the
    top-left corner to the bottom-right corner of the grid."""

    pass # Remove this line


print("Maximum reward:", maximum_reward())
