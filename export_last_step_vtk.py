#!/usr/bin/env pvpython

from pathlib import Path
from paraview.simple import *


def export_last_timestep(bp_path, out_path):

    print(f"Reading: {bp_path}", flush=True)

    reader = ADIOS2VTXReader(FileName=[str(bp_path)])

    UpdatePipeline()

    timesteps = reader.TimestepValues

    if not timesteps:
        print("No timesteps found")
        return

    last_time = timesteps[-1]

    print(f"Last timestep: {last_time}", flush=True)

    UpdatePipeline(time=last_time)

    # explicitly create a VTK XML writer
    writer = XMLImageDataWriter(
        FileName=str(out_path),
        Input=reader
    )

    writer.UpdatePipeline()

    print(f"Wrote: {out_path}", flush=True)


def main():

    ensemble_dir = Path("/lustre/orion/csc143/proj-shared/pugmire/xcompact3d/ensemble_runs/ensemble")
    output_dir = Path("vtk_last_step")

    print("Searching for runs in:", ensemble_dir, flush=True)

    output_dir.mkdir(exist_ok=True)

    case_dirs = sorted(ensemble_dir.glob("re_*"))

    print("Found", len(case_dirs), "cases", flush=True)

    for case in case_dirs:

        bp_path = case / "data.bp5"

        if not bp_path.exists():
            print("Skipping", case)
            continue

        re_val = case.name.split("_")[1]

        out_file = output_dir / f"re_{re_val}_last.vti"

        try:
            export_last_timestep(bp_path, out_file)
        except Exception as e:
            print("Failed:", case, e)

    print("Done.")


if __name__ == "__main__":
    main()