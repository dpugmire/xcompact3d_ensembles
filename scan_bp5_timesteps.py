#!/usr/bin/env python3

from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path


def find_bp_dirs(ensemble_dir: Path) -> list[Path]:
    bp_dirs = []

    for case_dir in sorted(ensemble_dir.glob("re_*")):
        bp_dir = case_dir / "data.bp5"
        if bp_dir.exists():
            bp_dirs.append(bp_dir)

    return bp_dirs


def run_bpls(bp_dir: Path, bpls_exe: str) -> tuple[int, str, str]:
    cmd = [bpls_exe, str(bp_dir)]

    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True
    )

    return proc.returncode, proc.stdout, proc.stderr


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run bpls on each ensemble data.bp5 directory and print the output."
    )
    parser.add_argument(
        "--ensembleDir",
        default="ensemble",
        help="Path to the ensemble directory."
    )
    parser.add_argument(
        "--bpls",
        default="bpls",
        help="Path to the bpls executable."
    )

    args = parser.parse_args()

    ensemble_dir = Path(args.ensembleDir).expanduser().resolve()

    if not ensemble_dir.exists():
        raise FileNotFoundError(f"Ensemble directory not found: {ensemble_dir}")

    if shutil.which(args.bpls) is None and not Path(args.bpls).exists():
        raise FileNotFoundError(
            f"Could not find bpls executable: {args.bpls}"
        )

    bp_dirs = find_bp_dirs(ensemble_dir)

    if not bp_dirs:
        print(f"No data.bp5 directories found under {ensemble_dir}")
        return

    print(f"Found {len(bp_dirs)} BP directories under {ensemble_dir}\n")

    for bp_dir in bp_dirs:
        case_name = bp_dir.parent.name

        print("=" * 80)
        print(f"CASE: {case_name}")
        print(f"PATH: {bp_dir}")
        print("-" * 80)

        rc, stdout, stderr = run_bpls(bp_dir, args.bpls)

        if stdout:
            print(stdout.rstrip())

        if rc != 0:
            print("-" * 80)
            print(f"bpls failed with return code {rc}")
            if stderr:
                print(stderr.rstrip())

        print()

    print("=" * 80)
    print("Done.")


if __name__ == "__main__":
    main()