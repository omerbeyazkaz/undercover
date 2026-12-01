"""Reset the database to the seed data: uv run -m backend.seed"""

from backend.db import path, seed


def main() -> None:
    """Reseed the database and say what was loaded."""
    counts = seed()
    print(
        f"Loaded {counts['claims']} claims, {counts['policies']} policies, "
        f"{counts['customers']} customers and {counts['handlers']} handlers "
        f"into {path()}"
    )


if __name__ == "__main__":
    main()
