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

## Installation

Clone the repository:

```bash
git clone https://github.com/yourname/mat-to-parquet-loader.git
cd mat-to-parquet-loader
