# MAT / TXT / CSV → Parquet Converter

Utility script to convert MATLAB and text datasets into **Parquet format** for fast data processing with **Pandas, Spark or Databricks**.  
The tool supports individual files, full folders and recursive dataset conversion.

---

## Supported Input Formats

| Format | Description |
|--------|-------------|
| `.mat` | MATLAB legacy and v7.3 HDF5 |
| `.txt` | Plain text files |
| `.csv` | Comma-separated values |
| `.tsv` | Tab-separated values |

**Output format:** `.parquet`

---

## Features

- Convert **single files or full folders**
- **Recursive dataset conversion**
- Automatic detection of **MATLAB structures**
- Support for **NomStr-like MATLAB datasets**
- **Column selection** by name or index
- **Parallel processing** for large datasets
- Automatic **separator detection** for text files
- Optional **folder structure preservation**

---

## Installation

Clone the repository:

```bash
git clone https://github.com/yourname/mat-to-parquet-loader.git
cd mat-to-parquet-loader
```

Install dependencies:

```bash
pip install -r requirements.txt
```

---

## Usage

### Convert a single file

```bash
python mat_txt_to_parquet_v3.py data.mat
```

Output will be written to:

```
parquet_output/data.parquet
```

### Convert a CSV or TXT file

```bash
python mat_txt_to_parquet_v3.py measurements.csv
```

### Convert an entire folder

```bash
python mat_txt_to_parquet_v3.py ./dataset
```

All supported files inside the folder will be converted.

### Convert a folder recursively

```bash
python mat_txt_to_parquet_v3.py ./dataset -r
```

### Specify an output directory

```bash
python mat_txt_to_parquet_v3.py data.mat -o ./output
```

### Parallel conversion (multi-CPU)

Use several CPU cores to speed up conversion:

```bash
python mat_txt_to_parquet_v3.py ./dataset -r --jobs 4
```

---

## Column Inspection & Selection

### Inspect columns before conversion

To list detected columns in a dataset:

```bash
python mat_txt_to_parquet_v3.py data.mat --list-columns
```

Example output:

```
[0] Time
[1] rpm
[2] torque
[3] temperature
```

> **Recommended** before selecting specific columns.

### Select columns by name

```bash
python mat_txt_to_parquet_v3.py data.mat --columns "Time,rpm,torque"
```

Only the specified columns will be exported.

### Select columns by index

```bash
python mat_txt_to_parquet_v3.py data.mat --column-indexes 0,2,5
```

### Convert a dataset with column selection

```bash
python mat_txt_to_parquet_v3.py ./dataset \
  -r \
  --columns "Time,rpm,torque"
```

### Convert a dataset with column indexes

```bash
python mat_txt_to_parquet_v3.py ./dataset \
  -r \
  --column-indexes 0,1,3
```

---

## CLI Reference

| Argument | Description |
|----------|-------------|
| `file_or_folder` | Path to input file or folder |
| `-o`, `--output` | Output directory (default: `parquet_output/`) |
| `-r`, `--recursive` | Recursively convert subfolders |
| `--jobs N` | Number of parallel workers |
| `--list-columns` | List available columns without converting |
| `--columns "a,b,c"` | Select columns by name |
| `--column-indexes 0,1,2` | Select columns by index |

---

## License

MIT License — see [`LICENSE`](LICENSE) for details.

