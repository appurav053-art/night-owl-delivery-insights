# Zippto Night Owl

Full analytical submission for the Zippto Night Owl v1.1 dataset. The app contains an interactive dashboard, contribution economics, randomized experiment readout, 12 answers with queries, data-quality audit, and CFO memo/report downloads.

## Run the dashboard

```sh
bun install
bun run dev
bun run test -- --maxWorkers=2
```

The dashboard uses anonymized static analytical snapshots. No raw order/customer identifiers or live database are shipped. Filters are stored in the URL. Fixed business answers do not change with dashboard filters.

## Reproduce from the supplied dataset

Extract the supplied dataset separately; do not add it to the public repository.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r analysis/requirements.txt
python analysis/verify_zippto.py /absolute/path/to/extracted/dataset
python analysis/build_analysis.py /absolute/path/to/extracted/dataset src/data
python analysis/check_submission.py /absolute/path/to/extracted/dataset src/data
python analysis/make_report.py src/data /tmp/zippto_report.pdf
```

Run `analysis/zippto_answers.sql` with DuckDB from the extracted dataset folder. It normalizes cities and UTC timestamps before order-ID deduplication, excludes tests/cancellations, links refund rows and computes the full store-night calendar.

Report generation also requires **fontconfig (`fc-match`) and DejaVu fonts** (on Ubuntu: `sudo apt-get install fontconfig fonts-dejavu-core`). These are operating-system dependencies, not Python packages. Python 3.11+ is recommended. No cached DuckDB database or `/tmp` helper is required. `check_submission.py` independently recomputes all 405 accounting slices and experiment intervals/p-values using pandas cleaning, SciPy Welch confidence intervals and covariance-matrix ratio inference. Outputs are deterministic within floating-point tolerance.

### Verified fresh setup (25 December 2026)

A new virtual environment installed only `analysis/requirements.txt`; the original ZIP was extracted into a separate input directory. Cleaning verification, snapshot generation, `check_submission.py` and the eight-page report generator all passed. All three regenerated JSON files matched the dashboard snapshots within `rtol=1e-10, atol=1e-8`. Tested package versions: DuckDB 2.0.1, pandas 3.1.2, NumPy 2.5.5, SciPy 1.18.1 and ReportLab 5.2.0. The clean Python environment used the host's installed fontconfig and DejaVu fonts, not a new operating-system image.

The audit checks all five experiment metrics, the frequency-lift interval, all eight weekly effect intervals/p-values and the W15–16 minus W9–10 customer-paired novelty contrast. Novelty remains exploratory, with no multiplicity correction. The refund fixture exercises the production SQL; the filter audit independently verifies original-order refund attribution and fulfillment charges across every slice. Preview checks confirmed the audited PDF and audit-script downloads; all 11 dashboard tests passed. The report was rendered and all eight pages inspected; no new clipping or spillover was found.

### Business definitions

- Night: 00:00 inclusive to 04:00 exclusive, IST.
- Launch: 28 September 2026, 00:00 IST. Observation window ends 22 November 2026.
- Net revenue: 22% × (GMV − refunds − discounts) + delivery fee.
- **Refund assumption:** the cost-sheet note states 22% × (GMV − discount) + fee, without specifying refund economics. We apply that formula to net GMV linked to each original delivered order. A ₹100 refund reduces contribution by ₹22; we do not deduct it twice, reverse delivery fees or create extra fulfillment costs. This is an explicit analytical assumption, not a claim that the sheet specifies refund recovery. Ignoring refunds would overstate night contribution by ₹2.84/order (−₹21.52 instead of −₹24.36); the night-loss decision is unchanged.
- Contribution subtracts hourly rider cost, ₹7 packaging and ₹2,300 for every enabled store-night.
- All experiment assignments, including zero-order users, remain in frequency/conversion denominators.
- Experiment CIs are user-level Welch or customer-clustered delta-method intervals. No multiplicity correction; novelty is exploratory.

## Results

Clean delivered orders: 316,981. Since-launch night orders: 29,343. Night contribution: −₹24.36/order; day: ₹94.88/order. Free-delivery frequency lift: 14.8550%, 95% CI 9.99%–19.72%; contribution worsens by ₹19.43/assigned user. Conversion and AOV differences are inconclusive. See the report for interpretation and limitations.

## Submission links

Publish the app from Lovable to create a live dashboard link. Create or connect a **public GitHub repository** created after the brief unlock and include the checked PDF from Files. Add actual public dashboard and report URLs here after publication; no public repository or link has been invented.

The raw data remains outside the source archive. The report and analysis scripts are downloadable in the app; `src/assets/zippto_report.pdf.asset.json` references the checked report on Lovable asset storage.
