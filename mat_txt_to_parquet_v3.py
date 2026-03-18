
#!/usr/bin/env python3
"""
MAT / TXT / CSV / TSV -> Parquet converter

Features
--------
- Convert one file, many files, or whole folders
- Recursive folder scan
- MATLAB legacy .mat (scipy.io.loadmat)
- MATLAB v7.3 .mat (HDF5 via h5py)
- Automatic structure detection
- Optional parallel conversion
- Progress bar with tqdm
- Optional column selection by names or indexes
- Optional keep_idx for NomStr-like MATLAB structures
- Optional delimiter override for text files

Examples
--------
python mat_txt_to_parquet_v3.py data.mat
python mat_txt_to_parquet_v3.py ./folder -r -o ./out
python mat_txt_to_parquet_v3.py ./folder -r --jobs 4
python mat_txt_to_parquet_v3.py data.mat --keep-idx 1,2,3,4,7
python mat_txt_to_parquet_v3.py data.mat --columns "Time,rpm,Temp"
python mat_txt_to_parquet_v3.py data.mat --column-indexes 0,2,5
python mat_txt_to_parquet_v3.py data.txt --sep ";"
"""

import argparse
import os
import sys
import traceback
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
import pandas as pd

try:
    import h5py
except Exception:
    h5py = None

try:
    from scipy.io import loadmat
except Exception:
    loadmat = None

try:
    from tqdm import tqdm
except Exception:
    tqdm = None


SUPPORTED_EXTS = {".mat", ".txt", ".csv", ".tsv"}


def eprint(*args, **kwargs):
    print(*args, file=sys.stderr, **kwargs)


def parse_int_list(s):
    if not s:
        return None
    out = []
    for x in s.split(","):
        x = x.strip()
        if x:
            out.append(int(x))
    return out or None


def parse_str_list(s):
    if not s:
        return None
    out = []
    for x in s.split(","):
        x = x.strip()
        if x:
            out.append(x)
    return out or None


def decode_ascii_column_vector(arr):
    try:
        flat = np.asarray(arr).reshape(-1).astype(int)
        if flat.size == 0:
            return None
        if flat.max() > 255 or flat.min() < 0:
            return None
        return "".join(chr(x) for x in flat if x != 0)
    except Exception:
        return None


def is_hdf5_mat(path):
    if h5py is None:
        return False
    try:
        return h5py.is_hdf5(path)
    except Exception:
        return False


def sanitize_column_name(name, fallback):
    if name is None:
        return fallback
    name = str(name).strip()
    if not name:
        return fallback
    return name


def make_unique_columns(cols):
    seen = {}
    out = []
    for c in cols:
        base = str(c)
        if base not in seen:
            seen[base] = 0
            out.append(base)
        else:
            seen[base] += 1
            out.append(f"{base}__{seen[base]}")
    return out


def fast_flatten_numeric(arr):
    arr = np.asarray(arr)
    if arr.ndim == 0:
        return arr.reshape(1)
    return arr.reshape(-1)


def align_dict_lengths(dictionary):
    if not dictionary:
        raise ValueError("No data extracted.")
    lengths = [len(v) for v in dictionary.values() if len(v) > 0]
    if not lengths:
        raise ValueError("Extracted arrays are empty.")
    min_len = min(lengths)
    return {k: np.asarray(v)[:min_len] for k, v in dictionary.items()}


def read_hdf5_dataset(f, ref):
    try:
        return f[ref][:]
    except Exception:
        return None


