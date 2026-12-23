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
python -m pip install duckdb pandas numpy scipy reportlab
python analysis/verify_zippto.py /absolute/path/to/extracted/dataset
python analysis/build_analysis.py /absolute/path/to/extracted/dataset src/data
python analysis/make_report.py src/data /tmp/zippto_report.pdf
```

Run `analysis/zippto_answers.sql` with DuckDB from the extracted dataset folder. It normalizes cities and UTC timestamps before order-ID deduplication, excludes tests/cancellations, links refund rows and computes the full store-night calendar.

### Business definitions

- Night: 00:00 inclusive to 04:00 exclusive, IST.
- Launch: 28 September 2026, 00:00 IST. Observation window ends 22 November 2026.
- Net revenue: 22% × (GMV − refunds − discounts) + delivery fee.
- Contribution subtracts hourly rider cost, ₹7 packaging and ₹2,300 for every enabled store-night.
- All experiment assignments, including zero-order users, remain in frequency/conversion denominators.
- Experiment CIs are user-level Welch or customer-clustered delta-method intervals. No multiplicity correction; novelty is exploratory.

## Results

Clean delivered orders: 316,981. Since-launch night orders: 29,343. Night contribution: −₹24.36/order; day: ₹94.88/order. Free-delivery frequency lift: 14.8550%, 95% CI 9.99%–19.72%; contribution worsens by ₹19.43/assigned user. Conversion and AOV differences are inconclusive. See the report for interpretation and limitations.

## Submission links

Publish the app from Lovable to create a live dashboard link. Create or connect a **public GitHub repository** created after the brief unlock and include the checked PDF from Files. Add actual public dashboard and report URLs here after publication; no public repository or link has been invented.

The raw data remains outside the source archive. The report and analysis scripts are downloadable in the app; `src/assets/zippto_report.pdf.asset.json` references the checked report on Lovable asset storage.
