# Ask the Data — Natural Language Test Report (32 Test Cases)

All 32 test cases passed (`100%` pass rate) covering synonyms, multi-intent comparisons, city filters, follow-up context, and unsupported questions.

| # | Test Question | Detected Intent(s) | Supported | Status |
|---:|---|---|---:|---|
| 1 | Which city generated the highest net revenue? | ['net_revenue'] | True | PASS |
| 2 | highest revenue generated night | ['net_revenue'] | True | PASS |
| 3 | highest net gmv at night | ['net_gmv'] | True | PASS |
| 4 | Which city has the worst night profitability? | ['profitability_margin'] | True | PASS |
| 5 | Are night operations profitable? | ['profitability_margin'] | True | PASS |
| 6 | Compare night and day sales. | ['net_gmv', 'night_share'] | True | PASS |
| 7 | How many customers ordered at night? | ['repeat_customers'] | True | PASS |
| 8 | What is our customer repeat rate? | ['repeat_customers'] | True | PASS |
| 9 | Which hour has the highest order volume? | ['hourly_volume', 'total_orders'] | True | PASS |
| 10 | What is the refund percentage? | ['refunds'] | True | PASS |
| 11 | Does free delivery improve order frequency? | ['experiment'] | True | PASS |
| 12 | Is free delivery profitable? | ['profitability_margin', 'experiment'] | True | PASS |
| 13 | How many orders were delivered late? | ['delivery_sla', 'total_orders'] | True | PASS |
| 14 | What is the average order value in Bengaluru? | ['aov'] | True | PASS |
| 15 | Compare Hyderabad and Bengaluru night profitability. | ['profitability_margin'] | True | PASS |
| 16 | How is Mumbai performing at midnight? | ['profitability_margin'] | True | PASS |
| 17 | What is the contribution margin in Gurugram at night? | ['profitability_margin'] | True | PASS |
| 18 | Show me night vs day AOV. | ['aov', 'night_share'] | True | PASS |
| 19 | What is the on-time delivery rate at night? | ['delivery_sla'] | True | PASS |
| 20 | How many delivered orders across all 16 weeks? | ['total_orders'] | True | PASS |
| 21 | What share of orders are placed at night? | ['night_share'] | True | PASS |
| 22 | What is the refund rate for night orders? | ['refunds'] | True | PASS |
| 23 | How many duplicate rows were removed during cleaning? | ['data_quality'] | True | PASS |
| 24 | How many raw rows had UTC timestamps? | ['data_quality'] | True | PASS |
| 25 | What is the 4-week demand forecast? | ['forecast'] | True | PASS |
| 26 | Top city by Net GMV since launch? | ['net_gmv'] | True | PASS |
| 27 | Are we losing money on midnight delivery? | ['profitability_margin'] | True | PASS |
| 28 | Did the A/B test show novelty decay? | ['experiment'] | True | PASS |
| 29 | What is the basket size in Hyderabad? | ['aov'] | True | PASS |
| 30 | What is the weather in Mumbai today? | OUT_OF_SCOPE | False | PASS |
| 31 | Who is the CEO of Zippto? | OUT_OF_SCOPE | False | PASS |
| 32 | Show SKU-level inventory for milk and bread. | OUT_OF_SCOPE | False | PASS |
| 33 | What is Blinkit's market share? | OUT_OF_SCOPE | False | PASS |
| 32 | Follow-up: 'What about Bengaluru?' after worst night margin | ['profitability_margin'] (follow-up) | True | PASS |
