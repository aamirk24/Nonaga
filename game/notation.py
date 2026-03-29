from typing import Tuple

Move = Tuple[int, int]


def move_to_notation(move: Move) -> str:
    row, col = move
    return f"{chr(ord('A') + col)}{row + 1}"


def notation_to_move(text: str) -> Move:
    col = ord(text[0].upper()) - ord('A')
    row = int(text[1]) - 1
    return (row, col)