#!/usr/bin/env python3

from __future__ import annotations

import argparse
import re
from pathlib import Path

import numpy as np

try:
    from adios2 import Stream
except ImportError as exc:
    raise RuntimeError(
        "Could not import Stream from adios2. "
        "Make sure the ADIOS2 Python module is available."
    ) from exc


def getReFromDir(caseDir: Path) -> str:
    match = re.match(r"re_(.+)", caseDir.name)
    if not match:
        raise ValueError(f"Could not extract Reynolds number from directory name: {caseDir}")
    return match.group(1)


def isScalar(data) -> bool:
    if np.isscalar(data):
        return True

    if isinstance(data, np.ndarray) and data.ndim == 0:
        return True

    return False


def writeVariable(writer: Stream, varName: str, data) -> None:
    if isScalar(data):
        writer.write(varName, data)
        return

    array = np.asarray(data)
    shape = list(array.shape)
    start = [0] * len(shape)
    count = shape
    writer.write(varName, array, shape, start, count)


def extractOneCase(
    bpPath: Path,
    outPath: Path,
    stepIndex: int,
    timestepLabel: int,
    verbose: bool = False,
) -> None:
    print(f"[read ] {bpPath}")
    print(f"[write] {outPath}")

    foundStep = False

    with Stream(str(bpPath), "r") as reader:
        with Stream(str(outPath), "w") as writer:
            for _ in reader.steps():
                currentStep = reader.current_step()

                if currentStep < stepIndex:
                    continue

                if currentStep > stepIndex:
                    break

                foundStep = True

                if verbose:
                    print(f"  current step: {currentStep}")

                varInfoMap = reader.available_variables()
                if not varInfoMap:
                    print(f"  warning: no variables found in step {currentStep}")
                    break

                for varName, varInfo in varInfoMap.items():
                    try:
                        data = reader.read(varName)
                        writeVariable(writer, varName, data)

                        if verbose:
                            if isScalar(data):
                                print(f"    wrote scalar: {varName}")
                            else:
                                array = np.asarray(data)
                                print(f"    wrote array : {varName} shape={array.shape}")

                    except Exception as exc:
                        print(f"  warning: failed to process variable '{varName}': {exc}")

                break

    if not foundStep:
        raise RuntimeError(
            f"Requested timestep {timestepLabel} (zero-based step {stepIndex}) "
            f"was not found in {bpPath}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Extract one timestep from each ensemble BP file into standalone BP files."
    )
    parser.add_argument(
        "--ensembleDir",
        default="ensemble",
        help="Directory containing re_*/data.bp5",
    )
    parser.add_argument(
        "--outputDir",
        default="timestep_30_bp",
        help="Directory where extracted BP files will be written",
    )
    parser.add_argument(
        "--timestep",
        type=int,
        default=30,
        help="Timestep to extract. Default interpretation is zero-based.",
    )
    parser.add_argument(
        "--oneBased",
        action="store_true",
        help="Interpret timestep as one-based and convert to zero-based internally.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print variable-level details while extracting.",
    )

    args = parser.parse_args()

    ensembleDir = Path(args.ensembleDir).expanduser().resolve()
    outputDir = Path(args.outputDir).expanduser().resolve()

    if not ensembleDir.exists():
        raise FileNotFoundError(f"Ensemble directory not found: {ensembleDir}")

    outputDir.mkdir(parents=True, exist_ok=True)

    timestepLabel = args.timestep
    if args.oneBased:
        stepIndex = args.timestep - 1
    else:
        stepIndex = args.timestep

    if stepIndex < 0:
        raise ValueError("Requested timestep must be >= 0")

    caseDirs = sorted([p for p in ensembleDir.glob("re_*") if p.is_dir()])

    if not caseDirs:
        raise RuntimeError(f"No re_* directories found under {ensembleDir}")

    print(f"Ensemble dir : {ensembleDir}")
    print(f"Output dir   : {outputDir}")
    print(f"Timestep     : {timestepLabel}")
    if args.oneBased:
        print(f"Step index   : {stepIndex} (converted from one-based)")
    else:
        print(f"Step index   : {stepIndex} (zero-based)")
    print()

    for caseDir in caseDirs:
        bpPath = caseDir / "data.bp5"
        if not bpPath.exists():
            print(f"[skip ] {caseDir} (missing data.bp5)")
            continue

        reValue = getReFromDir(caseDir)
        outPath = outputDir / f"re_{reValue}_{timestepLabel}.bp"

        try:
            extractOneCase(
                bpPath=bpPath,
                outPath=outPath,
                stepIndex=stepIndex,
                timestepLabel=timestepLabel,
                verbose=args.verbose,
            )
        except Exception as exc:
            print(f"[fail ] {caseDir}: {exc}")

        print()

    print("Done.")


if __name__ == "__main__":
    main()