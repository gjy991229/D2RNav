"""Build and verify standalone NavWatch variants without changing installed mods."""

import argparse

from .build import build_grid, root, sp


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--range-percent",
        type=int,
        default=80,
        choices=range(10, 101),
        metavar="10..100",
    )
    parser.add_argument(
        "--bottom-reserve", type=int, default=240, choices=range(441), metavar="0..440"
    )
    parser.add_argument("--follow-map", action="store_true")
    parser.add_argument(
        "--hidden-position", choices=["center", "left", "right"], default="center"
    )
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Checks require Python assertions")
    if (
        sp.check_output(["git", "rev-parse", "--short=7", "HEAD"], cwd=root)
        .decode()
        .strip()
        != "eb88d12"
    ):
        print(
            "D2RNav has changed since the eb88d12 reference. Rechecking the new build."
        )
    from .prepare import prepare

    prepare()
    from .benchmark import benchmark
    from .graphics import compile_ui
    from .package import assemble
    from .replay import harness, run
    from .validate import hud_check, pipelines

    ratio = args.range_percent / 100
    side = ["center", "left", "right"].index(args.hidden_position)
    build_grid(True, ratio, args.bottom_reserve, nav_only=True)
    for cache in [False, True]:
        build_grid(cache, ratio, args.bottom_reserve)
        for mode in ["Full", "Map"]:
            compile_ui(mode, ratio, args.follow_map, side, cache, args.bottom_reserve)
    for mode in ["Head", "Feet"]:
        compile_ui(mode)
    harness()
    for card in (0, 1):
        for name in ("direct", "cached"):
            for n, tail in (
                (0, False),
                (1, False),
                (1, True),
                (1, "all"),
                (200, False),
                (512, False),
            ):
                if run(card, name, n, tail):
                    raise RuntimeError("GPU replay failed")
            for damage in (False, True):
                if run(card, name, gap=True, damage=damage):
                    raise RuntimeError("load replay failed")
    pipelines()
    benchmark(args.follow_map, ratio, args.bottom_reserve)
    from .pet_check import verify_pets

    assemble()
    verify_pets()
    hud_check()


if __name__ == "__main__":
    main()
