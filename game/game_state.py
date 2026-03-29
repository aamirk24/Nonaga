from game.board import Board, neighbours, direction_vectors, step_in_direction
from game.connectivity import is_board_connected
import copy


class GameState:
    """
    Handles:
        - Token positions
        - Turn logic
        - Move phase
        - Disc relocation phase
    """

    def __init__(self):
        self.board = Board()

        # Player tokens
        self.tokens = {
            1: [],
            2: []
        }

        # Player 1 starts
        self.current_player = 1

        # Track move phase
        self.awaiting_disc_relocation = False

        # Initialize tokens in corners
        self._initialize_tokens()

        self.game_over = False

        self.winner = None

    # --------------------------------------------------
    # Token Initialization
    # --------------------------------------------------

    def _initialize_tokens(self):
        """
        Places tokens on the 6 actual corner discs of the radius-2 hex,
        alternating players around the perimeter.
        """

        corners = [
            (8, 9),  # upper-left
            (8, 11),  # upper-right
            (10, 12),  # right
            (12, 11),  # lower-right
            (12, 9),  # lower-left
            (10, 8)  # left
        ]

        self.tokens[1] = [corners[0], corners[2], corners[4]]
        self.tokens[2] = [corners[1], corners[3], corners[5]]

    # --------------------------------------------------
    # Turn Handling
    # --------------------------------------------------

    def switch_player(self):
        self.current_player = 2 if self.current_player == 1 else 1

    # --------------------------------------------------
    # Sliding Mechanism Check for Token
    # --------------------------------------------------

    def _is_valid_slide(self, start, end):
        if start == end:
            return False

        sr, sc = start

        for direction_index in range(6):
            r, c = sr, sc
            last_valid = None

            while True:
                r, c = step_in_direction(r, c, direction_index)

                if not self.board.is_valid_position(r, c):
                    break

                if not self.board.has_disc(r, c):
                    break

                if (r, c) in self.tokens[1] or (r, c) in self.tokens[2]:
                    break

                last_valid = (r, c)

            if last_valid == end:
                return True

        return False

    # --------------------------------------------------
    # Token Movement Phase
    # --------------------------------------------------

    def move_token(self, from_pos, to_pos):
        """
        Moves a token if valid.
        """

        if self.game_over:
            raise Exception("Game is already over.")

        if self.awaiting_disc_relocation:
            raise Exception("You must relocate a disc first.")

        if from_pos not in self.tokens[self.current_player]:
            raise Exception("Not your token.")

        if not self.board.is_valid_position(*to_pos):
            raise Exception("Invalid target position.")

        if not self.board.has_disc(*to_pos):
            raise Exception("Must move onto an existing disc.")

        if to_pos in self.tokens[1] or to_pos in self.tokens[2]:
            raise Exception("Position already occupied by another token.")

        if not self._is_valid_slide(from_pos, to_pos):
            raise Exception("Illegal slide move.")

        # Move token
        self.tokens[self.current_player].remove(from_pos)
        self.tokens[self.current_player].append(to_pos)

        self.awaiting_disc_relocation = True

    # --------------------------------------------------
    # Disc Relocation Phase
    # --------------------------------------------------

    def relocate_disc(self, from_pos, to_pos):
        """
        Phase 2 of a turn: pick up the disc at from_pos and place it at to_pos.

        Source (from_pos) checks — must all pass before the disc is touched:
          1. The game is not over and we are in the relocation phase
          2. There is actually a disc at from_pos
          3. from_pos is not the disc that was just placed (protection rule)
          4. No token is sitting on from_pos
          5. from_pos can slide out (>= 2 consecutive empty neighbours)
          6. Removing from_pos leaves the board connected

        Destination (to_pos) checks:
          7. to_pos is in-bounds and passes _is_valid_relocation_target
             (empty, no token, >= 2 adjacent discs on the post-removal board)
        """
        fr, fc = from_pos

        # --- Phase / game state guards ---
        if self.game_over:
            raise Exception("Game is already over.")

        if not self.awaiting_disc_relocation:
            raise Exception("Move a token first.")

        # --- Source check 1: must have a disc ---
        if not self.board.has_disc(fr, fc):
            raise Exception(f"No disc at source position {from_pos}.")

        # --- Source check 2: protection rule ---
        if from_pos == self.board.last_moved_disc:
            raise Exception(
                f"Cannot move the disc just relocated ({from_pos}). "
                "It is protected for one turn."
            )

        # --- Source check 3: no token on the source ---
        all_tokens = set(map(tuple, self.tokens[1])) | set(map(tuple, self.tokens[2]))
        if from_pos in all_tokens:
            raise Exception(
                f"Cannot pick up {from_pos}: a token is sitting on it."
            )

        # --- Source check 4: slide-out rule ---
        if not self._can_slide_out(fr, fc):
            raise Exception(
                f"Disc at {from_pos} cannot slide out: "
                "it needs at least 2 consecutive empty neighbours."
            )

        # --- Source check 5: connectivity after removal ---
        # Use set_cell to probe without touching last_moved_disc
        self.board.set_cell(fr, fc, 0)
        connected = is_board_connected(self.board)
        self.board.set_cell(fr, fc, 1)
        if not connected:
            raise Exception(
                f"Removing disc at {from_pos} would split the board into "
                "two disconnected pieces."
            )

        # --- Destination check ---
        if not self.board.is_valid_position(*to_pos):
            raise Exception(f"Destination {to_pos} is out of bounds.")

        # Re-use generate_relocation_destinations for the authoritative check
        # so destination validation is never duplicated
        valid_dests = self.generate_relocation_destinations(from_pos)
        if to_pos not in valid_dests:
            raise Exception(
                f"Illegal destination {to_pos}: must be empty, token-free, "
                "and adjacent to >= 2 discs on the post-removal board."
            )

        # --- Execute relocation ---
        self.board.remove_disc(fr, fc)
        self.board.add_disc(*to_pos)

        # Check win BEFORE switching player
        if self.check_win(self.current_player):
            self.game_over = True
            self.winner = self.current_player
            self.awaiting_disc_relocation = False
            return

        self.awaiting_disc_relocation = False
        self.switch_player()

    # --------------------------------------------------
    # Debug Print
    # --------------------------------------------------

    def print_state(self):
        from game.board import print_hex_board
        print_hex_board(self.board, self.tokens)

    # --------------------------------------------------
    # Relocation Legality Check
    # --------------------------------------------------

    def _is_valid_relocation_target(self, row, col, forbidden_source=None):
        """
        A relocation target is legal if:
        - it is a valid board cell
        - it is currently empty
        - no token is sitting on it
        - it is not the source cell we just removed (no-op move is illegal)
        - on the post-removal board, it is adjacent to at least 2 discs
        """

        pos = (row, col)

        if not self.board.is_valid_position(row, col):
            return False

        if forbidden_source is not None and pos == forbidden_source:
            return False

        if self.board.has_disc(row, col):
            return False

        if pos in self.tokens[1] or pos in self.tokens[2]:
            return False

        adjacent_discs = 0
        for nr, nc in neighbours(self.board, row, col):
            if self.board.has_disc(nr, nc):
                adjacent_discs += 1

        return adjacent_discs >= 2

    # --------------------------------------------------
    # Relocation Destination Generation (Bug 3)
    # --------------------------------------------------

    def generate_relocation_destinations(self, disc_from):
        fr, fc = disc_from
        all_tokens = set(map(tuple, self.tokens[1])) | set(map(tuple, self.tokens[2]))
        destinations = []

        if not self.awaiting_disc_relocation:
            return []

        if not self.board.has_disc(fr, fc):
            return []

        if disc_from in all_tokens:
            return []

        if disc_from == self.board.last_moved_disc:
            return []

        if not self._can_slide_out(fr, fc):
            return []

        self.board.set_cell(fr, fc, 0)
        connected = is_board_connected(self.board)
        if not connected:
            self.board.set_cell(fr, fc, 1)
            return []

        for r in range(self.board.height()):
            for c in range(self.board.width()):
                if not self.board.is_valid_position(r, c):
                    continue

                if (r, c) == (fr, fc):
                    continue

                if self.board.has_disc(r, c):
                    continue

                if (r, c) in all_tokens:
                    continue

                adj = sum(
                    1 for nr, nc in neighbours(self.board, r, c)
                    if self.board.has_disc(nr, nc)
                )
                if adj < 2:
                    continue

                destinations.append((r, c))

        self.board.set_cell(fr, fc, 1)
        return destinations

    # --------------------------------------------------
    # Relocation Source Generation (Bug 10 fix)
    # --------------------------------------------------

    def generate_valid_source_discs(self):
        """
        Returns every disc the current player may legally pick up for relocation.

        A disc is only surfaced as a valid source if:
          1. it has a disc
          2. no token is sitting on it
          3. it is not the protected last_moved_disc
          4. it can slide out
          5. removing it keeps the board connected
          6. it has at least one legal relocation destination
        """
        all_tokens = set(map(tuple, self.tokens[1])) | set(map(tuple, self.tokens[2]))
        valid_sources = []

        for r in range(self.board.height()):
            for c in range(self.board.width()):
                if not self.board.is_valid_position(r, c):
                    continue

                if not self.board.has_disc(r, c):
                    continue

                if (r, c) in all_tokens:
                    continue

                if (r, c) == self.board.last_moved_disc:
                    continue

                if not self._can_slide_out(r, c):
                    continue

                self.board.set_cell(r, c, 0)
                connected = is_board_connected(self.board)
                self.board.set_cell(r, c, 1)

                if not connected:
                    continue

                # NEW: only expose sources that actually have somewhere legal to go
                if not self.generate_relocation_destinations((r, c)):
                    continue

                valid_sources.append((r, c))

        return valid_sources

    def _can_slide_out(self, row, col):
        """
        A disc can slide out only if it has at least two CONSECUTIVE
        empty neighbours (checked circularly around the hex ring).
        """
        neigh = neighbours(self.board, row, col)
        empty = [not self.board.has_disc(nr, nc) for nr, nc in neigh]
        n = len(empty)
        for i in range(n):
            if empty[i] and empty[(i + 1) % n]:
                return True
        return False

    # --------------------------------------------------
    # Win Check
    # --------------------------------------------------

    def check_win(self, player):
        """
        Detects:
        - Straight Line
        - Triangle
        - Tick
        """

        tokens = self.tokens[player]
        if len(tokens) != 3:
            return False

        a, b, c = tokens

        def are_adjacent(p1, p2):
            return p2 in neighbours(self.board, *p1)

        # --------------------------------------------------
        # Straight Line
        # --------------------------------------------------

        # Try each token as potential start of line
        for start in tokens:
            others = [t for t in tokens if t != start]
            p1, p2 = others

            dr = p1[0] - start[0]
            dc = p1[1] - start[1]

            expected = (p1[0] + dr, p1[1] + dc)

            if expected == p2:
                return True

        # --------------------------------------------------
        # Triangle (all mutually adjacent)
        # --------------------------------------------------

        ab = are_adjacent(a, b)
        bc = are_adjacent(b, c)
        ac = are_adjacent(a, c)

        if ab and bc and ac:
            return True

        # --------------------------------------------------
        # Tick
        # Exactly one node connected to both others,
        # outer two not connected
        # --------------------------------------------------

        adjacency_counts = []
        for t in tokens:
            count = sum(are_adjacent(t, other) for other in tokens if other != t)
            adjacency_counts.append(count)

        if sorted(adjacency_counts) == [1, 1, 2]:
            return True

        return False

    def generate_token_moves(self, player):
        moves = []

        for (row, col) in self.tokens[player]:
            for direction_index in range(6):
                r, c = row, col
                last_valid = None

                while True:
                    r, c = step_in_direction(r, c, direction_index)

                    if not self.board.is_valid_position(r, c):
                        break

                    if not self.board.has_disc(r, c):
                        break

                    if (r, c) in self.tokens[1] or (r, c) in self.tokens[2]:
                        break

                    last_valid = (r, c)

                if last_valid is not None:
                    moves.append(((row, col), last_valid))

        return moves


    def clone(self):
        return copy.deepcopy(self)

    def generate_full_moves(self, player):
        full_moves = []

        token_moves = self.generate_token_moves(player)

        for (token_from, token_to) in token_moves:
            sim = self.clone()

            # Critical fix: the simulated state must be set to the player
            # whose move tree we are generating.
            sim.current_player = player
            sim.awaiting_disc_relocation = False

            # Simulate phase 1
            sim.move_token(token_from, token_to)

            # Explore every legal relocation source after that token move
            for disc_from in sim.generate_valid_source_discs():
                for disc_to in sim.generate_relocation_destinations(disc_from):
                    full_moves.append({
                        "token_from": token_from,
                        "token_to": token_to,
                        "disc_from": disc_from,
                        "disc_to": disc_to
                    })

        return full_moves

    def to_dict(self):
        return {
            "tokens": self.tokens,
            "current_player": self.current_player,
            "game_over": self.game_over,
            "winner": self.winner,
            "board": self.board.grid.tolist()
        }