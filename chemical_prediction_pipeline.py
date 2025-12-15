#!/usr/bin/env python3
"""
Chemical Toxicity Prediction Pipeline

This script processes a list of chemicals (SMILES or InChI format) and queries
the ChemProp Transformer API to get toxicity predictions.

Usage:
    python chemical_prediction_pipeline.py --input chemicals.csv --output results
"""

import argparse
import json
import csv
import requests
import time
import signal
import sys
import atexit
from pathlib import Path
from typing import List, Dict, Optional, Union
from urllib.parse import quote
import logging
from datetime import datetime

try:
    from tqdm import tqdm
    TQDM_AVAILABLE = True
except ImportError:
    TQDM_AVAILABLE = False
    print("Warning: tqdm not installed. Progress bar disabled. Install with: pip install tqdm")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# API Configuration
API_BASE_URL = "http://chemprop-transformer-alb-2126755060.us-east-1.elb.amazonaws.com/predict_all"
REQUEST_DELAY = 0.5  # Delay between requests in seconds to avoid overwhelming the API


class ChemicalPredictor:
    """Handles chemical toxicity predictions via the ChemProp API."""

    def __init__(self, api_url: str = API_BASE_URL, delay: float = REQUEST_DELAY):
        self.api_url = api_url
        self.delay = delay
        self.session = requests.Session()
        self.current_results = []
        self.output_json = None
        self.output_csv = None
        self.interrupted = False

    def _save_checkpoint(self, results: List[Dict]):
        """Save intermediate results to prevent data loss."""
        if self.output_json and results:
            try:
                with open(self.output_json, 'w', encoding='utf-8') as f:
                    json.dump(results, f, indent=2, ensure_ascii=False)
                if self.output_csv:
                    ResultsManager.save_csv_summary(results, self.output_csv)
                logger.info(f"Checkpoint saved: {len(results)} chemicals")
            except Exception as e:
                logger.error(f"Failed to save checkpoint: {e}")

    def convert_smiles_to_inchi(self, smiles: str) -> Optional[str]:
        """
        Convert SMILES to InChI using RDKit.

        Args:
            smiles: SMILES string

        Returns:
            InChI string or None if conversion fails
        """
        try:
            from rdkit import Chem
            mol = Chem.MolFromSmiles(smiles)
            if mol is None:
                logger.warning(f"Failed to parse SMILES: {smiles}")
                return None
            inchi = Chem.MolToInchi(mol)
            return inchi
        except ImportError:
            logger.error("RDKit not installed. Install with: pip install rdkit")
            raise
        except Exception as e:
            logger.error(f"Error converting SMILES to InChI: {e}")
            return None

    def predict(self, inchi: str, chemical_name: str = "") -> Optional[Dict]:
        """
        Get toxicity predictions for a chemical.

        Args:
            inchi: InChI identifier
            chemical_name: Optional name for logging

        Returns:
            Prediction results as dictionary or None if request fails
        """
        try:
            # URL encode the InChI
            encoded_inchi = quote(inchi)
            url = f"{self.api_url}?inchi={encoded_inchi}"

            logger.info(f"Requesting prediction for: {chemical_name or inchi[:50]}")
            response = self.session.get(url, timeout=60)  # Increased from 30 to 60 seconds
            response.raise_for_status()

            result = response.json()

            # Add metadata
            result_with_meta = {
                'chemical_name': chemical_name,
                'inchi': inchi,
                'timestamp': datetime.now().isoformat(),
                'predictions': result
            }

            # Wait between requests
            time.sleep(self.delay)

            return result_with_meta

        except requests.exceptions.Timeout:
            logger.error(f"Request timeout for {chemical_name}")
            return None
        except requests.exceptions.RequestException as e:
            logger.error(f"Request failed for {chemical_name}: {e}")
            return None
        except json.JSONDecodeError:
            logger.error(f"Invalid JSON response for {chemical_name}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error for {chemical_name}: {e}")
            return None

    def predict_batch(self, chemicals: List[Dict[str, str]],
                     existing_results: List[Dict] = None,
                     save_interval: int = 50) -> List[Dict]:
        """
        Process a batch of chemicals with progress bar and auto-save.

        Args:
            chemicals: List of dicts with 'name', 'smiles'/'SMILES' or 'inchi'/'InChI'
            existing_results: Previously processed results to append to
            save_interval: Save intermediate results every N chemicals

        Returns:
            List of prediction results
        """
        results = existing_results or []
        self.current_results = results
        total = len(chemicals)
        successful = 0
        failed = 0

        # Setup progress bar
        if TQDM_AVAILABLE:
            progress_bar = tqdm(chemicals, desc="Processing chemicals", unit="chem")
        else:
            progress_bar = chemicals

        try:
            for i, chem in enumerate(progress_bar, 1):
                # Check if interrupted
                if self.interrupted:
                    logger.warning("Process interrupted by user. Saving progress...")
                    break

                # Get name (try different column variations)
                name = chem.get('name') or chem.get('Name') or f'Chemical_{i}'

                # Get InChI (try different column variations)
                inchi = chem.get('inchi') or chem.get('InChI') or chem.get('INCHI')

                # Get SMILES (try different column variations)
                smiles = chem.get('smiles') or chem.get('SMILES') or chem.get('Smiles')

                # Get additional metadata
                cid = chem.get('cid') or chem.get('CID')
                category = chem.get('category') or chem.get('Category')

                # Update progress bar description
                if TQDM_AVAILABLE:
                    progress_bar.set_description(f"Processing: {name[:30]}")

                # Convert SMILES to InChI if needed
                if not inchi and smiles:
                    inchi = self.convert_smiles_to_inchi(smiles)
                    if not inchi:
                        logger.warning(f"Skipping {name} - could not convert SMILES")
                        failed += 1
                        continue

                if not inchi:
                    logger.warning(f"Skipping {name} - no InChI or SMILES provided")
                    failed += 1
                    continue

                # Get prediction
                result = self.predict(inchi, name)
                if result:
                    # Add original metadata to result
                    if cid:
                        result['pubchem_cid'] = cid
                    if category:
                        result['mycotoxin_category'] = category
                    if smiles:
                        result['original_smiles'] = smiles

                    results.append(result)
                    self.current_results = results
                    successful += 1

                    # Update progress bar with stats
                    if TQDM_AVAILABLE:
                        progress_bar.set_postfix({
                            'success': successful,
                            'failed': failed,
                            'total': len(results)
                        })
                else:
                    failed += 1

                # Auto-save checkpoint
                if i % save_interval == 0:
                    self._save_checkpoint(results)

        except KeyboardInterrupt:
            logger.warning("\nKeyboard interrupt detected! Saving progress...")
            self._save_checkpoint(results)
            raise
        except Exception as e:
            logger.error(f"Unexpected error: {e}. Saving progress...")
            self._save_checkpoint(results)
            raise
        finally:
            if TQDM_AVAILABLE:
                progress_bar.close()

        return results