def extract_nomstr_like_v73(f, root, keep_idx=None):
    required = {"ytitle", "yunits", "data"}
    if not hasattr(root, "keys") or not required.issubset(set(root.keys())):
        return None

    refs_title = root["ytitle"][:]
    refs_units = root["yunits"][:]
    refs_data = root["data"][:]

    n = refs_title.shape[0]
    titles = []

    for i in range(n):
        ds_title = read_hdf5_dataset(f, refs_title[i, 0])
        ds_unit = read_hdf5_dataset(f, refs_units[i, 0])

        txt = decode_ascii_column_vector(ds_title)
        unit = decode_ascii_column_vector(ds_unit)

        txt = sanitize_column_name(txt, f"var_{i}")
        if unit:
            titles.append(f"{txt}({unit})")
        else:
            titles.append(txt)

    if keep_idx is None:
        keep_idx = list(range(n))

    data_dict = {}
    for i in keep_idx:
        if i < 0 or i >= n:
            continue
        data = read_hdf5_dataset(f, refs_data[i, 0])
        if data is None:
            continue
        data_dict[titles[i]] = fast_flatten_numeric(data)

    if not data_dict:
        return None

    data_dict = align_dict_lengths(data_dict)
    df = pd.DataFrame(data_dict)
    df.columns = make_unique_columns(df.columns)
    return df


def extract_generic_v73_numeric(f):
    data_dict = {}

    def visit(name, obj):
        try:
            if not isinstance(obj, h5py.Dataset):
                return
            arr = obj[()]
            arr = np.asarray(arr)

            if arr.dtype.kind not in "biuf":
                return

            if arr.size == 0:
                return

            if arr.ndim > 2 and min(arr.shape) > 1:
                return

            flat = fast_flatten_numeric(arr)
            if flat.size == 0:
                return

            colname = name.replace("/", "__")
            data_dict[colname] = flat
        except Exception:
            return

    f.visititems(visit)

    if not data_dict:
        raise ValueError("No numeric datasets found in v7.3 MAT.")

    data_dict = align_dict_lengths(data_dict)
    df = pd.DataFrame(data_dict)
    df.columns = make_unique_columns(df.columns)
    return df


def load_mat_v73(path, keep_idx=None):
    if h5py is None:
        raise ImportError("h5py is required to read MATLAB v7.3 files.")

    with h5py.File(path, "r") as f:
        if "NomStr" in f:
            df = extract_nomstr_like_v73(f, f["NomStr"], keep_idx=keep_idx)
            if df is not None:
                return df

        for key in f.keys():
            try:
                grp = f[key]
                df = extract_nomstr_like_v73(f, grp, keep_idx=keep_idx)
                if df is not None:
                    return df
            except Exception:
                continue

        return extract_generic_v73_numeric(f)


def matlab_to_dataframe_legacy(data):
    # Specific common case: object matrix named Results
    if "Results" in data:
        try:
            results = data["Results"]
            if isinstance(results, np.ndarray) and results.dtype == object and results.ndim == 2:
                cols = {}
                for j in range(results.shape[1]):
                    try:
                        item = results[:, j]
                        vals = []
                        ok = True
                        for x in item:
                            arr = np.asarray(x).reshape(-1)
                            if arr.size != 1:
                                ok = False
                                break
                            vals.append(arr[0])
                        if ok:
                            cols[f"Results_col_{j}"] = np.asarray(vals)
                    except Exception:
                        continue
                if cols:
                    cols = align_dict_lengths(cols)
                    return pd.DataFrame(cols)
        except Exception:
            pass

    numeric_vars = {}
    for k, v in data.items():
        if k.startswith("__"):
            continue
        if not isinstance(v, np.ndarray):
            continue
        if v.dtype.kind not in "biuf":
            continue
        if v.size == 0:
            continue

        if v.ndim <= 2:
            numeric_vars[k] = fast_flatten_numeric(v)

    if not numeric_vars:
        raise ValueError("No usable numeric arrays found in legacy MAT.")

    numeric_vars = align_dict_lengths(numeric_vars)
    df = pd.DataFrame(numeric_vars)
    df.columns = make_unique_columns(df.columns)
    return df


def load_mat_legacy(path):
    if loadmat is None:
        raise ImportError("scipy is required to read legacy MATLAB files.")
    data = loadmat(path)
    return matlab_to_dataframe_legacy(data)


