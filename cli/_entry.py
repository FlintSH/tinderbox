from pathlib import Path
import sys


def main():
    cli_dir = str(Path(__file__).resolve().parent)
    if not sys.path or sys.path[0] != cli_dir:
        sys.path.insert(0, cli_dir)
    import main as cli_main

    cli_main.main()
