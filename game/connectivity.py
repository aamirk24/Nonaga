from game.board import neighbours


def is_board_connected(board):
    """
    Returns True if all occupied cells form one connected component.
    """

    occupied = [
        (r, c)
        for r in range(board.height())
        for c in range(board.width())
        if board.is_valid_position(r, c)
        and board.get_cell(r, c) == 1
    ]

    if not occupied:
        return True

    visited = set()
    stack = [occupied[0]]

    while stack:
        r, c = stack.pop()

        if (r, c) in visited:
            continue

        visited.add((r, c))

        for nr, nc in neighbours(board, r, c):
            if board.get_cell(nr, nc) == 1:
                stack.append((nr, nc))

    return len(visited) == len(occupied)