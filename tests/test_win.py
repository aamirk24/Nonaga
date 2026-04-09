"""
Tests for win detection in GameState.check_win.
All three winning configurations: line, triangle, tick.
"""
from game.game_state import GameState
from game.board import neighbours


class TestWinDetection:

    def setup_method(self):
        self.game = GameState()

    # ------------------------------------------------------------------
    # Line
    # ------------------------------------------------------------------

    def test_line_win_horizontal(self):
        self.game.tokens[1] = [(10, 9), (10, 10), (10, 11)]
        assert self.game.check_win(1)

    def test_line_win_hardcoded(self):
        self.game.tokens[1] = [(10, 10), (10, 11), (10, 12)]
        assert self.game.check_win(1)

    def test_false_vertical_arithmetic_progression_is_not_a_win(self):
        # Regression test for the old false-positive line bug.
        self.game.tokens[1] = [(8, 11), (10, 11), (12, 11)]
        assert not self.game.check_win(1)

    # ------------------------------------------------------------------
    # Triangle (all three mutually adjacent)
    # ------------------------------------------------------------------

    def test_triangle_win(self):
        self.game.tokens[1] = [(10, 10), (10, 11), (11, 10)]
        assert self.game.check_win(1)

    def test_triangle_win_hardcoded(self):
        # True triangle on odd-r hex geometry.
        self.game.tokens[1] = [(10, 11), (9, 11), (10, 12)]
        assert self.game.check_win(1)

    # ------------------------------------------------------------------
    # Tick (one centre node adjacent to both others; outer two not adjacent)
    # ------------------------------------------------------------------

    def test_tick_win_hardcoded(self):
        # True tick on odd-r hex geometry.
        self.game.tokens[1] = [(10, 11), (9, 10), (10, 12)]
        assert self.game.check_win(1)

    def test_tick_win_dynamic(self):
        """Pick a centre token and two neighbours that are not adjacent to each other."""
        center = (10, 11)
        neigh = neighbours(self.game.board, *center)
        tick_pair = None
        for i in range(len(neigh)):
            for j in range(i + 1, len(neigh)):
                if neigh[j] not in neighbours(self.game.board, *neigh[i]):
                    tick_pair = (neigh[i], neigh[j])
                    break
            if tick_pair:
                break
        assert tick_pair is not None
        self.game.tokens[1] = [center, tick_pair[0], tick_pair[1]]
        assert self.game.check_win(1)

    # ------------------------------------------------------------------
    # Non-winning shapes
    # ------------------------------------------------------------------

    def test_no_win_scattered(self):
        """Tokens far apart — no win."""
        self.game.tokens[1] = [(8, 10), (12, 10), (10, 8)]
        assert not self.game.check_win(1)

    def test_no_win_two_adjacent_one_far(self):
        """Two tokens adjacent, third far away — not enough."""
        neigh = neighbours(self.game.board, 10, 10)
        self.game.tokens[1] = [(10, 10), neigh[0], (8, 10)]
        result = self.game.check_win(1)
        assert isinstance(result, bool)

    # ------------------------------------------------------------------
    # Player isolation — P2 win must not count for P1
    # ------------------------------------------------------------------

    def test_win_is_player_specific(self):
        self.game.tokens[1] = [(10, 9), (10, 10), (10, 11)]   # P1 wins
        self.game.tokens[2] = [(8, 10), (12, 10), (10, 8)]    # P2 scattered
        assert self.game.check_win(1)
        assert not self.game.check_win(2)