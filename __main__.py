"""Manage DevHub in your user copy of Caelestia."""

import argparse
import os
import shutil
import subprocess
import sys

import installer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="?", choices=("check", "install", "uninstall"), default="install")
    parser.add_argument("--restart", action="store_true", help="Restart Caelestia after the change.")
    args = parser.parse_args()
    if os.geteuid() == 0:
        sys.exit("Run this as your normal desktop user, without sudo.")
    if args.restart and not (shutil.which("qs") and shutil.which("caelestia")):
        sys.exit("The --restart option needs the Caelestia and Quickshell commands.")
    try:
        installer.run(args.action, args.restart)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"DevHub: {error}")


if __name__ == "__main__":
    main()
