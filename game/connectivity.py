from game.board import neighbours


def is_board_connected(board):
    """
    Returns True if all occupied cells form one connected component.
    Uses board.occupied_cells when available to avoid rescanning the full grid.
    """
    if hasattr(board, "occupied_cells"):
        occupied = board.occupied_cells
    else:
        occupied = {
            (r, c)
            for r in range(board.height())
            for c in range(board.width())
            if board.is_valid_position(r, c)
            and board.get_cell(r, c) == 1
        }

    if not occupied:
        return True

    start = next(iter(occupied))
    visited = set()
    stack = [start]

    while stack:
        r, c = stack.pop()

        if (r, c) in visited:
            continue

        visited.add((r, c))

        for nr, nc in neighbours(board, r, c):
            if (nr, nc) in occupied and (nr, nc) not in visited:
                stack.append((nr, nc))

    return len(visited) == len(occupied)