class ResultsManager:
    """Handles saving and loading of prediction results."""

    @staticmethod
    def save_json(results: List[Dict], filepath: str):
        """Save results to JSON file."""
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        logger.info(f"Saved JSON results to {filepath}")

    @staticmethod
    def save_csv_summary(results: List[Dict], filepath: str):
        """Save a summary CSV with key toxicity categories."""
        rows = []

        for result in results:
            predictions = result.get('predictions', [])

            # Extract categories from all predictions
            categories = {}
            for pred in predictions:
                prop = pred.get('property', {})
                title = prop.get('title', 'Unknown')
                cats = prop.get('categories', [])

                for cat in cats:
                    cat_name = cat.get('category', 'Unknown')
                    strength = cat.get('strength', 0)
                    reason = cat.get('reason', '')

                    if cat_name not in categories or strength > categories[cat_name]['strength']:
                        categories[cat_name] = {
                            'strength': strength,
                            'assay': title,
                            'reason': reason
                        }

            # Create row with main toxicity categories
            row = {
                'chemical_name': result.get('chemical_name', ''),
                'pubchem_cid': result.get('pubchem_cid', ''),
                'mycotoxin_category': result.get('mycotoxin_category', ''),
                'smiles': result.get('original_smiles', ''),
                'inchi': result.get('inchi', ''),
                'num_assays': len(predictions),
                'neurotoxicity_strength': categories.get('neurotoxicity', {}).get('strength', 0),
                'carcinogenicity_strength': categories.get('carcinogenicity', {}).get('strength', 0),
                'hepatotoxicity_strength': categories.get('hepatotoxicity', {}).get('strength', 0),
                'mutagenicity_strength': categories.get('mutagenicity', {}).get('strength', 0),
                'endocrine_disruption_strength': categories.get('endocrine disruption', {}).get('strength', 0),
                'chronic_toxicity_strength': categories.get('chronic toxicity', {}).get('strength', 0),
                'all_categories': ', '.join(sorted(categories.keys()))
            }
            rows.append(row)

        if rows:
            with open(filepath, 'w', newline='', encoding='utf-8') as f:
                fieldnames = rows[0].keys()
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)
            logger.info(f"Saved CSV summary to {filepath}")

    @staticmethod
    def load_chemicals_from_csv(filepath: str, delimiter: str = None) -> List[Dict[str, str]]:
        """
        Load chemicals from CSV file.

        Expected columns: 'name', and either 'smiles'/'SMILES' or 'inchi'/'InChI'
        Supports both comma and semicolon delimiters (auto-detected)
        """
        # Auto-detect delimiter
        if delimiter is None:
            with open(filepath, 'r', encoding='utf-8') as f:
                first_line = f.readline()
                delimiter = ';' if ';' in first_line else ','
                logger.info(f"Detected delimiter: '{delimiter}'")

        chemicals = []
        with open(filepath, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f, delimiter=delimiter)
            for row in reader:
                # Normalize column names to lowercase for easier access
                normalized_row = {}
                for key, value in row.items():
                    normalized_row[key.lower()] = value
                    normalized_row[key] = value  # Keep original too
                chemicals.append(normalized_row)
        logger.info(f"Loaded {len(chemicals)} chemicals from {filepath}")
        return chemicals


