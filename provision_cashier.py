import argparse
import getpass
import sys
from typing import Callable, Sequence

from provision_admin import ConnectionFactory, main as _provision_main


class _SafeArgumentParser(argparse.ArgumentParser):
    def error(self, _message: str) -> None:
        del _message
        self.print_usage(sys.stderr)
        self.exit(2, f"{self.prog}: invalid arguments\n")


def _build_parser() -> argparse.ArgumentParser:
    parser = _SafeArgumentParser(
        prog="provision_cashier.py",
        description="Create a cashier on db_kasir only.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    create_command = commands.add_parser("create")
    create_command.add_argument("--email", required=True)
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    connection_factory: ConnectionFactory | None = None,
    input_fn: Callable[[str], str] = input,
    getpass_fn: Callable[[str], str] = getpass.getpass,
    require_tty: bool = True,
) -> int:
    arguments = _build_parser().parse_args(argv)
    if arguments.command != "create":
        return 2

    return _provision_main(
        ["create-cashier", "--email", arguments.email],
        connection_factory=connection_factory,
        input_fn=input_fn,
        getpass_fn=getpass_fn,
        require_tty=require_tty,
    )


if __name__ == "__main__":
    raise SystemExit(main())
