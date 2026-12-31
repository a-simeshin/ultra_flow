"""The uf command. `uf hook` is dispatched before anything else is imported: a hook must start fast."""

import sys


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) == 3 and args[0] == "hook":
        from ultra_flow.hooks import fast

        return fast.main(args[1], args[2])
    from ultra_flow import commands

    return commands.main(argv)


if __name__ == "__main__":
    sys.exit(main())
