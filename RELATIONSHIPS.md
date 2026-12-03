# PhonePe Pulse — Data Model & Relationships

## The six files at a glance

| File | Grain (one row =) | Rows | Key columns | Measures |
|---|---|---|---|---|
| `aggregated_transaction` | state × year × quarter × transaction type | 3,594 | states, year, quarter, trans_type | trans_counts, amount |
| `aggregated_user` | state × year × quarter × device brand | 6,732 | states, year, quarter, brand | user_counts, percentage |
| `map_transaction` | state × year × quarter × district | 14,636 | states, year, quarter, district | trans_counts, amount |
| `map_user` | state × year × quarter × district | 14,640 | states, year, quarter, district | registered_user_counts |
| `top_transaction` | state × year × quarter × top-N district | 5,920 | states, year, quarter, district | trans_counts, amount |
| `top_user` | state × year × quarter × top-N district | 5,920 | states, year, quarter, district | registered_user_counts |

Coverage: **20 quarters** (2018 Q1 → 2022 Q4), **36 states/UTs**,
**723 districts**, **5 transaction types**,
**20 device brands**.

## The two axes: Transaction vs User

The six files form a 2 × 3 grid:

```
                 AGGREGATED            MAP                  TOP
              (state-level)      (district-level)     (top-N districts)
TRANSACTION   aggregated_        map_                 top_
              transaction        transaction          transaction
USER          aggregated_        map_                 top_
              user               user                 user
```

- **Transaction files** carry `trans_counts` (number of transactions) and `amount` (₹ value).
- **User files** carry `user_counts` / `registered_user_counts` (number of registered users).
- **Aggregated** = one row per state (no district). **Map** = one row per district (full coverage).
  **Top** = only the top-N districts per state-period (max 10, mean 8.22).

## Shared keys and join logic

All six share the composite key **`(states, year, quarter)`**. The district-level files add **`district`**.

```sql
-- state-level: transaction + user side by side
SELECT t.states, t.year, t.quarter,
       SUM(t.amount) AS amount, SUM(u.user_counts) AS users
FROM aggregated_transaction t
JOIN aggregated_user u
  ON t.states = u.states AND t.year = u.year AND t.quarter = u.quarter
GROUP BY 1,2,3;

-- district-level: transaction + user side by side
SELECT t.states, t.district, t.year, t.quarter,
       SUM(t.amount) AS amount, SUM(u.registered_user_counts) AS users
FROM map_transaction t
JOIN map_user u
  ON t.states = u.states AND t.district = u.district
 AND t.year = u.year AND t.quarter = u.quarter
GROUP BY 1,2,3,4;
```

**Important:** join at the *same grain*. `aggregated_transaction` has 5 rows per state-period
(one per transaction type) and `aggregated_user` has ~20 (one per brand), so you must
`SUM()` before joining or you will fan out and multiply the totals.

## Verified relationships

- **`map_transaction` reconciles exactly to `aggregated_transaction`** at state × year × quarter:
  correlation **1.0000**, max absolute difference **0.0283** across
  720 state-periods. The district file is the same money, split finer.
- **`top_transaction` is a subset of `map_transaction`** — the top-N districts per state-period
  (max 10 districts). It is a convenience extract, not new data.
- **`aggregated_user` stops at 2022 Q1** (17 quarters) while
  **`map_user` covers all 20 quarters**. For the full user trend use `map_user`.
- **`top_user` is a subset of `map_user`** (top-N districts per state-period).

## Totals (sanity check)

| Measure | Value |
|---|---|
| Total transaction value (aggregated) | ₹121.41 L Cr |
| Total transaction value (map) | ₹121.41 L Cr |
| Total transactions | 71,723,727,320 |
| Total users (aggregated_user) | 3,460,325,192 |
| Total users (map_user) | 4,702,018,673 |

## Key insights

1. **Explosive growth.** Transaction value grew **110.1×** from
   2018 Q1 (₹17,183.34 Cr) to
   2022 Q4 (₹18.91 L Cr) — a CAGR of
   **169.0%**. Volume grew 89.5×.
2. **Peer-to-peer dominates.** P2P is **77.1%** of value in
   2022 Q4, ahead of merchant payments — PhonePe is still primarily a
   person-to-person rail, with merchant payments the growth frontier.
3. **Concentration.** The top 3 states hold **37.2%** of all value;
   5 of 36 states account for half.
   Telangana leads with 13.6%.
4. **Users and transactions move together in scale, not in growth.** Across states, the *level* of
   transaction value tracks the user base almost perfectly (r = 0.86,
   log-log r = 0.99) — a bigger user base means proportionally more value.
   But *growth rates* are uncorrelated (r = 0.01): the states that added users
   fastest were not the states that added value fastest. **Per-user monetisation, not headcount, is the
   differentiator** — the lever is deepening engagement in existing markets, not just acquiring more users.
5. **Ticket size is stable.** Average ticket is **₹1,693** overall, ranging
   ₹1,278–₹1,919 across quarters — growth is driven by
   *more* transactions, not *bigger* ones.
6. **Device mix is Android-led.** Xiaomi leads with
   **25.1%** of users; the top 3 brands hold 62.6%.
