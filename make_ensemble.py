#!/usr/bin/env python3
"""
Generate and launch an xcompact3d ensemble on Andes (OLCF), using a preset list of Reynolds numbers.

For each Reynolds number re read from a text file:
  - output dir: ensemble/re_<re>/
  - skip ONLY if:
      ensemble/re_<re>/data.bp5 exists AND total size of its contents > 0
  - else:
      create directory
      copy input.i3d
      copy adios2_config.xml
      patch 're' in input.i3d
      write job script (job.slurm)
      optionally submit with sbatch

Usage:
  python3 make_ensemble.py --dryRun
  python3 make_ensemble.py
  python3 make_ensemble.py --submit
  python3 make_ensemble.py --reFile reynolds_10_samples.txt --submit
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional


@dataclass(frozen=True)
class Config:
    root: Path
    ensembleDir: Path
    inputPath: Path
    adiosConfigPath: Path
    exePath: Path
    mpiRanks: int
    account: str
    walltime: str
    nodes: int
    nTasks: int
    jobNamePrefix: str
    submit: bool
    dryRun: bool


def load_re_values(filename: Path) -> List[int]:
    """Load Reynolds numbers from a text file (one integer per line)."""
    values: List[int] = []
    for line in filename.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        values.append(int(line))
    if not values:
        raise RuntimeError(f"No values found in {filename}")
    return values


def directory_size(path: Path) -> int:
    """Return total size (bytes) of all files under a directory (recursively)."""
    total = 0
    if not path.exists():
        return 0

    if path.is_file():
        return path.stat().st_size

    for root, _dirs, files in os.walk(path):
        for f in files:
            fp = Path(root) / f
            try:
                total += fp.stat().st_size
            except FileNotFoundError:
                pass
    return total


def patch_re_in_input(inputText: str, newRe: int) -> str:
    """
    Replace the first occurrence of the 're' parameter.

    Matches lines like (case-insensitive on 're'):
      re = 1600
      re=1600
      re : 1600
      re 1600
    Preserves spacing and delimiter where possible.
    """
    pattern = re.compile(
        r"^(?P<indent>\s*)(?P<key>re)(?P<pre>\s*)(?P<delim>=|:|\s+)(?P<post>\s*)"
        r"(?P<val>[-+]?(\d+(\.\d*)?|\.\d+)([eEdD][-+]?\d+)?)"
        r"(?P<rest>\s*(?:[#;!].*)?)$",
        re.IGNORECASE | re.MULTILINE,
    )

    match = pattern.search(inputText)
    if not match:
        raise RuntimeError(
            "Could not find an 're' line to edit in input.i3d. "
            "Paste the exact 're' line format and adjust the matcher."
        )

    def repl(m: re.Match) -> str:
        return (
            f"{m.group('indent')}{m.group('key')}{m.group('pre')}{m.group('delim')}"
            f"{m.group('post')}{newRe}{m.group('rest')}"
        )

    return pattern.sub(repl, inputText, count=1)


def write_job_script(caseDir: Path, cfg: Config) -> Path:
    jobPath = caseDir / "job.slurm"
    jobName = f"{cfg.jobNamePrefix}_{caseDir.name}"

    script = f"""#!/bin/bash
#SBATCH --job-name={jobName}
#SBATCH --nodes={cfg.nodes}
#SBATCH --ntasks={cfg.nTasks}
#SBATCH --time={cfg.walltime}
#SBATCH --output=log.out
#SBATCH --error=log.err
#SBATCH --account={cfg.account}

set -euo pipefail

cd "{caseDir}"