def main():
    parser = argparse.ArgumentParser(
        description='Chemical Toxicity Prediction Pipeline',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Process chemicals from CSV (with SMILES or InChI)
  python chemical_prediction_pipeline.py --input chemicals.csv --output results

  # Process with custom delay between requests
  python chemical_prediction_pipeline.py --input chemicals.csv --output results --delay 1.0

  # Resume from previous results
  python chemical_prediction_pipeline.py --input chemicals.csv --output results --resume
        """
    )

    parser.add_argument(
        '--input', '-i',
        required=True,
        help='Input CSV file with chemicals (columns: name, smiles or inchi)'
    )

    parser.add_argument(
        '--output', '-o',
        required=True,
        help='Output filename prefix (without extension)'
    )

    parser.add_argument(
        '--delay',
        type=float,
        default=REQUEST_DELAY,
        help=f'Delay between API requests in seconds (default: {REQUEST_DELAY})'
    )

    parser.add_argument(
        '--resume',
        action='store_true',
        help='Resume from existing results file'
    )

    parser.add_argument(
        '--limit',
        type=int,
        help='Limit processing to first N chemicals (useful for testing)'
    )

    args = parser.parse_args()

    # Setup output paths
    output_json = f"{args.output}.json"
    output_csv = f"{args.output}_summary.csv"

    # Load chemicals
    logger.info(f"Loading chemicals from {args.input}")
    chemicals = ResultsManager.load_chemicals_from_csv(args.input)

    # Limit if requested
    if args.limit:
        chemicals = chemicals[:args.limit]
        logger.info(f"Limited to first {args.limit} chemicals")

    # Resume if requested
    existing_results = []
    if args.resume and Path(output_json).exists():
        logger.info(f"Resuming from {output_json}")
        with open(output_json, 'r', encoding='utf-8') as f:
            existing_results = json.load(f)

        # Create set of processed InChIs for faster lookup (InChI is unique identifier)
        processed_inchis = {r.get('inchi') for r in existing_results if r.get('inchi')}
        original_count = len(chemicals)

        # Filter out already processed chemicals by InChI
        def get_chemical_inchi(chem):
            """Get InChI from chemical dict, or convert from SMILES if needed."""
            inchi = chem.get('inchi') or chem.get('InChI') or chem.get('INCHI')
            if inchi:
                return inchi
            # If no InChI, try to get from SMILES
            smiles = chem.get('smiles') or chem.get('SMILES') or chem.get('Smiles')
            if smiles:
                # We'll need to convert, but for now just use SMILES as proxy
                return f"SMILES:{smiles}"
            return None

        chemicals = [c for c in chemicals
                    if get_chemical_inchi(c) not in processed_inchis]

        logger.info(f"Skipping {original_count - len(chemicals)} already processed chemicals")
        logger.info(f"Remaining: {len(chemicals)} chemicals to process")

    # Process chemicals
    if chemicals:
        predictor = ChemicalPredictor(delay=args.delay)
        predictor.output_json = output_json
        predictor.output_csv = output_csv

        # Setup signal handlers for graceful shutdown
        def signal_handler(signum, frame):
            logger.warning(f"\nReceived signal {signum}. Saving progress and exiting...")
            predictor.interrupted = True
            if predictor.current_results:
                predictor._save_checkpoint(predictor.current_results)
            sys.exit(0)

        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)

        # Register cleanup function
        def cleanup():
            if predictor.current_results and not predictor.interrupted:
                logger.info("Performing final save...")
                predictor._save_checkpoint(predictor.current_results)

        atexit.register(cleanup)

        logger.info(f"Starting prediction for {len(chemicals)} chemicals")
        logger.info(f"Estimated time: ~{len(chemicals) * args.delay / 60:.1f} minutes")
        logger.info(f"Auto-save every 50 chemicals to prevent data loss")
        logger.info(f"Press Ctrl+C to safely interrupt and save progress")
        logger.info("-" * 80)

        try:
            new_results = predictor.predict_batch(chemicals, existing_results=existing_results)

            # Final save
            if new_results:
                ResultsManager.save_json(new_results, output_json)
                ResultsManager.save_csv_summary(new_results, output_csv)

                new_count = len(new_results) - len(existing_results)
                logger.info("-" * 80)
                logger.info(f"Pipeline completed!")
                logger.info(f"Total chemicals processed: {len(new_results)}")
                logger.info(f"New predictions in this run: {new_count}")
                logger.info(f"Results saved to:")
                logger.info(f"  - {output_json}")
                logger.info(f"  - {output_csv}")
            else:
                logger.warning("No results to save")

        except KeyboardInterrupt:
            logger.info("\nPipeline interrupted by user.")
            logger.info(f"Progress saved. Run with --resume to continue from where you left off.")
            return 1
        except Exception as e:
            logger.error(f"Pipeline failed with error: {e}")
            logger.info(f"Progress saved. Run with --resume to continue.")
            raise

    else:
        logger.info("All chemicals already processed!")
        if existing_results:
            logger.info(f"Total: {len(existing_results)} chemicals in results file")

    return 0


if __name__ == '__main__':
    exit(main())
