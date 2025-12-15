# Pipeline Features - Safety & Reliability

## 🛡️ Data Protection Features

### 1. **Auto-Save Every 50 Chemicals**
The pipeline automatically saves your progress every 50 chemicals processed. This means:
- Maximum loss: 50 chemicals worth of work
- Typical loss on interrupt: 0-49 chemicals
- Files updated: Both `.json` and `_summary.csv`

**How it works:**
```python
# Every 50 chemicals, the pipeline saves:
if i % 50 == 0:
    save_checkpoint(results)
```

### 2. **Graceful Interrupt Handling**
Press **Ctrl+C** at any time to safely stop the pipeline:
```
^C
2025-11-22 10:15:32 - WARNING - Keyboard interrupt detected! Saving progress...
2025-11-22 10:15:33 - INFO - Checkpoint saved: 327 chemicals
2025-11-22 10:15:33 - INFO - Pipeline interrupted by user.
2025-11-22 10:15:33 - INFO - Progress saved. Run with --resume to continue from where you left off.
```

**What happens:**
1. Pipeline catches Ctrl+C
2. Saves all completed results immediately
3. Updates both JSON and CSV files
4. Exits cleanly with status message

### 3. **Signal Handling**
The pipeline responds to system signals:
- `SIGINT` (Ctrl+C)
- `SIGTERM` (kill command)
- Both trigger save-and-exit

**Example:**
```bash
# In another terminal
kill -TERM <process_id>

# Pipeline will save and exit gracefully
```

### 4. **Exception Recovery**
If an unexpected error occurs:
```python
try:
    process_chemicals()
except Exception as e:
    logger.error(f"Unexpected error: {e}. Saving progress...")
    save_checkpoint(results)
    raise
```

**What happens:**
- Error is logged
- Progress is saved
- You can investigate the error
- Resume with `--resume` flag

### 5. **Exit Handler**
Even if Python exits unexpectedly, the `atexit` handler tries to save:
```python
atexit.register(cleanup)
```

This provides a last-ditch save attempt on program termination.

## 📊 Progress Tracking

### Visual Progress Bar (tqdm)

**Real-time display:**
```
Processing: (+)-Abscisic acid: 15%|████▌      | 658/4359 [11:32<1:05:03, success=652, failed=6, total=652]
```

**Information shown:**
- **Chemical name**: Current chemical being processed
- **Percentage**: 15% complete
- **Progress**: 658 out of 4359 chemicals
- **Time**: 11 minutes 32 seconds elapsed, ~1 hour 5 minutes remaining
- **Success**: 652 chemicals successfully predicted
- **Failed**: 6 chemicals failed (SMILES errors, API errors, etc.)
- **Total**: 652 results in current output file

**If tqdm not installed:**
- Pipeline still works
- No progress bar displayed
- Regular log messages show progress

## 🔄 Resume Capability

### How Resume Works

**First run:**
```bash
python chemical_prediction_pipeline.py \
  --input "mycotoxins_tmap_final (1).csv" \
  --output results

# Process 658 chemicals, then Ctrl+C
```

**Resume:**
```bash
python chemical_prediction_pipeline.py \
  --input "mycotoxins_tmap_final (1).csv" \
  --output results \
  --resume
```

**What happens:**
1. Loads existing `results.json`
2. Extracts chemical names already processed
3. Filters input CSV to exclude processed chemicals
4. Continues with remaining chemicals
5. Appends new results to existing file

**Example output:**
```
INFO - Resuming from results.json
INFO - Loaded 4359 chemicals from mycotoxins_tmap_final (1).csv
INFO - Skipping 658 already processed chemicals
INFO - Remaining: 3701 chemicals to process
INFO - Starting prediction for 3701 chemicals
INFO - Estimated time: ~61.7 minutes
```

### Resume After Errors

**Scenario 1: API timeout**
```
ERROR - Request timeout for Chemical_XYZ
WARNING - Progress: 327/4359 - Failed
INFO - Checkpoint saved: 326 chemicals
```
→ Run with `--resume` to skip the 326 successful ones and retry from 327

**Scenario 2: Network failure**
```
ERROR - Request failed for Chemical_ABC: ConnectionError
INFO - Checkpoint saved: 150 chemicals
```
→ Fix network issue, run with `--resume`

