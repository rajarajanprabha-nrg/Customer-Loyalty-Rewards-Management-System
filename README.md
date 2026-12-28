# AgentAI-060 — Excel-Based Customer Loyalty & Rewards Management System

**Student:** Rajarajan P | **Student ID:** DAS018394

This submission is a complete, self-contained Excel-based demonstration of the internship project. It uses the supplied 1,000-member workbook (57,705 data records). All records are synthetic, generated with seed 60; no real customer data is included. The original brief requests 50,000 members; this smaller workbook is the selected evaluation dataset and the results reflect only that workbook. The included generator can produce the original-scale CSV dataset separately.

## Files

- `Customer_Loyalty_Dataset.xlsx`: input dataset, 13 data tabs and a dataset guide (57,705 data rows).
- `Customer_Loyalty_Excel_Results.xlsx`: snapshot of this actual Excel-based run, with run summary, metrics, predictions and recommendations.
- `run_from_excel.py`: loads all 13 Excel worksheets using pandas/openpyxl, validates relationships and points balances, then calls the machine-learning pipeline with the Excel-derived data frames.
- `train.py`: model training, evaluation, predictions, visualizations and serialized model outputs.
- `app.py`, `loyalty.py`, `messaging.py`: prototype dashboard, loyalty operations and messaging.
- `output/`: actual CSV, JSON, charts, execution logs and input workbook hash from the Excel run.
- `models/`: trained model files (retrain in your own environment for library-version compatibility).
- `reports/`: demo monthly narrative PDF, generated with explicitly labeled offline templates.
- `build_report.py`: rebuild the professional internship PDF from the executed outputs.
- `tests/`: automated unit tests and Streamlit smoke tests.
- `sample_data/`: small CSV samples derived from the supplied workbook.
- `output/screenshots/`: screenshots captured from the running Excel-based application.

## Run the Excel version

Use Python 3.11 or 3.12. Open a terminal in this **Source_Code** folder after extracting the ZIP.

```bash
python -m venv .venv
```

Activate it (Windows PowerShell):

```powershell
.venv\Scripts\Activate.ps1
```

On macOS/Linux: `source .venv/bin/activate`.

```bash
pip install -r requirements.txt
python run_from_excel.py --excel Customer_Loyalty_Dataset.xlsx
python run_demo.py
python -m unittest discover -s tests -v
streamlit run app.py
```

Optional verification: `python tests/ui_smoke.py` checks twelve app views. Report regeneration: `python build_report.py` (requires Liberation Serif fonts on Linux; the provided report is already rendered).

The Excel runner recreates the CSV tables under `data/` for the dashboard and directly feeds the imported Excel DataFrames to model training. The run recreates machine-readable CSV/JSON and PNG outputs; the accompanying Excel results workbook is a packaged snapshot of the verified run. Open the new CSVs in Excel for results after rerunning. Do not execute `generate_data.py` unless you want to regenerate synthetic data rather than model the supplied workbook.

## Actual demonstration results

| Metric | Value |
|---|---:|
| Logistic Regression accuracy | 95.60% |
| Random Forest accuracy | 97.00% |
| XGBoost accuracy | 96.40% |
| XGBoost ROC-AUC | 0.9916 |
| XGBoost F1 | 0.9053 |
| Normalized LTV MAE | 2.69% |
| RFM silhouette | 0.2686 |
| Reward hit rate at 5 | 58.00% |
| SHAP explained members | 1,000 |

Model evaluation uses synthetic 2024 snapshots with chronological training (2,000), validation (500), and testing (500). The synthetic account snapshot date is 2026-12-01. The snapshots and operational history are distinct simulated datasets; strong test scores do not demonstrate performance on real customers. Offline message templates were generated without a live LLM API; a live API is optional in the app.

## Upload to GitHub

1. Create a repository for AgentAI-060.
2. Extract the full ZIP first. Upload the contents of the extracted submission ZIP, preserving its folders. If you want only the code repository, upload the contents of Source_Code.
3. On GitHub, use **Add file → Upload files** to upload the extracted files and folders. Commit changes. For many files, you can use GitHub Desktop or Git.
4. Include the README and output screenshots/charts so the reviewer can see how to execute the code.
5. Never upload API keys or real personal information. Confirm you are comfortable publishing your student ID and report; otherwise keep the repository private.

## Evaluation boundaries

The chronological synthetic test set has 500 rows. XGBoost correctly predicted 482: TN=396, FP=11, FN=7, TP=86. The normalized Qini coefficient (0.0266) and reward Precision@5 (0.116) fall below the brief's requested targets; the one-item recommendation holdout caps Precision@5 at 0.20. No actual retail ROI improvement, live LLM quality rubric, commercial deployment, or certificate issuance is claimed.

## Reproducibility

The workbook SHA-256 is recorded in `output/excel_run_metadata.json`; all output Excel tables were checked against the newly executed CSV outputs. See the professional report at the archive root.
