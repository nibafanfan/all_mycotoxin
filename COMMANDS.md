# Commands to Run - Chemical Prediction Pipeline

## Step 1: Install Dependencies

```bash
# Install Python dependencies
pip install requests tqdm

# Install RDKit (required for SMILES to InChI conversion)
# Option 1: Try pip first
pip install rdkit

# Option 2: If pip fails, use conda
conda install -c conda-forge rdkit

# Or install all at once
pip install -r requirements.txt
```

## Step 2: Test CSV Loading

Verify your CSV file can be loaded correctly:

```bash
cd /workspace/all_mycotoxin
python test_csv_loading.py
```

You should see:
- ✓ Successfully loaded 4359 chemicals
- Details about the first chemical
- List of available columns
- Count of unique mycotoxin categories

## Step 3: Test with Small Batch

**Run a test with just 5 chemicals to verify everything works:**

```bash
python chemical_prediction_pipeline.py \
  --input "mycotoxins_tmap_final (1).csv" \
  --output test_5_chemicals \
  --limit 5
```

This should take about 2-3 seconds and create:
- `test_5_chemicals.json` - Full results
- `test_5_chemicals_summary.csv` - Summary table

**Review the results:**
```bash
# View the summary CSV
cat test_5_chemicals_summary.csv

# Or open in a text editor
nano test_5_chemicals_summary.csv

# View formatted JSON
python -m json.tool test_5_chemicals.json | head -100
```

## Step 4: Run Full Dataset

Once you've verified the test works, run the full dataset:

### Option A: Run all 4,359 chemicals in one go

```bash
python chemical_prediction_pipeline.py \
  --input "mycotoxins_tmap_final (1).csv" \
  --output mycotoxin_predictions \
  --delay 1.0
```

**Estimated time:** ~73 minutes (with 1.0 second delay)

### Option B: Run in batches (safer for large datasets)

**First batch (1000 chemicals):**
```bash
python chemical_prediction_pipeline.py \
  --input "mycotoxins_tmap_final (1).csv" \
  --output mycotoxin_predictions \
  --limit 1000 \
  --delay 1.0
```

**Then resume with the rest:**
```bash
python chemical_prediction_pipeline.py \
  --input "mycotoxins_tmap_final (1).csv" \
  --output mycotoxin_predictions \
  --resume \
  --delay 1.0
```

## Step 5: Monitor Progress

The pipeline will show a **real-time progress bar** with statistics:
```
2025-11-22 10:00:00 - INFO - Loading chemicals from mycotoxins_tmap_final (1).csv
2025-11-22 10:00:00 - INFO - Detected delimiter: ';'
2025-11-22 10:00:01 - INFO - Loaded 4359 chemicals from mycotoxins_tmap_final (1).csv
2025-11-22 10:00:01 - INFO - Starting prediction for 4359 chemicals
2025-11-22 10:00:01 - INFO - Estimated time: ~72.7 minutes
2025-11-22 10:00:01 - INFO - Auto-save every 50 chemicals to prevent data loss
2025-11-22 10:00:01 - INFO - Press Ctrl+C to safely interrupt and save progress
--------------------------------------------------------------------------------

Processing: Aflatoxin B1: 15%|████▌         | 658/4359 [11:32<1:05:03, success=652, failed=6, total=652]
```

**Progress bar shows:**
- Current chemical being processed
- Percentage complete
- Number of chemicals processed / total
- Time elapsed and estimated time remaining
- Success count, failed count, and total results

## Step 6: Interruption & Auto-Save

### **The pipeline automatically saves progress!**

✅ **Auto-saves every 50 chemicals** - No data loss even if interrupted
✅ **Handles Ctrl+C gracefully** - Press Ctrl+C anytime to safely stop
✅ **Survives crashes** - Network errors, timeouts, etc. won't lose data
✅ **Signal handling** - Responds to kill signals and saves before exiting

### If Interrupted, Simply Resume:

```bash
python chemical_prediction_pipeline.py \
  --input "mycotoxins_tmap_final (1).csv" \
  --output mycotoxin_predictions \
  --resume
```

The pipeline will:
- Load existing results from `mycotoxin_predictions.json`
- Skip already processed chemicals (by name)
- Continue from where it left off
- Show remaining count

**Example:**
```
2025-11-22 10:00:01 - INFO - Resuming from mycotoxin_predictions.json
2025-11-22 10:00:02 - INFO - Skipping 652 already processed chemicals
2025-11-22 10:00:02 - INFO - Remaining: 3707 chemicals to process
```

## Step 7: Analyze Results

### View Summary CSV

The summary CSV has these columns:
- `chemical_name` - Name of the mycotoxin
- `pubchem_cid` - PubChem compound ID
- `mycotoxin_category` - Category (e.g., "aflatoxins", "trichothecenes")
- `smiles` - Original SMILES notation
- `inchi` - Converted InChI identifier
- `num_assays` - Number of assays performed
- `neurotoxicity_strength` - Strength score (0-10)
- `carcinogenicity_strength` - Strength score (0-10)
- `hepatotoxicity_strength` - Strength score (0-10)
- `mutagenicity_strength` - Strength score (0-10)
- `endocrine_disruption_strength` - Strength score (0-10)
- `chronic_toxicity_strength` - Strength score (0-10)
- `all_categories` - Comma-separated list of all detected categories

**Open in spreadsheet software:**
```bash
# LibreOffice
libreoffice mycotoxin_predictions_summary.csv

# Excel (on Windows/Mac)
excel mycotoxin_predictions_summary.csv

# Or view in terminal
column -t -s, mycotoxin_predictions_summary.csv | less -S
```

### Analyze JSON Results

**Count by category:**
```bash
python -c "
import json
with open('mycotoxin_predictions.json') as f:
    data = json.load(f)
print(f'Total predictions: {len(data)}')
print(f'Average assays per chemical: {sum(len(d[\"predictions\"]) for d in data) / len(data):.1f}')
"
```

**Find highest toxicity scores:**
```python
import json
import csv

with open('mycotoxin_predictions.json') as f:
    data = json.load(f)

# Sort by carcinogenicity
results = []
for item in data:
    for pred in item['predictions']:
        for cat in pred.get('property', {}).get('categories', []):
            if cat['category'] == 'carcinogenicity':
                results.append({
                    'name': item['chemical_name'],
                    'category': item.get('mycotoxin_category', ''),
                    'strength': cat['strength']
                })

results.sort(key=lambda x: x['strength'], reverse=True)

print("Top 10 carcinogenic mycotoxins:")
for i, r in enumerate(results[:10], 1):
    print(f"{i}. {r['name']} ({r['category']}): {r['strength']}")
```

## Troubleshooting

### Error: "RDKit not installed"
```bash
conda install -c conda-forge rdkit
```

### Error: "Request timeout"
Increase delay between requests:
```bash
python chemical_prediction_pipeline.py --input "mycotoxins_tmap_final (1).csv" --output results --delay 2.0
```

### Error: "Invalid SMILES"
Check the SMILES column in your CSV. The pipeline will skip invalid entries and continue.

### Want to start fresh?
Delete the output files and run again:
```bash
rm mycotoxin_predictions.json mycotoxin_predictions_summary.csv
python chemical_prediction_pipeline.py --input "mycotoxins_tmap_final (1).csv" --output mycotoxin_predictions
```

## Quick Reference

```bash
# Test loading
python test_csv_loading.py

# Test 5 chemicals
python chemical_prediction_pipeline.py --input "mycotoxins_tmap_final (1).csv" --output test --limit 5

# Run full dataset
python chemical_prediction_pipeline.py --input "mycotoxins_tmap_final (1).csv" --output mycotoxin_predictions --delay 1.0

# Resume if interrupted
python chemical_prediction_pipeline.py --input "mycotoxins_tmap_final (1).csv" --output mycotoxin_predictions --resume

# Help
python chemical_prediction_pipeline.py --help
```