**Scenario 3: Invalid SMILES**
```
WARNING - Skipping Altenuene - could not convert SMILES
```
→ Pipeline continues automatically, failed chemical is skipped

## 💾 Output Files

### JSON File (`results.json`)
**Updated on:**
- Every 50 chemicals (auto-save)
- Every interrupt (Ctrl+C)
- Every exception
- Final completion

**Contains:**
```json
[
  {
    "chemical_name": "Aflatoxin B1",
    "pubchem_cid": "90657477",
    "mycotoxin_category": "aflatoxins",
    "original_smiles": "COc1cc2...",
    "inchi": "InChI=1S/...",
    "timestamp": "2025-11-22T10:00:01.123456",
    "predictions": [...]
  }
]
```

### CSV Summary (`results_summary.csv`)
**Updated on:**
- Every 50 chemicals (with JSON)
- Every interrupt
- Final completion

**Contains:**
- All original metadata (name, CID, category, SMILES)
- Converted InChI
- Toxicity strength scores
- Complete category list

## 🧪 Testing & Validation

### Test Small Batches First

**Test 5 chemicals:**
```bash
python chemical_prediction_pipeline.py \
  --input "mycotoxins_tmap_final (1).csv" \
  --output test \
  --limit 5
```

**Benefits:**
- Verify API connectivity
- Check SMILES conversion
- Validate output format
- Takes only ~3 seconds

**Test interrupt handling:**
```bash
# Start processing 100 chemicals
python chemical_prediction_pipeline.py \
  --input "mycotoxins_tmap_final (1).csv" \
  --output interrupt_test \
  --limit 100

# After 20-30 chemicals, press Ctrl+C
# Check that files are saved

# Resume
python chemical_prediction_pipeline.py \
  --input "mycotoxins_tmap_final (1).csv" \
  --output interrupt_test \
  --resume

# Should skip the already processed ones
```

## ⚙️ Configuration

### Auto-Save Interval

**Default: 50 chemicals**

To change (edit in code):
```python
save_interval: int = 50  # Change to 100, 25, etc.
```

**Considerations:**
- Lower (e.g., 25): More frequent saves, more I/O overhead
- Higher (e.g., 100): Less overhead, more potential data loss
- Recommended: 50 is a good balance

### Request Delay

**Default: 0.5 seconds**

**Adjust via command line:**
```bash
--delay 1.0  # More conservative
--delay 0.3  # Faster (risk of rate limiting)
```

## 🚨 Error Scenarios & Recovery

| Scenario | Auto-Save? | Resume Works? | Action |
|----------|-----------|---------------|--------|
| Ctrl+C | ✅ Yes | ✅ Yes | Run with `--resume` |
| API timeout | ✅ Yes | ✅ Yes | Check API, resume |
| Network error | ✅ Yes | ✅ Yes | Fix network, resume |
| Invalid SMILES | N/A | ✅ Yes | Chemical skipped, continues |
| Python crash | ⚠️ Maybe | ✅ Yes | Last 0-49 chemicals may be lost |
| Power failure | ❌ No | ✅ Yes | Last 0-49 chemicals lost |
| Disk full | ❌ No | ⚠️ Maybe | Free disk space |
| Kill -9 | ❌ No | ✅ Yes | Last 0-49 chemicals lost |

**Worst case data loss:** 49 chemicals (saved on chemical 50, killed on 99)

## 📈 Performance

**4,359 chemicals:**
- With 0.5s delay: ~36 minutes
- With 1.0s delay: ~73 minutes

**Auto-save overhead:**
- Per save: ~0.1-0.5 seconds (depends on file size)
- Every 50 chemicals: Negligible impact
- Total overhead: ~1-2% of total time

**Memory usage:**
- JSON kept in memory
- ~1-2 MB per 1000 chemicals
- 4,359 chemicals: ~5-10 MB RAM
- Very lightweight

## ✅ Best Practices

1. **Always test first**: Run `--limit 5` before full dataset
2. **Use resume liberally**: It's safe to stop and restart
3. **Monitor progress**: Watch the progress bar for errors
4. **Check logs**: Warnings about failed chemicals are logged
5. **Backup results**: Copy JSON files periodically during long runs
6. **Increase delay if needed**: If API errors occur, use `--delay 2.0`
