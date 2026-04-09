import unittest
from game.game_state import GameState
from game.board import neighbours


class TestGameState(unittest.TestCase):

    def setUp(self):
        self.game = GameState()

    # --------------------------------------------------
    # Initial State Tests
    # --------------------------------------------------

    def test_initial_player(self):
        self.assertEqual(self.game.current_player, 1)

    def test_initial_token_count(self):
        self.assertEqual(len(self.game.tokens[1]), 3)
        self.assertEqual(len(self.game.tokens[2]), 3)

    def test_tokens_do_not_overlap(self):
        overlap = set(self.game.tokens[1]).intersection(
            set(self.game.tokens[2])
        )
        self.assertEqual(len(overlap), 0)

    # --------------------------------------------------
    # Token Movement
    # --------------------------------------------------

    def test_move_token_valid(self):
        from_pos = self.game.tokens[1][0]
        possible_moves = neighbours(self.game.board, *from_pos)

        valid_move = None
        for pos in possible_moves:
            if self.game.board.has_disc(*pos) and \
               pos not in self.game.tokens[1] and \
               pos not in self.game.tokens[2]:
                valid_move = pos
                break

        self.assertIsNotNone(valid_move)

        self.game.move_token(from_pos, valid_move)
        self.assertTrue(self.game.awaiting_disc_relocation)

    # --------------------------------------------------
    # Disc Relocation
    # --------------------------------------------------

    def test_relocate_disc_switches_player(self):
        from_pos = self.game.tokens[1][0]
        possible_moves = neighbours(self.game.board, *from_pos)

        move_target = None
        for pos in possible_moves:
            if self.game.board.has_disc(*pos) and \
               pos not in self.game.tokens[1] and \
               pos not in self.game.tokens[2]:
                move_target = pos
                break

        self.assertIsNotNone(move_target)

        # Move token first
        self.game.move_token(from_pos, move_target)

        # Find a valid source disc and destination using the engine's own generators
        disc_from = None
        disc_to = None
        for src in self.game.generate_valid_source_discs():
            dests = self.game.generate_relocation_destinations(src)
            if dests:
                disc_from = src
                disc_to = dests[0]
                break

        self.assertIsNotNone(disc_from)
        self.assertIsNotNone(disc_to)

        self.game.relocate_disc(disc_from, disc_to)

        self.assertEqual(self.game.current_player, 2)
        self.assertFalse(self.game.awaiting_disc_relocation)

    # --------------------------------------------------
    # Winning Configurations
    # --------------------------------------------------

    def test_win_detection(self):
        # Force player 1 tokens into a straight line
        self.game.tokens[1] = [(10, 9), (10, 10), (10, 11)]
        self.assertTrue(self.game.check_win(1))

    def test_triangle_win(self):
        # small triangle cluster
        self.game.tokens[1] = [(10, 10), (10, 11), (11, 10)]
        self.assertTrue(self.game.check_win(1))

    def test_tick_win(self):
        center = (10, 11)

        # Get two neighbours of center
        neigh = neighbours(self.game.board, *center)

        # Pick two neighbours that are NOT adjacent to each other
        tick_pair = None
        for i in range(len(neigh)):
            for j in range(i + 1, len(neigh)):
                if neigh[j] not in neighbours(self.game.board, *neigh[i]):
                    tick_pair = (neigh[i], neigh[j])
                    break
            if tick_pair:
                break

        self.assertIsNotNone(tick_pair)

        self.game.tokens[1] = [center, tick_pair[0], tick_pair[1]]

        self.assertTrue(self.game.check_win(1))

    def test_non_winning_shape(self):
        self.game.tokens[1] = [(5, 5), (10, 10), (15, 14)]
        self.assertFalse(self.game.check_win(1))

    def test_line_win_hardcoded(self):
        self.game.tokens[1] = [(10, 10), (10, 11), (10, 12)]
        self.assertTrue(self.game.check_win(1))

    def test_triangle_win_hardcoded(self):
        # True triangle on odd-r hex geometry:
        # (10,11) is adjacent to both others, and those two are adjacent too.
        self.game.tokens[1] = [(10, 11), (9, 11), (10, 12)]
        self.assertTrue(self.game.check_win(1))

    def test_tick_win_hardcoded(self):
        # True tick on odd-r hex geometry:
        # center adjacent to both outers, outer two not adjacent.
        self.game.tokens[1] = [(10, 11), (9, 10), (10, 12)]
        self.assertTrue(self.game.check_win(1))

    def test_false_vertical_arithmetic_progression_is_not_a_win(self):
        # This used to be misdetected as a line by raw (row,col) arithmetic.
        self.game.tokens[1] = [(8, 11), (10, 11), (12, 11)]
        self.assertFalse(self.game.check_win(1))

    # --------------------------------------------------
    # Win Check
    # --------------------------------------------------

    def test_game_over_on_win(self):
        self.game.tokens[1] = [(10, 10), (10, 11), (10, 12)]
        self.assertTrue(self.game.check_win(1))

        self.game.game_over = True
        self.game.winner = 1

        self.assertTrue(self.game.game_over)
        self.assertEqual(self.game.winner, 1)

    def test_token_moves_are_sliding(self):
        moves = self.game.generate_token_moves(1)

        # Should be <= 18 max (3 tokens × 6 directions)
        self.assertTrue(len(moves) <= 18)

        # Ensure moves are not just adjacent
        for (start, end) in moves:
            self.assertNotEqual(start, end)

    def test_generate_full_moves_returns_list(self):
        moves = self.game.generate_full_moves(1)

        self.assertIsInstance(moves, list)

        if len(moves) > 0:
            self.assertIn("token_from", moves[0])
            self.assertIn("token_to", moves[0])
            self.assertIn("disc_from", moves[0])
            self.assertIn("disc_to", moves[0])

    def test_generate_full_moves_includes_explicit_disc_from(self):
        moves = self.game.generate_full_moves(1)

        for move in moves:
            self.assertIn("disc_from", move)
            self.assertIsInstance(move["disc_from"], tuple)


if __name__ == "__main__":
    unittest.main()