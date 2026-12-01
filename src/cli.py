"""Shared command-line entry point with short, readable error messages."""
import argparse
import os
import sys

# Errors that describe bad input or a refused run, not a bug in the code.
USER_ERRORS = (ValueError, FileExistsError, FileNotFoundError, PermissionError)
DEBUG_ENV = 'BIST_DEBUG'


def parse_no_arguments(description, argv=None):
    """Support --help for commands without options and reject anything else.

    Without this, `--help` would be ignored and the command would run.
    """
    parser = argparse.ArgumentParser(
        description=(description or '').strip(),
        epilog='This command takes no options and writes its fixed output files.')
    parser.parse_args(argv)


def run_main(main):
    """Run a CLI main function; print user errors without a traceback.

    Set BIST_DEBUG=1 to see the full traceback.
    """
    try:
        main()
    except USER_ERRORS as error:
        if os.environ.get(DEBUG_ENV):
            raise
        print(f'error: {error}', file=sys.stderr)
        print(f'(set {DEBUG_ENV}=1 to see the full traceback)', file=sys.stderr)
        raise SystemExit(2) from None
