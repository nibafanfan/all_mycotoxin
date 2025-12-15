# Chemical Toxicity Prediction Pipeline

This pipeline processes chemical compounds and queries the ChemProp Transformer API to obtain toxicity predictions across multiple assays.

## Overview

The pipeline takes a list of chemicals (in SMILES or InChI format) and:
1. Converts SMILES to InChI format if needed
2. Queries the ChemProp Transformer API for each chemical
3. Saves detailed predictions and a summary CSV with toxicity categories

## Installation

### Prerequisites
- Python 3.7 or higher
- pip package manager

### Setup

1. Install required packages:
```bash
pip install -r requirements.txt
```

**Note:** RDKit installation may require conda if pip installation fails:
```bash
conda install -c conda-forge rdkit
```

## Input Format

Create a CSV file with your chemicals. The file should have at minimum:
- A `name` column with the chemical name
- Either a `smiles` column (SMILES notation) or `inchi` column (InChI identifier)

### Example CSV Format

The pipeline auto-detects delimiters (comma or semicolon) and handles various column name formats:

**Comma-delimited:**
```csv
name,smiles
Aflatoxin B1,COc1cc2c(c3oc(=O)c4c(c13)CCC4=O)[C@@H]1C=CO[C@@H]1O2
Benzene,c1ccccc1
```

**Semicolon-delimited (like your mycotoxins_tmap_final CSV):**
```csv
name;cid;SMILES;category
Aflatoxin B1;90657477;COc1cc2c(c3oc(=O)c4c(c13)CCC4=O)[C@@H]1C=CO[C@@H]1O2;aflatoxins
```

**Or with InChI:**
```csv
name,inchi
Benzene,InChI=1S/C6H6/c1-2-4-6-5-3-1/h1-6H
```

The pipeline handles both uppercase (SMILES) and lowercase (smiles) column names.

## Usage

### Basic Usage

**Test with a few chemicals first:**
```bash
python chemical_prediction_pipeline.py --input "mycotoxins_tmap_final (1).csv" --output test_results --limit 10
```

**Process all 4,359 mycotoxins:**
```bash
python chemical_prediction_pipeline.py --input "mycotoxins_tmap_final (1).csv" --output mycotoxin_predictions
```

This will:
- Process all chemicals in your CSV file
- Save detailed predictions to `mycotoxin_predictions.json`
- Save a summary CSV to `mycotoxin_predictions_summary.csv`

### Advanced Options

**Custom delay between requests:**
```bash
python chemical_prediction_pipeline.py --input "mycotoxins_tmap_final (1).csv" --output results --delay 1.0
```

**Resume from previous run (if interrupted):**
```bash
python chemical_prediction_pipeline.py --input "mycotoxins_tmap_final (1).csv" --output results --resume
```

**Process only first N chemicals (for testing):**
```bash
python chemical_prediction_pipeline.py --input "mycotoxins_tmap_final (1).csv" --output test --limit 50
```

**View all options:**
```bash
python chemical_prediction_pipeline.py --help
```

## Output Files

### 1. Full Results (JSON)
`{output}.json` contains complete API responses with:
- Chemical name and InChI
- Timestamp
- All prediction results from multiple assays
- Detailed toxicity categories with strength scores and reasoning

### 2. Summary (CSV)
`{output}_summary.csv` contains a tabular summary with:
- Chemical name, PubChem CID, and mycotoxin category
- Original SMILES and converted InChI
- Number of assays performed
- Strength scores for major toxicity categories:
  - Neurotoxicity
  - Carcinogenicity
  - Hepatotoxicity
  - Mutagenicity
  - Endocrine disruption
  - Chronic toxicity
- Complete list of all detected toxicity categories

## API Information

**Endpoint:** `http://chemprop-transformer-alb-2126755060.us-east-1.elb.amazonaws.com/predict_all`

**Format:** `GET /predict_all?inchi={InChI_identifier}`

The API returns predictions from multiple bioassays with toxicity categories, confidence scores, and reasoning.

## Features

- **SMILES to InChI conversion:** Automatically converts SMILES notation to InChI using RDKit
- **Progress bar:** Visual progress bar with real-time statistics (success/failed counts)
- **Auto-save:** Saves progress every 50 chemicals to prevent data loss
- **Interrupt protection:** Gracefully handles Ctrl+C, crashes, and signals - always saves progress
- **Resume capability:** Can resume interrupted runs without re-processing
- **Robust error handling:** Continues processing even if some chemicals fail
- **Rate limiting:** Configurable delay between requests to avoid overwhelming the API
- **Comprehensive output:** Both detailed JSON and summary CSV formats

## Example Workflow

### For Your 4,359 Mycotoxin Dataset

1. **Test with a small batch first:**
```bash
python chemical_prediction_pipeline.py \
  --input "mycotoxins_tmap_final (1).csv" \
  --output test_run \
  --limit 10
```

2. **Run the full dataset:**
```bash
python chemical_prediction_pipeline.py \
  --input "mycotoxins_tmap_final (1).csv" \
  --output mycotoxin_predictions \
  --delay 1.0
```

3. **If interrupted, resume:**
```bash
python chemical_prediction_pipeline.py \
  --input "mycotoxins_tmap_final (1).csv" \
  --output mycotoxin_predictions \
  --resume
```

4. **Analyze results:**
```bash
# View summary in spreadsheet software
libreoffice mycotoxin_predictions_summary.csv
# or
excel mycotoxin_predictions_summary.csv

# Parse detailed JSON
python -m json.tool mycotoxin_predictions.json | less
```

**Estimated time:**
- With 0.5s delay: ~36 minutes for 4,359 chemicals
- With 1.0s delay: ~73 minutes for 4,359 chemicals

## Troubleshooting

### RDKit Installation Issues
If pip installation fails, use conda:
```bash
conda install -c conda-forge rdkit
```

### API Timeout Errors
Increase the delay between requests:
```bash
python chemical_prediction_pipeline.py --input chemicals.csv --output results --delay 2.0
```

### Invalid SMILES
Check your SMILES strings are valid. The pipeline will log warnings and skip invalid entries.

## Related Resources

- Research Paper: [MicotoXilico Database](https://pmc.ncbi.nlm.nih.gov/articles/PMC10301946/)
- ChemProp Transformer API: http://chemprop-transformer-alb-2126755060.us-east-1.elb.amazonaws.com/
- RDKit Documentation: https://www.rdkit.org/docs/

## License

This pipeline is provided as-is for research and educational purposes.
