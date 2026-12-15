from __future__ import annotations

import argparse
import sys
from shutil import rmtree
from typing import TYPE_CHECKING

from grascii.dictionary.common import (
    INSTALLATION_DIR,
    DictionaryNameInvalid,
    DictionaryNotFound,
    get_dictionary_path_name,
)

if TYPE_CHECKING:
    from pathlib import Path

description = "Uninstall a Grascii Dictionary"


def build_argparser(argparser: argparse.ArgumentParser) -> None:
    argparser.add_argument(
        "name", action="store", help="The name of the dictionary to uninstall"
    )
    argparser.add_argument(
        "-f", "--force", action="store_true", help="Force removal of a dictionary"
    )


def uninstall_dictionary(name: str, install_dir: Path, force: bool = False) -> None:
    """Uninstall a dictionary from an installation directory.

    :param name: The name of the dictionary to uninstall.
    :param install_dir: A path to uninstall the dictionary from.
    :param force: If True, forces the uninstallation of a dictionary even in the \
            case of corruption.
    :type name: Path
    :type install_dir: Path
    :type force: bool

    """
    dictionary_path = install_dir / get_dictionary_path_name(name)
    if install_dir.resolve() != dictionary_path.resolve().parent:
        raise DictionaryNameInvalid(name)
    if not dictionary_path.exists():
        raise DictionaryNotFound(get_dictionary_path_name(name))
    if force:
        rmtree(dictionary_path)
    else:
        for f in dictionary_path.iterdir():
            f.unlink()
        dictionary_path.rmdir()


def cli_uninstall(args: argparse.Namespace) -> int:
    """Uninstall a dictionary using arguments parsed from the command line.

    :param args: A namespace of parsed arguments.
    :returns: A CLI exit code
    """
    try:
        uninstall_dictionary(args.name, INSTALLATION_DIR, force=args.force)
    except DictionaryNameInvalid:
        print(args.name, "is not a valid dictionary name.", file=sys.stderr)
        return 1
    except DictionaryNotFound:
        print(args.name, "does not exist.", file=sys.stderr)
        return 1
    except OSError:
        print("An error occurred during uninstallation.", file=sys.stderr)
        print("The dictionary may be corrupted.", file=sys.stderr)
        print("To force removal, run with --force.", file=sys.stderr)
        return 1
    else:
        print("Successfully uninstalled", args.name)
        return 0


def main() -> None:
    """Run the uninstall command using arguments from sys.argv."""

    argparser = argparse.ArgumentParser(description)
    build_argparser(argparser)
    args = argparser.parse_args(sys.argv[1:])
    sys.exit(cli_uninstall(args))


if __name__ == "__main__":
    main()
