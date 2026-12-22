# Zippto Night Owl - A/B Experiment Analysis Report (Phase 6)

## 1. Randomisation & Baseline Balance Check
- **Assigned Users**: `free_delivery` = **21,098** | `control` = **20,902** (Total = **42,000**)
- **Sample Ratio Mismatch (SRM) Test vs 50/50**: p-value = **0.3389** (no SRM; balanced split).
- **City Distribution Balance**: Chi-square p-value = **0.4925** (balanced across all 4 cities).
- **Pre-Launch Activity Balance (Weeks 1–8)**: Pre-launch orders/user p-value = **0.8257**; pre-launch GMV/user p-value = **0.5337** (zero pre-treatment bias).

## 2. Experiment Results Summary (Customer-Level Analysis)

| Metric | Free Delivery | Control | Abs Diff | Rel Lift | 95% CI | p-value | Sig (5%) | Method |
|---|---:|---:|---:|---:|---|---:|---|---|
| Night Conversion Rate (%) | 21.5281 | 21.1750 | +0.3531 | +1.67% | [-0.4307, +1.1369] | 0.3773 | No | Two-proportion z-test |
| Night Orders per Assigned User | 0.7467 | 0.6501 | +0.0966 | +14.85% | [+0.0672, +0.1263] | 1.661e-10 | Yes | Welch t-test + User Bootstrap 95% CI |
| Total Orders per Assigned User (Night + Day) | 4.2006 | 4.0714 | +0.1292 | +3.17% | [+0.0616, +0.1913] | 0.0001155 | Yes | Welch t-test + User Bootstrap 95% CI |
| Night GMV per Assigned User (₹) | 355.0855 | 308.5141 | +46.5714 | +15.10% | [+32.5171, +60.5356] | 3.473e-10 | Yes | Welch t-test + User Bootstrap 95% CI |
| Total GMV per Assigned User (₹) | 2,346.4252 | 2,272.4585 | +73.9667 | +3.25% | [+35.9083, +110.6748] | 0.0001353 | Yes | Welch t-test + User Bootstrap 95% CI |
| Night Variable CM per Assigned User (₹) | 27.8211 | 40.2984 | -12.4774 | -30.96% | [-14.1488, -10.8339] | 5.503e-48 | Yes | Welch t-test + User Bootstrap 95% CI |
| Total Variable CM per Assigned User (₹) | 364.3706 | 371.8357 | -7.4650 | -2.01% | [-13.9462, -1.2955] | 0.02035 | Yes | Welch t-test + User Bootstrap 95% CI |
| Night AOV (GMV / Night Order, ₹) | 475.5359 | 474.5427 | +0.9932 | +0.21% | [-4.0003, +6.2742] | 0.7036 | No | User-Cluster Bootstrap (1,500 resamples) |
| Night Variable CM per Order (₹) | 37.2584 | 61.9853 | -24.7269 | -39.89% | [-25.8069, -23.5742] | 0 | Yes | User-Cluster Bootstrap (1,500 resamples) |

## 3. Weekly Novelty Effect Check (Weeks 9–16)

| Week | Free Delivery (Orders/User) | Control (Orders/User) | Lift (%) |
|---:|---:|---:|---:|
| 9 | 0.1084 | 0.0794 | +36.57% |
| 10 | 0.1003 | 0.0789 | +27.19% |
| 11 | 0.0954 | 0.0851 | +12.05% |
| 12 | 0.0904 | 0.0790 | +14.42% |
| 13 | 0.0883 | 0.0801 | +10.19% |
| 14 | 0.0917 | 0.0815 | +12.51% |
| 15 | 0.0880 | 0.0819 | +7.47% |
| 16 | 0.0842 | 0.0843 | -0.03% |
