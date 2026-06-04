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

    # combine MPI pieces but keep structured grid
    redist = RedistributeDataSet(Input=reader)

    # keep only critq
    keep = PassArrays(Input=redist)
    keep.PointDataArrays = ["critq"]

    # convert critq to float32
    prog = ProgrammableFilter(Input=keep)
    prog.Script = """
import numpy as np
from vtk.util.numpy_support import vtk_to_numpy, numpy_to_vtk

inp = self.GetInput()
out = self.GetOutput()

out.ShallowCopy(inp)

arr = inp.GetPointData().GetArray("critq")
np_arr = vtk_to_numpy(arr).astype(np.float32)

vtk_arr = numpy_to_vtk(np_arr)
vtk_arr.SetName("critq")

out.GetPointData().RemoveArray("critq")
out.GetPointData().AddArray(vtk_arr)
out.GetPointData().SetActiveScalars("critq")
"""

    writer = XMLImageDataWriter(
        FileName=str(outfile),
        Input=prog
    )

    writer.UpdatePipeline()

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

    args = parser.parse_args()

    ensemble_dir = Path(args.ensembleDir).resolve()
    output_dir = Path(args.outputDir).resolve()

    print("Working directory:", Path.cwd())
    print("Ensemble directory:", ensemble_dir)

    output_dir.mkdir(exist_ok=True)

    case_dirs = sorted(ensemble_dir.glob("re_*"))

    print("Found", len(case_dirs), "cases")

    for case in case_dirs:

        bpfile = case / "data.bp5"

        if not bpfile.exists():
            continue

        re_val = case.name.split("_")[1]

        outfile = output_dir / f"re_{re_val}_critq.vti"

        if already_done(outfile):
            print("Skipping", outfile)
            continue

        try:
            export_case(bpfile, outfile)
        except Exception as e:
            print("Failed:", case, e)

    print("Done.")


if __name__ == "__main__":
    main()