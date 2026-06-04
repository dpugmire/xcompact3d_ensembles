#!/usr/bin/env pvpython

import argparse
from pathlib import Path
from paraview.simple import *


def already_done(path):
    return path.exists() and path.stat().st_size > 0


def export_case(bpfile, outfile):

    print(f"Reading: {bpfile}", flush=True)

    reader = ADIOS2VTXReader(FileName=[str(bpfile)])

    UpdatePipeline()

    timesteps = reader.TimestepValues
    last_time = timesteps[-1]

    print(f"Last timestep: {last_time}", flush=True)

    UpdatePipeline(time=last_time)

    keep = PassArrays(Input=reader)
    keep.PointDataArrays = ["critq"]
    keep.CellDataArrays = []

    SaveData(str(outfile), proxy=keep)

    print(f"Wrote: {outfile}", flush=True)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--ensembleDir",
        default="./ensemble",
        help="Directory containing re_* runs"
    )

    parser.add_argument(
        "--outputDir",
        default="vtk_critq_float",
        help="Output directory"
    )

    parser.add_argument(
        "--skipRe",
        default="",
        help="Comma separated Reynolds numbers to skip"
    )

    args = parser.parse_args()

    skip_re = set()

    if args.skipRe:
        skip_re = {x.strip() for x in args.skipRe.split(",")}

    ensemble_dir = Path(args.ensembleDir).resolve()
    output_dir = Path(args.outputDir).resolve()

    print("Working directory:", Path.cwd())
    print("Ensemble directory:", ensemble_dir)

    output_dir.mkdir(exist_ok=True)

    case_dirs = sorted(ensemble_dir.glob("re_*"))

    print("Found", len(case_dirs), "cases")

    for case in case_dirs:

        re_val = case.name.split("_")[1]

        if re_val in skip_re:
            print("Skipping re =", re_val)
            continue

        bpfile = case / "data.bp5"

        if not bpfile.exists():
            continue

        outfile = output_dir / f"re_{re_val}_critq.vtm"

        if already_done(outfile):
            print("Skipping completed:", outfile)
            continue

        try:
            export_case(bpfile, outfile)
        except Exception as e:
            print("Failed:", case, e)

    print("Done.")


if __name__ == "__main__":
    main()