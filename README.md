# Bank Reporting Pipeline and Power BI Report
## Power BI Dashboard

![FDIC bank reporting dashboard](bank_reporting_dashboard.png)

The two original CSV snapshots are included, along with the validated reporting table and the original audit files. The rebuild uses Python's standard library. It recreates your eligibility and outcome rules and does not retrain the forecasting models.

## Verified against the supplied project

| Check | Result |
|---|---:|
| Latest listed closure used as the study cutoff | 2026-09-25 |
| Latest eligible report quarter | 2025-06-30 |
| Source reports | 377,390 |
| Eligible bank-quarter reports | 367,475 |
| Positive report rows within 365 days | 1,109 |
| Distinct eligible banks | 8,115 |
| Later holdout reports, 2019 through June 2025 | 126,856 |
| Positive holdout reports | 62 |

All fields in the original audit and all six 2019–2024 annual counts and baseline expectations reconciled. The cutoff is the last listed closure in this frozen extract, not a statement about actual coverage after that date. The holdout begins in 2019, separate from the cutoff.

## 1. Rebuild on your Windows computer

Extract this ZIP to a folder you can keep in place. Install Python 3.10 or newer and the Python launcher. Open PowerShell in the inner `bank_reporting` folder and run:

```powershell
py -3 -m unittest -v
py -3 rebuild.py --reconcile
```

Check the printed totals against the table above. A validation or reconciliation failure leaves the previous `output/bank_quarters.csv` in place.

## 2. Create the Windows schedule

From the same folder, run:

```powershell
.\scheduling\register.ps1
Start-ScheduledTask -TaskName 'Bank Reporting Refresh'
```

The registered time is Monday at 9 a.m. local time. Open **Task Scheduler → Task Scheduler Library → Bank Reporting Refresh** and verify **Last Run Result** is **0x0** after the task finishes. Then open `output/refresh.log` and check for **Exit code 0** and the updated timestamp on `output/bank_quarters.csv`. The task runs for your Windows account and needs access to the project folder and Python. For a screenshot demonstrating an automatic run, check again after the next Monday trigger.

This task rebuilds from the supplied historical snapshots, so counts should stay constant. New source acquisition is outside this package. For a later snapshot, review the analysis date window and update the reference audit before using it in the scheduled reconciliation.

## 3. Create the Power BI Desktop report

1. Select **Transform data → New Source → Blank Query → Advanced Editor**. Paste the contents of `power_bi/import.m`, replace the file path, and name the query **Bank Quarters**. Select **Close & Apply**.
2. In the report, select **New measure** and paste one formula at a time from `power_bi/measures.dax`. Format **Report Failure Rate** to three decimal places as a percentage.
3. Build the page **Bank Reporting Overview**:

| Visual | Fields |
|---|---|
| Cards | Eligible Reports, Distinct Banks, Reports Before Failure, Report Failure Rate |
| Line chart | report_date (raw date, not hierarchy) on X; Report Failure Rate on Y |
| Column chart | report_year on X; Reports Before Failure on Y |
| Slicer | report_year |
| Freshness card | Latest Report Quarter |

4. With the slicer cleared, verify **367,475**, **8,115**, **1,109**, and approximately **0.302%**. With years 2019–2024 selected, verify **117,860** eligible and **58** positive reports. Save as `Bank_Reporting_Overview.pbix`.
5. Add this interpretation note to the page: “Each row is one bank-quarter. A bank can appear in multiple quarters. Report failure rate measures the share of eligible reports preceding a listed failure within 365 days. Figures are retrospective. 2025 is partial.”

Use **Refresh** in Desktop after a successful scheduled CSV run. For automatic refresh after publishing to Power BI Service, set up data source credentials and a gateway for the local file. See [Microsoft’s scheduled refresh guide](https://learn.microsoft.com/en-us/power-bi/connect-data/refresh-scheduled-refresh).

## Resume evidence

Keep `output/validation.json`, the schedule's successful run log, and your Power BI report. Once you verify the Windows and Power BI steps, resume bullets can say:

- **Data Engineer:** Built a Python pipeline that joined 377,390 FDIC financial reports to closure data, validated 367,475 eligible bank-quarter rows against source audit totals, and scheduled the reporting rebuild with Windows Task Scheduler.
- **Data Analyst:** Built a Power BI report with DAX measures for 367,475 bank-quarter reports, including distinct banks, quarterly failure-related reporting rates, and year filters.
