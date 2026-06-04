#!/usr/bin/env pvpython

from pathlib import Path
from paraview.simple import *


def export_last_timestep(bp_path, out_path):

    print(f"Reading: {bp_path}", flush=True)

    reader = ADIOS2VTXReader(FileName=[str(bp_path)])

    UpdatePipeline()

    timesteps = reader.TimestepValues

    if not timesteps:
        print("  No timesteps found", flush=True)
        return

    last_time = timesteps[-1]

    print(f"  Last timestep: {last_time}", flush=True)

    UpdatePipeline(time=last_time)

    SaveData(str(out_path), proxy=reader)

    print(f"  Wrote: {out_path}", flush=True)


def main():

    ensemble_dir = Path("/lustre/orion/csc143/proj-shared/pugmire/xcompact3d/ensemble_runs/ensemble")
    output_dir = Path("vtk_last_step")

    print("Searching for runs in:", ensemble_dir, flush=True)

    if not ensemble_dir.exists():
        print("ERROR: ensemble directory not found", flush=True)
        return

    output_dir.mkdir(exist_ok=True)

    case_dirs = sorted(ensemble_dir.glob("re_*"))

    print("Found", len(case_dirs), "cases", flush=True)

    for case in case_dirs:

        bp_path = case / "data.bp5"

        if not bp_path.exists():
            print("Skipping", case, "(no data.bp5)", flush=True)
            continue

        re_val = case.name.split("_")[1]

        out_file = output_dir / f"re_{re_val}_last.vti"

        try:
            export_last_timestep(bp_path, out_file)
        except Exception as e:
            print("Failed:", case, e, flush=True)

    print("Done.", flush=True)


if __name__ == "__main__":
    main()