from game.board import Board, neighbours, step_in_direction
from game.connectivity import is_board_connected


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

        self.tokens = {
            1: [],
            2: []
        }

        self.current_player = 1
        self.awaiting_disc_relocation = False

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
            (8, 9),   # upper-left
            (8, 11),  # upper-right
            (10, 12), # right
            (12, 11), # lower-right
            (12, 9),  # lower-left
            (10, 8)   # left
        ]

        self.tokens[1] = [corners[0], corners[2], corners[4]]
        self.tokens[2] = [corners[1], corners[3], corners[5]]

    # --------------------------------------------------
    # Helpers
    # --------------------------------------------------

    def _all_tokens_set(self):
        return set(self.tokens[1]) | set(self.tokens[2])

    def _oddr_to_cube(self, row, col):
        x = col - (row - (row & 1)) // 2
        z = row
        y = -x - z
        return x, y, z

    def _hex_distance(self, a, b):
        ax, ay, az = self._oddr_to_cube(a[0], a[1])
        bx, by, bz = self._oddr_to_cube(b[0], b[1])

        return max(
            abs(ax - bx),
            abs(ay - by),
            abs(az - bz),
        )

    def _generate_relocation_destinations_after_removal(self, source_pos, all_tokens):
        """
        Assumes the source disc has already been removed and the board is
        still connected. Generates all legal placement destinations.
        """
        occupied = self.board.occupied_cells
        candidate_targets = set()

        # Any legal destination with >= 2 adjacent discs must be adjacent
        # to at least one currently occupied disc.
        for r, c in occupied:
            for nr, nc in neighbours(self.board, r, c):
                candidate_targets.add((nr, nc))

        candidate_targets.discard(source_pos)

        destinations = []
        for r, c in sorted(candidate_targets):
            if (r, c) in occupied:
                continue
            if (r, c) in all_tokens:
                continue

            adjacent_discs = 0
            for nr, nc in neighbours(self.board, r, c):
                if (nr, nc) in occupied:
                    adjacent_discs += 1
                    if adjacent_discs >= 2:
                        destinations.append((r, c))
                        break

        return destinations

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
        token_positions = self._all_tokens_set()

        for direction_index in range(6):
            r, c = sr, sc
            last_valid = None

            while True:
                r, c = step_in_direction(r, c, direction_index)

                if not self.board.is_valid_position(r, c):
                    break

                if not self.board.has_disc(r, c):
                    break

                if (r, c) in token_positions:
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

        all_tokens = self._all_tokens_set()
        if to_pos in all_tokens:
            raise Exception("Position already occupied by another token.")

        if not self._is_valid_slide(from_pos, to_pos):
            raise Exception("Illegal slide move.")

        self.tokens[self.current_player].remove(from_pos)
        self.tokens[self.current_player].append(to_pos)

        self.awaiting_disc_relocation = True

    # --------------------------------------------------
    # Disc Relocation Phase
    # --------------------------------------------------

    def relocate_disc(self, from_pos, to_pos):
        """
        Phase 2 of a turn: pick up the disc at from_pos and place it at to_pos.
        """
        fr, fc = from_pos

        if self.game_over:
            raise Exception("Game is already over.")

        if not self.awaiting_disc_relocation:
            raise Exception("Move a token first.")

        if not self.board.has_disc(fr, fc):
            raise Exception(f"No disc at source position {from_pos}.")

        if from_pos == self.board.last_moved_disc:
            raise Exception(
                f"Cannot move the disc just relocated ({from_pos}). "
                "It is protected for one turn."
            )

        all_tokens = self._all_tokens_set()
        if from_pos in all_tokens:
            raise Exception(f"Cannot pick up {from_pos}: a token is sitting on it.")

        if not self._can_slide_out(fr, fc):
            raise Exception(
                f"Disc at {from_pos} cannot slide out: "
                "it needs at least 2 consecutive empty neighbours."
            )

        self.board.set_cell(fr, fc, 0)
        connected = is_board_connected(self.board)
        self.board.set_cell(fr, fc, 1)
        if not connected:
            raise Exception(
                f"Removing disc at {from_pos} would split the board into "
                "two disconnected pieces."
            )

        if not self.board.is_valid_position(*to_pos):
            raise Exception(f"Destination {to_pos} is out of bounds.")

        valid_dests = self.generate_relocation_destinations(from_pos)
        if to_pos not in valid_dests:
            raise Exception(
                f"Illegal destination {to_pos}: must be empty, token-free, "
                "and adjacent to >= 2 discs on the post-removal board."
            )

        self.board.remove_disc(fr, fc)
        self.board.add_disc(*to_pos)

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
        pos = (row, col)

        if not self.board.is_valid_position(row, col):
            return False

        if forbidden_source is not None and pos == forbidden_source:
            return False

        if self.board.has_disc(row, col):
            return False

        if pos in self._all_tokens_set():
            return False

        adjacent_discs = 0
        occupied = self.board.occupied_cells
        for nr, nc in neighbours(self.board, row, col):
            if (nr, nc) in occupied:
                adjacent_discs += 1

        return adjacent_discs >= 2

    # --------------------------------------------------
    # Relocation Destination Generation
    # --------------------------------------------------

    def generate_relocation_destinations(self, disc_from):
        fr, fc = disc_from
        all_tokens = self._all_tokens_set()

        # Do not require awaiting_disc_relocation here.
        # This function is also used by tests and move generation as a
        # pure legality generator.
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

        destinations = self._generate_relocation_destinations_after_removal(
            disc_from,
            all_tokens
        )

        self.board.set_cell(fr, fc, 1)
        return destinations

    # --------------------------------------------------
    # Relocation Source Generation
    # --------------------------------------------------

    def _candidate_source_discs(self):
        """
        Source discs that satisfy all structural legality checks except
        'has at least one destination'.

        Uses occupied_cells rather than valid_hex_cells so any relocated
        disc can still become a legal future source.
        """
        all_tokens = self._all_tokens_set()
        candidates = []

        for r, c in sorted(self.board.occupied_cells):
            if (r, c) in all_tokens:
                continue

            if (r, c) == self.board.last_moved_disc:
                continue

            if not self._can_slide_out(r, c):
                continue

            self.board.set_cell(r, c, 0)
            connected = is_board_connected(self.board)
            self.board.set_cell(r, c, 1)

            if connected:
                candidates.append((r, c))

        return candidates

    def generate_valid_source_discs(self):
        """
        Returns every disc that may legally be picked up for relocation.
        Merges source legality and destination-existence checks in one pass
        to avoid duplicate work.
        """
        all_tokens = self._all_tokens_set()
        valid_sources = []

        for r, c in sorted(self.board.occupied_cells):
            if (r, c) in all_tokens:
                continue

            if (r, c) == self.board.last_moved_disc:
                continue

            if not self._can_slide_out(r, c):
                continue

            self.board.set_cell(r, c, 0)
            connected = is_board_connected(self.board)

            if connected:
                destinations = self._generate_relocation_destinations_after_removal(
                    (r, c),
                    all_tokens
                )
                if destinations:
                    valid_sources.append((r, c))

            self.board.set_cell(r, c, 1)

        return valid_sources

    def _can_slide_out(self, row, col):
        """
        A disc can slide out only if it has at least two CONSECUTIVE
        empty neighbours (checked circularly around the hex ring).
        """
        occupied = self.board.occupied_cells
        neigh = neighbours(self.board, row, col)
        empty = [(nr, nc) not in occupied for nr, nc in neigh]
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

        token_set = set(tokens)
        a, b, c = tokens

        def are_adjacent(p1, p2):
            return p2 in neighbours(self.board, *p1)

        # Straight line:
        # must be 3 consecutive hexes in one of the 6 actual hex directions
        for start in tokens:
            for direction_index in range(6):
                p1 = step_in_direction(start[0], start[1], direction_index)
                p2 = step_in_direction(p1[0], p1[1], direction_index)

                if p1 in token_set and p2 in token_set:
                    return True

        # Triangle:
        # all three mutually adjacent
        ab = are_adjacent(a, b)
        bc = are_adjacent(b, c)
        ac = are_adjacent(a, c)

        if ab and bc and ac:
            return True

        # Tick:
        # one centre token adjacent to both others, outer two not adjacent
        adjacency_counts = []
        for t in tokens:
            count = sum(are_adjacent(t, other) for other in tokens if other != t)
            adjacency_counts.append(count)

        if sorted(adjacency_counts) == [1, 1, 2]:
            return True

        return False

    def generate_token_moves(self, player):
        moves = []
        token_positions = self._all_tokens_set()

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

                    if (r, c) in token_positions:
                        break

                    last_valid = (r, c)

                if last_valid is not None:
                    moves.append(((row, col), last_valid))

        return moves

    def clone(self):
        """
        Fast manual clone for search.
        """
        new_state = object.__new__(GameState)

        new_board = object.__new__(Board)
        new_board.grid = self.board.grid.copy()
        new_board.last_moved_disc = self.board.last_moved_disc

        # Safe to share: these do not change after Board construction.
        new_board.all_positions = self.board.all_positions
        new_board.valid_hex_cells = self.board.valid_hex_cells
        new_board.neighbour_map = self.board.neighbour_map

        # Must copy: this changes as discs move.
        new_board.occupied_cells = set(self.board.occupied_cells)

        new_state.board = new_board

        new_state.tokens = {
            1: list(self.tokens[1]),
            2: list(self.tokens[2]),
        }

        new_state.current_player = self.current_player
        new_state.awaiting_disc_relocation = self.awaiting_disc_relocation
        new_state.game_over = self.game_over
        new_state.winner = self.winner

        return new_state

    def generate_full_moves(self, player):
        full_moves = []

        token_moves = self.generate_token_moves(player)

        for token_from, token_to in token_moves:
            sim = self.clone()
            sim.current_player = player
            sim.awaiting_disc_relocation = False
            sim.move_token(token_from, token_to)

            all_tokens = sim._all_tokens_set()

            for disc_from in sorted(sim.board.occupied_cells):
                if disc_from in all_tokens:
                    continue

                if disc_from == sim.board.last_moved_disc:
                    continue

                if not sim._can_slide_out(*disc_from):
                    continue

                sim.board.set_cell(*disc_from, 0)
                connected = is_board_connected(sim.board)

                if connected:
                    destinations = sim._generate_relocation_destinations_after_removal(
                        disc_from,
                        all_tokens
                    )
                    for disc_to in destinations:
                        full_moves.append({
                            "token_from": token_from,
                            "token_to": token_to,
                            "disc_from": disc_from,
                            "disc_to": disc_to
                        })

                sim.board.set_cell(*disc_from, 1)

        return full_moves

    def _relocation_score(self, disc_from, disc_to, token_to, player):
        """
        Heuristic score for pruning relocation choices.

        Higher score = more strategically useful relocation.
        This is ONLY for search pruning order, not legality.

        Rewards:
        - placing the relocated disc near your new token cluster
        - removing a disc that was near the opponent's tokens
        """
        opp = 2 if player == 1 else 1

        own_tokens = list(self.tokens[player])
        opp_tokens = list(self.tokens[opp])

        own_support_gain = sum(
            1 for t in own_tokens
            if disc_to in neighbours(self.board, *t)
        )

        opp_support_loss = sum(
            1 for t in opp_tokens
            if disc_from in neighbours(self.board, *t)
        )

        # Stronger weight on helping your own cluster,
        # lighter weight on disrupting the opponent.
        return 10 * own_support_gain + 4 * opp_support_loss

    def generate_full_moves_pruned(self, player, max_relocs=5):
        """
        Approximate search move generator.

        For each legal token move, generate all legal relocation pairs,
        score them heuristically, and keep only the top max_relocs.

        This is for SEARCH ONLY.
        It must not replace the exact move generator used for rule validation,
        UI legality display, or correctness tests.
        """
        full_moves = []

        token_moves = self.generate_token_moves(player)

        for token_from, token_to in token_moves:
            sim = self.clone()
            sim.current_player = player
            sim.awaiting_disc_relocation = False
            sim.move_token(token_from, token_to)

            scored_relocations = []

            for disc_from in sim._candidate_source_discs():
                destinations = sim.generate_relocation_destinations(disc_from)
                if not destinations:
                    continue

                for disc_to in destinations:
                    score = sim._relocation_score(
                        disc_from=disc_from,
                        disc_to=disc_to,
                        token_to=token_to,
                        player=player
                    )
                    scored_relocations.append((score, disc_from, disc_to))

            scored_relocations.sort(reverse=True)

            for _, disc_from, disc_to in scored_relocations[:max_relocs]:
                full_moves.append({
                    "token_from": token_from,
                    "token_to": token_to,
                    "disc_from": disc_from,
                    "disc_to": disc_to,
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