srun -n {cfg.mpiRanks} "{cfg.exePath}" input.i3d
"""
    jobPath.write_text(script)
    jobPath.chmod(0o750)
    return jobPath


def run_cmd(cmd: List[str], dryRun: bool, cwd: Optional[Path] = None) -> int:
    where = f" (cwd={cwd})" if cwd else ""
    print(f"+ {' '.join(cmd)}{where}")
    if dryRun:
        return 0
    proc = subprocess.run(cmd, cwd=str(cwd) if cwd else None)
    return proc.returncode


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--root",
        default="/lustre/orion/csc143/proj-shared/pugmire/xcompact3d/ensemble_runs",
        help="Root xcompact3d working directory.",
    )
    parser.add_argument(
        "--ensembleDir",
        default="ensemble",
        help="Ensemble output directory (relative to --root if not absolute).",
    )
    parser.add_argument(
        "--input",
        default="input.i3d",
        help="Base input file path (relative to --root if not absolute).",
    )
    parser.add_argument(
        "--adiosConfig",
        default="adios2_config.xml",
        help="ADIOS2 config file to copy into each run dir (relative to --root if not absolute).",
    )
    parser.add_argument(
        "--reFile",
        default="reynolds_100_samples.txt",
        help="Text file containing Reynolds numbers (one integer per line).",
    )

    parser.add_argument(
        "--exe",
        default="/autofs/nccs-svm1_home2/pugmire/software/andes/Incompact3d/build/bin/xcompact3d",
        help="Path to xcompact3d executable.",
    )

    parser.add_argument("--mpiRanks", type=int, default=32)
    parser.add_argument("--nodes", type=int, default=1)
    parser.add_argument("--ntasks", type=int, default=32)
    parser.add_argument("--account", default="CSC143")
    parser.add_argument("--walltime", default="1:00:00")
    parser.add_argument("--jobNamePrefix", default="xcompact3d")

    parser.add_argument("--submit", action="store_true", help="Submit jobs with sbatch.")
    parser.add_argument("--dryRun", action="store_true", help="Print actions without changing anything.")
    args = parser.parse_args()

    root = Path(args.root).expanduser().resolve()

    ensembleDir = Path(args.ensembleDir)
    if not ensembleDir.is_absolute():
        ensembleDir = root / ensembleDir

    inputPath = Path(args.input)
    if not inputPath.is_absolute():
        inputPath = root / inputPath

    adiosConfigPath = Path(args.adiosConfig)
    if not adiosConfigPath.is_absolute():
        adiosConfigPath = root / adiosConfigPath

    reFile = Path(args.reFile)
    if not reFile.is_absolute():
        reFile = root / reFile

    cfg = Config(
        root=root,
        ensembleDir=ensembleDir,
        inputPath=inputPath,
        adiosConfigPath=adiosConfigPath,
        exePath=Path(args.exe).expanduser(),
        mpiRanks=args.mpiRanks,
        account=args.account,
        walltime=args.walltime,
        nodes=args.nodes,
        nTasks=args.ntasks,
        jobNamePrefix=args.jobNamePrefix,
        submit=args.submit,
        dryRun=args.dryRun,
    )

    if not cfg.inputPath.exists():
        raise FileNotFoundError(f"Base input not found: {cfg.inputPath}")
    if not cfg.adiosConfigPath.exists():
        raise FileNotFoundError(f"ADIOS2 config not found: {cfg.adiosConfigPath}")
    if not reFile.exists():
        raise FileNotFoundError(f"Reynolds list not found: {reFile}")

    cfg.ensembleDir.mkdir(parents=True, exist_ok=True)

    reValues = load_re_values(reFile)

    print(f"Root:        {cfg.root}")
    print(f"EnsembleDir: {cfg.ensembleDir}")
    print(f"Input:       {cfg.inputPath}")
    print(f"ADIOS cfg:   {cfg.adiosConfigPath}")
    print(f"Re file:     {reFile}")
    print(f"Executable:  {cfg.exePath}")
    print(f"Cases:       {len(reValues)}")
    print(f"re values:   {reValues[:10]}{' ...' if len(reValues) > 10 else ''}")

    nSkipped = 0
    nCreated = 0
    nSubmitted = 0

    for reVal in reValues:
        caseDir = cfg.ensembleDir / f"re_{reVal}"
        doneMarker = caseDir / "data.bp5"

        # Skip ONLY if data.bp5 exists AND its contents total size > 0
        if caseDir.exists() and doneMarker.exists():
            sizeBytes = directory_size(doneMarker)
            if sizeBytes > 0:
                print(f"[skip] {caseDir} (data.bp5 size={sizeBytes} bytes)")
                nSkipped += 1
                continue
            else:
                print(f"[rerun] {caseDir} (data.bp5 exists but empty)")

        print(f"[make] {caseDir}")

        if not cfg.dryRun:
            caseDir.mkdir(parents=True, exist_ok=True)

            # Copy input + ADIOS config
            dstInput = caseDir / "input.i3d"
            shutil.copy2(cfg.inputPath, dstInput)
            shutil.copy2(cfg.adiosConfigPath, caseDir / cfg.adiosConfigPath.name)

            # Patch re
            patched = patch_re_in_input(dstInput.read_text(), reVal)
            dstInput.write_text(patched)

        # Write job script
        if cfg.dryRun:
            jobPath = caseDir / "job.slurm"
            print(f"  (would write) {jobPath}")
        else:
            jobPath = write_job_script(caseDir, cfg)

        nCreated += 1

        # Submit
        if cfg.submit:
            rc = run_cmd(["sbatch", str(jobPath)], dryRun=cfg.dryRun, cwd=caseDir)
            if rc != 0:
                print(f"[warn] sbatch failed for {caseDir} (rc={rc})")
            else:
                nSubmitted += 1

    print("\nSummary:")
    print(f"  skipped:   {nSkipped}")
    print(f"  created:   {nCreated}")
    print(f"  submitted: {nSubmitted}")


if __name__ == "__main__":
    main()