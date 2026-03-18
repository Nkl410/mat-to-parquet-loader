# MAT / TXT / CSV → Parquet Converter

Utility script to convert MATLAB and text datasets into **Parquet format** for fast data processing with **Pandas, Spark or Databricks**.

The tool supports individual files, full folders and recursive dataset conversion.

---

## Supported input formats

- `.mat` (MATLAB legacy and v7.3 HDF5)
- `.txt`
- `.csv`
- `.tsv`

Output format:

- `.parquet`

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

## Exemples

Examples
Convert a single file
python mat_txt_to_parquet_v3.py data.mat

Output will be written to:

parquet_output/data.parquet
Convert a CSV or TXT file
python mat_txt_to_parquet_v3.py measurements.csv
Convert an entire folder
python mat_txt_to_parquet_v3.py ./dataset

All supported files inside the folder will be converted.

Convert a folder recursively

To include all subfolders:

python mat_txt_to_parquet_v3.py ./dataset -r
Specify an output directory
python mat_txt_to_parquet_v3.py data.mat -o ./output
Parallel conversion (multi-CPU)

Use several CPU cores to speed up conversion:

python mat_txt_to_parquet_v3.py ./dataset -r --jobs 4
Inspect Columns Before Conversion

To list detected columns in a dataset:

python mat_txt_to_parquet_v3.py data.mat --list-columns

Example output:

[0] Time
[1] rpm
[2] torque
[3] temperature

This step is recommended before selecting specific columns.

Column Selection
Select columns by name
python mat_txt_to_parquet_v3.py data.mat --columns "Time,rpm,torque"

Only the specified columns will be exported.

Select columns by index
python mat_txt_to_parquet_v3.py data.mat --column-indexes 0,2,5
Convert dataset with column selection
python mat_txt_to_parquet_v3.py ./dataset \
-r \
--columns "Time,rpm,torque"
Convert dataset with column indexes
python mat_txt_to_parquet_v3.py ./dataset \
-r \
--column-indexes 0,1,3

## Installation

Clone the repository:

```bash
git clone https://github.com/yourname/mat-to-parquet-loader.git
cd mat-to-parquet-loader
