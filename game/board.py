import numpy as np


class Board:
    """
    21x21 hex-grid board.
    Only the 19 central cells are initially occupied by discs.

    Cell values:
        -1 = invalid / unused by the initial hex shape
         1 = disc exists
         0 = disc removed / empty
    """

    BOARD_SIZE = 21
    CENTER = 10  # (10,10) center

    def __init__(self):
        self.grid = np.full((self.BOARD_SIZE, self.BOARD_SIZE), -1, dtype=int)

        self.last_moved_disc = None

        self._create_central_hex()

        # Cache all coordinates once.
        self.all_positions = [
            (r, c)
            for r in range(self.BOARD_SIZE)
            for c in range(self.BOARD_SIZE)
        ]

        # Cache the structural cells of the initial hex once.
        self.valid_hex_cells = [
            (r, c)
            for r in range(self.BOARD_SIZE)
            for c in range(self.BOARD_SIZE)
            if self.grid[r][c] != -1
        ]

        # Track all currently occupied disc cells.
        self.occupied_cells = {
            (r, c)
            for r in range(self.BOARD_SIZE)
            for c in range(self.BOARD_SIZE)
            if self.grid[r][c] == 1
        }

        # Cache neighbours for every in-bounds coordinate once.
        self.neighbour_map = {
            (r, c): tuple(
                (nr, nc)
                for nr, nc in (
                    step_in_direction(r, c, i)
                    for i in range(6)
                )
                if 0 <= nr < self.BOARD_SIZE and 0 <= nc < self.BOARD_SIZE
            )
            for r in range(self.BOARD_SIZE)
            for c in range(self.BOARD_SIZE)
        }

    # --------------------------------------------------
    # Create 19-disc central hex
    # --------------------------------------------------

    def _create_central_hex(self):
        """
        Creates a radius-2 hex (19 cells)
        centered at (10,10) using offset rows.
        """

        cx = self.CENTER
        cy = self.CENTER
        radius = 2

        for row_offset in range(-radius, radius + 1):
            row = cx + row_offset

            discs_in_row = 5 - abs(row_offset)
            start_col = cy - (discs_in_row // 2)

            for i in range(discs_in_row):
                col = start_col + i
                self.grid[row, col] = 1

    # --------------------------------------------------
    # Dimensions
    # --------------------------------------------------

    def height(self):
        return self.BOARD_SIZE

    def width(self):
        return self.BOARD_SIZE

    # --------------------------------------------------
    # Position Handling
    # --------------------------------------------------

    def is_valid_position(self, row, col):
        return 0 <= row < self.BOARD_SIZE and 0 <= col < self.BOARD_SIZE

    # --------------------------------------------------
    # Disc Handling
    # --------------------------------------------------

    def get_cell(self, row, col):
        """Returns the raw grid value at (row, col): 1 = disc, 0 = empty, -1 = invalid."""
        return self.grid[row][col]

    def set_cell(self, row, col, value):
        """
        Directly sets the raw grid value at (row, col).
        Keeps occupied_cells in sync.
        """
        old_value = self.grid[row][col]
        if old_value == value:
            return

        self.grid[row][col] = value

        pos = (row, col)
        if old_value == 1 and value != 1:
            self.occupied_cells.discard(pos)
        elif old_value != 1 and value == 1:
            self.occupied_cells.add(pos)

    def has_disc(self, row, col):
        return self.grid[row][col] == 1

    def remove_disc(self, row, col):
        if not self.is_valid_position(row, col):
            return
        self.set_cell(row, col, 0)
        self.last_moved_disc = (row, col)

    def add_disc(self, row, col):
        if not self.is_valid_position(row, col):
            return
        self.set_cell(row, col, 1)
        self.last_moved_disc = (row, col)

    def clear_last_moved_disc(self):
        self.last_moved_disc = None


def step_in_direction(row, col, direction_index):
    dr, dc = direction_vectors(row)[direction_index]
    return row + dr, col + dc


# --------------------------------------------------
# Neighbour Logic (Offset Hex)
# --------------------------------------------------

def neighbours(board, row, col):
    if hasattr(board, "neighbour_map"):
        return board.neighbour_map[(row, col)]

    result = []
    for i in range(6):
        r, c = step_in_direction(row, col, i)
        if board.is_valid_position(r, c):
            result.append((r, c))
    return tuple(result)


# --------------------------------------------------
# Extract Direction Vectors
# --------------------------------------------------

def direction_vectors(row):
    even_row_dirs = [
        (-1, -1),  # NW
        (-1,  0),  # NE
        ( 0,  1),  # E
        ( 1,  0),  # SE
        ( 1, -1),  # SW
        ( 0, -1),  # W
    ]

    odd_row_dirs = [
        (-1,  0),  # NW
        (-1,  1),  # NE
        ( 0,  1),  # E
        ( 1,  1),  # SE
        ( 1,  0),  # SW
        ( 0, -1),  # W
    ]

    return even_row_dirs if row % 2 == 0 else odd_row_dirs


# --------------------------------------------------
# Visualiser
# --------------------------------------------------

def print_hex_board(board, tokens=None):
    if tokens is None:
        tokens = {1: [], 2: []}
    cx = board.CENTER
    for r in range(board.height()):
        indent = abs(r - cx)
        line = " " * indent
        for c in range(board.width()):
            if not board.is_valid_position(r, c):
                continue
            if (r, c) in tokens.get(1, []):
                line += "X "
            elif (r, c) in tokens.get(2, []):
                line += "O "
            else:
                line += "D " if board.has_disc(r, c) else ". "
        if line.strip():
            print(line)
    print()


if __name__ == "__main__":
    b = Board()
    print_hex_board(b)
    print(np.sum(b.grid == 1))
    print(neighbours(b, 10, 11))