# 🦉 Zippto Night Owl — Business Impact, Customer Behaviour & Unit Economics Analysis

> **Decoding Midnight Demand. Measuring Business Impact.**  
> *India AI Open Data Analyst (Gen AI) Project — End-to-End Python, MySQL / TiDB Cloud, Statistical Experimentation, Forecasting & Enterprise Streamlit BI Platform*
>
> - **Live App**: [**Live Dashboard**](https://zippto-night-owl-analysis-xnffkw7pzbmqszrvm7ar3n.streamlit.app/)
> - **Repository**: https://github.com/Mahesh-00/zippto-night-owl-analysis

---

## 1. Project Overview
Zippto is a 10-minute grocery delivery platform operating across **Bengaluru, Mumbai, Gurugram, and Hyderabad**. Eight weeks into a 16-week observation window (on **28 September 2026, 00:00 IST**), Zippto launched **00:00–04:00 IST ("Night Owl") delivery** across 16 night-enabled dark stores alongside a **42,000-user randomized free-delivery A/B experiment**.

- **CFO Concern**: Night operations are losing money.
- **Growth Team Hypothesis**: Night delivery builds customer habits and increases future purchases.
- **Objective**: Deliver an evidence-based, reproducible financial and statistical evaluation to guide strategic action.

---

## 2. Business Problem & Objectives
1. Clean and reconcile 340,249 raw order records (mixed UTC/IST timestamps, duplicate `order_id`s, city aliases, QA test orders, and negative refund rows).
2. Build a normalized **MySQL** relational database (`zippto_night_owl`) with strict PK/FK integrity.
3. Answer all **12 official business questions** in both SQL and Python.
4. Model complete **unit economics** (including all **896** night-enabled store-nights, zero-order nights included) and break-even sensitivity.
5. Evaluate the **42,000-user Free-Delivery A/B test** at the customer level with confidence intervals, significance tests, and weekly novelty-effect tracking.
6. Build an enterprise **Streamlit BI Dashboard** with a deterministic **Ask the Data** Natural Language Analytics Assistant, 4-week demand forecast, and downloadable executive PDFs.

---

## 3. Dataset Description & Authorized Access
- **Source**: India AI Open Data Analyst (Round 2) — `zippto_night_owl_v1.1.zip` (`https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip`).
- **Redistribution Policy**: Raw and processed CSV/DB files are excluded from Git via `.gitignore` because third-party dataset redistribution terms are not explicitly permissive. Authorized evaluators can download the archive from the official link above and place the extracted files in `data/raw/`.
- **Tables**: `orders.csv` (340,249 raw rows), `customers.csv` (42,000), `stores.csv` (28; 16 night-enabled), `riders.csv` (240), `experiment_assignment.csv` (42,000), `cost_rider_by_hour.csv` (24), `cost_sheet.json`.

---

## 4. Technologies Used
- **Backend & Analytics**: Python 3.12, Pandas, NumPy, SciPy
- **Database**: MySQL Community Server - GPL `26.7.0` (`mysql-connector-python`, SQLAlchemy `URL.create()`)
- **Frontend BI**: Streamlit, Plotly, Custom SaaS CSS
- **Reporting & Testing**: ReportLab, Matplotlib, Pytest, Streamlit `AppTest`

---

## 5. Data Cleaning Methodology (`src/data_cleaning.py`)
| Step | Issue | Rows Affected | Resolution |
|---:|---|---:|---|
| 1 | Mixed UTC & IST timestamps | 102,224 | Converted `legacy_pos` (`Z`) UTC timestamps to IST (`+05:30`); preserved `created_at_raw` |
| 2 | City spelling variants | 102,359 | Standardised to `Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad` |
| 3 | Exact duplicate rows | 1,133 | Removed exact duplicate rows |
| 4 | Non-exact duplicate `order_id`s | 2,569 | Verified 0 business-field conflicts after IST + city normalisation; kept `app` > `legacy_pos` |
| 5 | QA / Test orders (`C_TEST_QA`) | 900 | Excluded unique test orders (17 duplicate test rows removed in Steps 3–4) |
| 6 | Negative refund rows (`-R`) | 10,005 | Separated into `clean_refunds.csv` (₹3,374,553.45) and linked 1:1 to base orders |
| 7 | Missing values | 18,921 | Filled missing `promo_code` with `'NONE'`; preserved `NaN` `delivered_minutes` on `CANCELLED` |

**Result**: **325,642** unique base orders (**316,981** `DELIVERED`, **8,661** `CANCELLED`) across Weeks 1–16 (`2026-08-03` to `2026-11-22 IST`).

---

## 6. Database Architecture: Local MySQL & TiDB Cloud (`sql/`, `src/database.py`, `src/migrate_to_tidb.py`)
- **Local Database**: `zippto_night_owl` (`MySQL Community Server - GPL`, version `26.7.0`, host `localhost`, port `3307`)
- **8 Relational Tables**: `customers`, `stores`, `riders`, `experiment_assignments`, `cost_rider_by_hour`, `cost_sheet`, `orders`, `refunds`
- **Integrity**: Verified **0 foreign-key orphans**, **100% PK uniqueness**, and exact refund reconciliation (**₹3,374,553.45** across `10,005` rows). See [reports/database_design.md](reports/database_design.md) and [reports/database_validation_report.md](reports/database_validation_report.md).

### TiDB Cloud Starter (Production Cloud Backend)
- **Database**: TiDB Cloud Starter (`zippto_night_owl`, MySQL-compatible over port `4000`, `8.0.11-TiDB-v8.5.3-serverless`).
- **TLS Security**: Enforces CA certificate and hostname verification (`ssl_verify_cert=True`, `ssl_verify_identity=True`) via `ssl_ca` (local `.pem` path) or `ssl_ca_pem` (inline PEM in Streamlit Cloud secrets).
- **Migration**: `src/migrate_to_tidb.py` migrates all 8 tables (419,940 rows) from local MySQL to TiDB Cloud in parent-before-child order with batch streaming and post-migration validation.
- **Credential Safety**: `st.secrets["tidb"]` (or `TIDB_*` environment variables) takes priority over local MySQL. Never commit `.env`, `.streamlit/secrets.toml`, `*.pem` certificates, or passwords to GitHub.

---

## 7. Key Verified Results (Phases 4–6)

### Business Questions Summary
- **Delivered Orders (16 Weeks)**: **316,981**
- **Net GMV by City (Since Launch)**: #1 **Bengaluru** (₹32,123,771.74), #2 **Mumbai** (₹29,164,027.49), #3 **Gurugram** (₹17,017,372.66), #4 **Hyderabad** (₹16,815,852.52)
- **Night Order Share (Since Launch)**: **16.89%** (`29,343 / 173,726`)
- **AOV (Since Launch)**: Night **₹475.08** | Day **₹575.30**
- **On-Time Delivery %**: Night **80.31%** | Day **66.58%**
- **Night Repeat Rate**: **85.72%** (`7,687 / 8,968` night customers placed ≥2 night orders)
- **Refund Rate**: Night **2.72%** | Day **1.81%**

### Unit Economics (`cost_sheet.json` Formula)
`Net Revenue = 0.22 * (GMV - Discount) + Delivery Fee` | `Night Store Cost = ₹2,300 × 896 store-nights = ₹2,060,800`
- **Night Overall CM**: **−₹631,513.43** (**−₹21.52/order**; variable CM before store cost is **+₹48.71/order**)
- **Day Overall CM**: **+₹14,030,312.70** (**+₹97.17/order**)
- **City Night CM/Order**: Bengaluru **−₹1.77** (44.96 orders/night) | Mumbai **−₹9.41** (40.06) | Gurugram **−₹50.65** (23.39) | Hyderabad **−₹52.14** (22.59)
- **Break-Even Density**: **47.22 orders/store-night** (vs **32.75** actual).

### A/B Experiment (`free_delivery` 21,098 vs `control` 20,902)
- **Baseline Balance**: SRM p = **0.3389**, City p = **0.4925**, Pre-launch orders p = **0.8257**.
- **Night Orders / User**: `0.7467` vs `0.6501` (**+14.86%**, p = `1.66e-10`).
- **Night Conversion Rate**: `21.53%` vs `21.18%` (+1.67%, p = `0.3773`, **not significant**).
- **Night Variable CM / Order**: `₹37.26` vs `₹61.99` (**−39.89%**, p < `1e-16`).
- **Novelty Decay**: Weekly lift fell from **+36.57% (Week 9)** to **−0.03% (Week 16)**.

---

## 8. Dashboard, Screenshots & Ask the Data Features
- **Live Deployment**: [**Live Dashboard**](https://zippto-night-owl-analysis-xnffkw7pzbmqszrvm7ar3n.streamlit.app/)
- **12-Page Enterprise SaaS Streamlit App**: Light canvas + Dark Navy sidebar + Teal/Emerald accents (`Executive Overview`, `Data Quality`, `Sales Analytics`, `Unit Economics`, `Customer Analytics`, `Delivery Performance`, `A/B Testing`, `Demand Forecast`, `Ask the Data`, `SQL & Methodology`, `Reports`).
- **Ask the Data (`src/ask_data_engine.py`)**: Natural-language intent parser with strict Net Revenue vs Net GMV separation, 6 topic tabs, follow-up context (`What about Bengaluru?`, `Compare it with Mumbai.`), metadata strip, and out-of-scope protection.

### Dashboard Screenshots

#### Home
![Home](docs/screenshots/01_Home.png)

#### Unit Economics
![Unit Economics](docs/screenshots/05_Unit_Economics.png)

#### A/B Testing
![A/B Testing](docs/screenshots/08_AB_Testing.png)

#### Ask the Data
![Ask the Data](docs/screenshots/10_%20Ask_the_Data.png)

**Additional Dashboard Pages:**
[Executive Overview](docs/screenshots/02_Executive_Overview.png) |
[Data Quality](docs/screenshots/03_%20Data_Quality.png) |
[Sales Analytics](docs/screenshots/04_Sales_Analytics.png) |
[Customer Analytics](docs/screenshots/06_Customer_Analytics.png) |
[Delivery Performance](docs/screenshots/07_Delivery_Performance.png) |
[Demand Forecast](docs/screenshots/09_Demand_Forecast.png) |
[SQL & Methodology](docs/screenshots/11_SQL.png) |
[Reports](docs/screenshots/12_Reports.png)

---

## 9. Project Folder Structure
```text
zippto-night-owl/
├── app/
│   ├── Home.py
│   ├── components/         # data_loader.py, ui.py
│   ├── pages/              # 01_Executive_Overview.py ... 11_Reports.py
│   └── styles/             # theme.css
├── src/                    # Cleaning, MySQL loader, metrics, UE, A/B, forecast, NL engine, PDFs
├── sql/                    # 01_create_database.sql ... 07_experiment_analysis.sql
├── reports/                # PDFs (cfo_memo.pdf, final_report.pdf), CSVs, audit MDs, figures/
├── tests/                  # 11 pytest suites (including 34 Ask the Data tests & AppTest)
├── .streamlit/config.toml
├── .env.example
├── .gitignore
└── requirements.txt
```

---

## 10. Installation, Local Execution & Cloud Deployment
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
1. Extract raw dataset files into `data/raw/`.
2. Run cleaning: `python src/data_cleaning.py`
3. Configure `.env` from `.env.example` and load local MySQL:
   ```powershell
   python src/database.py --mysql --host localhost --port 3307 --user root --db zippto_night_owl --prompt-password
   ```
4. *(Optional)* Migrate all 8 tables from local MySQL to TiDB Cloud:
   ```powershell
   .venv\Scripts\python.exe src/migrate_to_tidb.py
   ```
5. Launch Dashboard locally (connects to TiDB Cloud if `TIDB_*` is set, otherwise local MySQL):
   ```powershell
   $env:MYSQL_HOST="localhost"; $env:MYSQL_PORT="3307"; $env:MYSQL_USER="root"; $env:MYSQL_DB="zippto_night_owl"
   $env:MYSQL_PASSWORD="<your_password>"
   .venv\Scripts\python.exe -m streamlit run app/Home.py
   ```
6. **Streamlit Community Cloud Deployment**:
   - Deploy `app/Home.py` from `https://github.com/Mahesh-00/zippto-night-owl-analysis`.
   - Add your `[tidb]` credentials and `ssl_ca_pem` (contents of `isrgrootx1.pem`) in **App Settings → Secrets**.

## 11. Testing
```powershell
.venv\Scripts\python.exe -m pytest -v
```
All **20 tests** pass (data cleaning, 12 business questions, unit economics, A/B experiment, 34 Ask the Data NL/accuracy checks, all 12 Streamlit `AppTest` pages, and TiDB Cloud TLS/credential resolution tests).

---

## 12. Business Recommendations & Limitations
- **Recommendations**: (1) Continue night delivery selectively in **Bengaluru & Mumbai**; (2) Pause or consolidate **Hyderabad & Gurugram** (or restrict to 00:00–02:00 IST); (3) End blanket free delivery and test minimum-order thresholds (e.g., ≥₹599).
- **Assumptions & Limitations**: Contribution margin excludes corporate overhead/marketing CAC; sensitivity scenarios are hypothetical projections; daytime customer comparisons reflect association rather than causation.

**Author**: Mahesh ([GitHub Repository](https://github.com/Mahesh-00/zippto-night-owl-analysis)) — India AI Open Data Analyst Project.
