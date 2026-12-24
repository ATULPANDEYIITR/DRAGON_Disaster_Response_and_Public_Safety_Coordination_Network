"""Start the DRAGON local coordination workspace."""
from dragon.server import run_server


def main() -> int:
    try:
        run_server()
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"DRAGON could not start: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