def load_text_table(path, sep=None, encoding="utf-8"):
    tried = []
    if sep is not None:
        seps = [sep]
    else:
        seps = [None, ",", ";", "\t", "|"]

    for s in seps:
        try:
            if s is None:
                df = pd.read_csv(path, sep=None, engine="python", encoding=encoding)
            else:
                df = pd.read_csv(path, sep=s, engine="python", encoding=encoding)
            if df.shape[1] >= 1:
                return df
        except Exception as e:
            tried.append(str(e))

    raise ValueError("Unable to parse text file with tested separators.")


def select_columns(df, columns=None, column_indexes=None):
    if columns:
        missing = [c for c in columns if c not in df.columns]
        if missing:
            raise ValueError(f"Requested columns not found: {missing}")
        df = df.loc[:, columns]

    if column_indexes:
        bad = [i for i in column_indexes if i < 0 or i >= len(df.columns)]
        if bad:
            raise ValueError(f"Requested column indexes out of range: {bad}")
        df = df.iloc[:, column_indexes]

    return df


def load_any(path, keep_idx=None, sep=None):
    ext = Path(path).suffix.lower()

    if ext == ".mat":
        if is_hdf5_mat(path):
            return load_mat_v73(path, keep_idx=keep_idx)
        return load_mat_legacy(path)

    if ext in {".txt", ".csv", ".tsv"}:
        return load_text_table(path, sep=sep)

    raise ValueError(f"Unsupported extension: {ext}")


def build_output_path(input_path, input_root, output_dir, preserve_tree):
    input_path = Path(input_path)
    output_dir = Path(output_dir)

    if preserve_tree and input_root is not None:
        rel = input_path.relative_to(input_root)
        out_path = output_dir / rel
        out_path = out_path.with_suffix(".parquet")
    else:
        out_path = output_dir / f"{input_path.stem}.parquet"

    out_path.parent.mkdir(parents=True, exist_ok=True)
    return out_path


def convert_one(
    path,
    output_dir,
    keep_idx=None,
    columns=None,
    column_indexes=None,
    sep=None,
    preserve_tree=False,
    input_root=None,
):
    path = Path(path)
    df = load_any(path, keep_idx=keep_idx, sep=sep)
    df = select_columns(df, columns=columns, column_indexes=column_indexes)

    out_path = build_output_path(path, input_root=input_root, output_dir=output_dir, preserve_tree=preserve_tree)
    df.to_parquet(out_path, index=False)

    return {
        "status": "ok",
        "input": str(path),
        "output": str(out_path),
        "shape": tuple(df.shape),
        "columns": list(df.columns),
    }


def convert_one_safe(kwargs):
    try:
        return convert_one(**kwargs)
    except Exception as e:
        return {
            "status": "error",
            "input": str(kwargs.get("path")),
            "error": str(e),
            "traceback": traceback.format_exc(limit=2),
        }


def collect_files(inputs, recursive=False):
    files = []
    roots = {}

    for raw in inputs:
        p = Path(raw)
        if not p.exists():
            eprint(f"[WARN] Path not found: {p}")
            continue

        if p.is_file():
            if p.suffix.lower() in SUPPORTED_EXTS:
                files.append(p)
                roots[str(p)] = p.parent
            continue

        pattern_iter = p.rglob("*") if recursive else p.glob("*")
        for fp in pattern_iter:
            if fp.is_file() and fp.suffix.lower() in SUPPORTED_EXTS:
                files.append(fp)
                roots[str(fp)] = p

    # de-duplicate while preserving order
    uniq = []
    seen = set()
    for f in files:
        sf = str(f.resolve())
        if sf not in seen:
            seen.add(sf)
            uniq.append(f)
    return uniq, roots


def list_columns_for_file(path, keep_idx=None, sep=None):
    df = load_any(path, keep_idx=keep_idx, sep=sep)
    return list(df.columns)


def print_columns_table(cols):
    print("\nColonnes détectées :")
    for i, c in enumerate(cols):
        print(f"  [{i}] {c}")
    print()


