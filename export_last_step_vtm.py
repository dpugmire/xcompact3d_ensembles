#!/usr/bin/env pvpython

import argparse
from pathlib import Path
from paraview.simple import *


def already_done(path):
    if not path.exists():
        return False
    if path.stat().st_size == 0:
        return False
    return True


def export_case(bpfile, outfile):

    print(f"Reading: {bpfile}", flush=True)

    reader = ADIOS2VTXReader(FileName=[str(bpfile)])

    # load only critq
    reader.PointArrays = ["critq"]

    UpdatePipeline()

    timesteps = reader.TimestepValues
    last_time = timesteps[-1]

    print(f"Last timestep: {last_time}", flush=True)

    UpdatePipeline(time=last_time)

    # convert double -> float32
    calc = Calculator(Input=reader)
    calc.ResultArrayName = "critq"
    calc.Function = "float(critq)"
    calc.ResultArrayType = "Float"

    SaveData(str(outfile), proxy=calc)

    print(f"Wrote: {outfile}", flush=True)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--ensembleDir",
        default="./ensemble",
        help="Directory containing re_* runs",
    )

    parser.add_argument(
        "--outputDir",
        default="vtk_critq_float",
        help="Output directory",
    )

    args = parser.parse_args()

    ensemble_dir = Path(args.ensembleDir).resolve()
    output_dir = Path(args.outputDir).resolve()

    print("Working directory:", Path.cwd(), flush=True)
    print("Ensemble directory:", ensemble_dir, flush=True)

    if not ensemble_dir.exists():
        print("ERROR: ensemble directory not found")
        return

    output_dir.mkdir(exist_ok=True)

    case_dirs = sorted(ensemble_dir.glob("re_*"))

    print("Found", len(case_dirs), "cases", flush=True)

    for case in case_dirs:

        bpfile = case / "data.bp5"

        if not bpfile.exists():
            print("Skipping", case, "(missing data.bp5)")
            continue

        re_val = case.name.split("_")[1]

        outfile = output_dir / f"re_{re_val}_critq.vti"

        if already_done(outfile):
            print("Skipping completed:", outfile)
            continue

        try:
            export_case(bpfile, outfile)
        except Exception as e:
            print("Failed:", case, e)

    print("Done.", flush=True)


if __name__ == "__main__":
    main()