"""Create a local, offline TimesFM forecast cache for the Intel order panel."""
import argparse
import hashlib
from importlib.metadata import version
import os
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from extensions.statistical import forecast as fc

CACHE = HERE / "timesfm_outputs.npz"
REVISION = "1d952420fba87f3c6dee4f240de0f1a0fbc790e3"
DIGEST = "2f776efe6245e42b24bc4153ffdf61810140210e4bd3b01fb21f7aa779ab6ce8"
VERSION = "2.0.2"
LENGTHS = (4, 8, 12, 16, 24, 32)
FIXED_LENGTHS = (4, 8, 12, 16)
CUTOFFS = (83, 135)
GAPS = ("zero", "carry")


def short_sample(panel, length, fixed_age=None):
    """One forecast per pair. Only score complete outcomes, without imputing gaps."""
    age = length if fixed_age is None else fixed_age
    if not 1 <= length <= age:
        raise ValueError("History must fit inside the observation period")
    keys, inputs, outcomes = [], [], []
    eligible = 0
    for key, series in sorted(panel.items()):
        first = min(series)
        t = first + age
        if first == 1 or t + 3 > 187 or any(w not in series for w in range(first, t)):
            continue
        eligible += 1
        if all(w in series for w in range(t, t + 4)):
            keys.append(key)
            inputs.append([series[w] for w in range(t - length, t)])
            outcomes.append([series[w] for w in range(t, t + 4)])
    return keys, np.asarray(inputs), np.asarray(outcomes), eligible


def short_designs():
    for length in LENGTHS:
        yield "first", length, None, f"short_{length}"
    for length in FIXED_LENGTHS:
        yield "same", length, 16, f"same_{length}"


def rolling_contexts(x, cutoff):
    """At zero-based origin t the latest visible order is x[t - 1]."""
    first = cutoff - fc.CALIB - 3
    if first < fc.WINDOW:
        raise ValueError("Insufficient warm-up history")
    return np.stack([x[t - fc.WINDOW:t].T for t in range(first, len(x))])


def input_groups(panel):
    for _, length, age, key in short_designs():
        yield key, short_sample(panel, length, age)[1]
    for cutoff in reversed(CUTOFFS):
        for gap in GAPS:
            c = fc.plan.cohort(panel, cutoff, 52, gap)
            yield f"inv_{cutoff}_{gap}", rolling_contexts(c.orders[:, c.active], cutoff)


def fingerprint(arr):
    return hashlib.sha256(np.ascontiguousarray(arr, dtype="<i8").tobytes()).hexdigest()


def checked_forecasts(cache, groups):
    """Reject stale caches, reordered inputs or invalid model outputs."""
    if cache["checkpoint"] != DIGEST or cache["version"] != VERSION:
        raise ValueError("Unexpected TimesFM checkpoint or package version")
    result = {}
    for name, inputs in groups:
        if cache[name + "_hash"] != fingerprint(inputs):
            raise ValueError(f"Input mismatch for {name}")
        values = cache[name]
        if (values.shape != (*inputs.shape[:-1], 4, 2)
                or not np.isfinite(values).all() or (values < 0).any()):
            raise ValueError(f"Invalid forecasts for {name}")
        result[name] = values
    return result


def unique_contexts(groups):
    """Reuse a forecast only when every visible weekly count is identical."""
    lookup, rows, positions = {}, [], {}
    for name, arr in groups:
        indices = []
        for row in arr.reshape(-1, arr.shape[-1]):
            key = tuple(row)
            if key not in lookup:
                lookup[key] = len(rows)
                rows.append(row.astype(np.float32))
            indices.append(lookup[key])
        positions[name] = np.array(indices).reshape(arr.shape[:-1])
    return rows, positions


def verify_weights(path):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != DIGEST:
            raise ValueError(f"Expected Google TimesFM 2.5 checkpoint {REVISION}")


def generate(panel, weights, output):
    if output.suffix != ".npz":
        raise ValueError("Use a .npz forecast cache")
    verify_weights(weights)
    os.environ["HF_HUB_OFFLINE"] = "1"
    import torch
    import timesfm

    if version("timesfm") != VERSION:
        raise ValueError(f"This inference configuration requires timesfm=={VERSION}")
    torch.set_num_threads(6)
    torch.manual_seed(42)
    model = timesfm.TimesFM_2p5_200M_torch(torch_compile=False)
    model.load_checkpoint(str(weights), torch_compile=False)
    model.model.eval()
    # A single 32-week patch. Avoid normalizing again over left-padding zeros.
    model.compile(timesfm.ForecastConfig(
        max_context=32, max_horizon=128, per_core_batch_size=256,
        normalize_inputs=False, use_continuous_quantile_head=True,
        force_flip_invariance=False, infer_is_positive=True, fix_quantile_crossing=True,
    ))
    print("TimesFM", VERSION, "torch", torch.__version__, "device", model.model.device)
    groups = list(input_groups(panel))
    rows, positions = unique_contexts(groups)
    chunks = []
    with torch.inference_mode():
        for i in range(0, len(rows), 2048):
            batch = rows[i:i + 2048]
            point, full = model.forecast(horizon=4, inputs=batch.copy())
            if full.shape != (len(batch), 4, 10):
                raise ValueError("Unexpected model output shape")
            np.testing.assert_allclose(point, full[..., 5])
            chunks.append(full[..., [0, 5]])  # Mean and median per forecast week.
            print(f"{i + len(batch):,} / {len(rows):,} distinct contexts", flush=True)
    forecasts = np.concatenate(chunks)
    cache = {"checkpoint": np.array(DIGEST), "torch": np.array(str(torch.__version__)),
             "version": np.array(VERSION)}
    for name, arr in groups:
        cache[name] = forecasts[positions[name]]
        cache[name + "_hash"] = np.array(fingerprint(arr))
    checked_forecasts(cache, groups)
    output.parent.mkdir(exist_ok=True, parents=True)
    temp = output.with_suffix(".npz.tmp")
    with temp.open("wb") as stream:
        np.savez_compressed(stream, **cache)
    temp.replace(output)
    print("Saved", output.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="Unmodified msom.2020.0933.csv")
    parser.add_argument("weights", type=Path, help="Local model.safetensors file")
    parser.add_argument("--cache", type=Path, default=CACHE)
    args = parser.parse_args()
    generate(fc.read_orders(args.csv), args.weights, args.cache)
