import unittest
import numpy as np
from game.board import Board


class TestBoard(unittest.TestCase):

    def setUp(self):
        self.board = Board()

    def test_board_size(self):
        self.assertEqual(self.board.height(), 21)
        self.assertEqual(self.board.width(), 21)

    def test_initial_disc_count(self):
        disc_count = np.sum(self.board.grid == 1)
        self.assertEqual(disc_count, 19)

    def test_out_of_bounds_positions(self):
        self.assertFalse(self.board.is_valid_position(-1, 0))
        self.assertFalse(self.board.is_valid_position(0, -1))
        self.assertFalse(self.board.is_valid_position(21, 0))
        self.assertFalse(self.board.is_valid_position(0, 21))

    def test_valid_center_position(self):
        self.assertTrue(self.board.is_valid_position(10, 10))
        self.assertTrue(self.board.has_disc(10, 10))

    def test_remove_disc(self):
        self.board.remove_disc(10, 10)
        self.assertFalse(self.board.has_disc(10, 10))
        self.assertEqual(self.board.last_moved_disc, (10, 10))

    def test_add_disc(self):
        self.board.remove_disc(10, 10)
        self.board.add_disc(10, 10)
        self.assertTrue(self.board.has_disc(10, 10))


if __name__ == "__main__":
    unittest.main()