def make_tasks(files, roots, args):
    tasks = []
    for f in files:
        tasks.append({
            "path": str(f),
            "output_dir": str(args.output),
            "keep_idx": args.keep_idx,
            "columns": args.columns,
            "column_indexes": args.column_indexes,
            "sep": args.sep,
            "preserve_tree": args.preserve_tree,
            "input_root": str(roots[str(f)]) if args.preserve_tree else None,
        })
    return tasks


def get_progress_iter(total):
    if tqdm is None:
        return None
    return tqdm(total=total, desc="Conversion", unit="file")


def main():
    parser = argparse.ArgumentParser(
        description="Convert .mat / .txt / .csv / .tsv files to Parquet with folder support, column selection, and parallel processing."
    )
    parser.add_argument("inputs", nargs="+", help="Files and/or folders to convert.")
    parser.add_argument("-o", "--output", default="parquet_output", help="Output directory.")
    parser.add_argument("-r", "--recursive", action="store_true", help="Scan folders recursively.")
    parser.add_argument("--jobs", type=int, default=1, help="Number of parallel processes.")
    parser.add_argument("--keep-idx", type=parse_int_list, help="For NomStr-like MAT structures, keep only these indexes. Example: 1,2,3,4")
    parser.add_argument("--columns", type=parse_str_list, help='Keep only these column names. Example: "Time,rpm,Temp"')
    parser.add_argument("--column-indexes", type=parse_int_list, help="Keep only these column indexes. Example: 0,2,5")
    parser.add_argument("--sep", default=None, help='Delimiter override for txt/csv/tsv. Example: ";" or "\\t"')
    parser.add_argument("--preserve-tree", action="store_true", help="Preserve input folder structure inside output directory.")
    parser.add_argument("--list-columns", action="store_true", help="Only inspect first matching file and print detected columns.")
    parser.add_argument("--fail-fast", action="store_true", help="Stop on first error.")
    args = parser.parse_args()

    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    files, roots = collect_files(args.inputs, recursive=args.recursive)
    if not files:
        print("No supported files found.")
        sys.exit(1)

    if args.list_columns:
        first = files[0]
        cols = list_columns_for_file(first, keep_idx=args.keep_idx, sep=args.sep)
        print(f"Fichier inspecté : {first}")
        print_columns_table(cols)
        return

    tasks = make_tasks(files, roots, args)

    results = []
    errors = 0

    if args.jobs and args.jobs > 1 and len(tasks) > 1:
        pbar = get_progress_iter(len(tasks))
        with ProcessPoolExecutor(max_workers=args.jobs) as ex:
            futures = [ex.submit(convert_one_safe, task) for task in tasks]
            for fut in as_completed(futures):
                res = fut.result()
                results.append(res)
                if pbar is not None:
                    pbar.update(1)

                if res["status"] == "ok":
                    print(f"[OK] {res['input']} -> {res['output']}  shape={res['shape']}")
                else:
                    errors += 1
                    eprint(f"[ERROR] {res['input']} -> {res['error']}")
                    if args.fail_fast:
                        if pbar is not None:
                            pbar.close()
                        sys.exit(2)

        if pbar is not None:
            pbar.close()
    else:
        pbar = get_progress_iter(len(tasks))
        for task in tasks:
            res = convert_one_safe(task)
            results.append(res)
            if pbar is not None:
                pbar.update(1)

            if res["status"] == "ok":
                print(f"[OK] {res['input']} -> {res['output']}  shape={res['shape']}")
            else:
                errors += 1
                eprint(f"[ERROR] {res['input']} -> {res['error']}")
                if args.fail_fast:
                    if pbar is not None:
                        pbar.close()
                    sys.exit(2)

        if pbar is not None:
            pbar.close()

    ok_count = sum(r["status"] == "ok" for r in results)
    print(f"\nDone. Success: {ok_count} | Errors: {errors} | Total: {len(results)}")

    if errors:
        sys.exit(2)


if __name__ == "__main__":
    main()
