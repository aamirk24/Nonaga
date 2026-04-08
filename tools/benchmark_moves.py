from time import perf_counter
from statistics import mean
import os
import sys

# Add project root to Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from game.game_state import GameState


def benchmark(label, fn, runs=25):
    times = []

    for _ in range(runs):
        t0 = perf_counter()
        fn()
        t1 = perf_counter()
        times.append((t1 - t0) * 1000)

    print(label)
    print(f"  runs: {runs}")
    print(f"  mean: {mean(times):.2f} ms")
    print(f"  min : {min(times):.2f} ms")
    print(f"  max : {max(times):.2f} ms")
    print()


def main():
    game = GameState()

    benchmark("generate_full_moves(1)", lambda: game.generate_full_moves(1))
    benchmark("generate_full_moves(2)", lambda: game.generate_full_moves(2))


if __name__ == "__main__":
    main()