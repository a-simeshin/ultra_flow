"""The uf command. `uf hook` is dispatched before anything else is imported: a hook must start fast."""

import sys


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    for stream in (sys.stdin, sys.stdout, sys.stderr):  # hooks and uf speak UTF-8 even on a cp1251 or cp866 console
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    if len(args) == 3 and args[0] == "hook":
        from ultra_flow.hooks import fast

        # runtimes where a hook past its timeout lets the write through: uf blocks first
        if args[2] == "PreToolUse" and args[1] in ("codex", "gigacode"):
            from ultra_flow.hooks.dialects.codex import guarded

            return guarded(fast.main, args[1])
        return fast.main(args[1], args[2])
    from ultra_flow import commands

    return commands.main(argv)


if __name__ == "__main__":
    sys.exit(main())
