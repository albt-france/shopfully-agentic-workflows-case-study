# Assumptions (simulated platform, `src/simulate_platform.py`, seed 42)

The platform is a **fictional** digital-flyer and drive-to-store offer platform. It is not ShopFully, and no real
retailer or group app is named. Retailers are `R001`-`R060`, regions are NUTS 2 codes only, users are roles
(`Account Manager 01`...), identifiers are synthetic (`INV-0001`, `CN-0001`, `CT-0001`, `TCK-00001`).

## Entities and period
- 60 retailers, 5 sectors (grocery, electronics, DIY, beauty, furniture), 4 countries (IT, ES, FR, DE), daily data from
  2025-06-01 to 2026-11-30 (as-of date 2026-11-30).
- Campaigns of 14-42 days per retailer with 1-11 day gaps; formats digital flyer (60%), store locator (20%), push offer (20%).
- Six-month contracts; a retailer that does not renew stops running campaigns.

## Delivery
- Daily impressions = 52,000 × retailer size (log-normal) × monthly level × within-year profile × day of week × noise.
- **Monthly level**: Eurostat retail trade volume (`sts_trtu_m`, G47) per country, divided by its mean; missing months
  copy the same month one year earlier. The series is seasonally adjusted, so it gives a level, not seasonality.
- **Within-year profile (assumption)**: Jan .92, Feb .90, Mar .97, Apr-May 1.00, Jun .98, Jul .97, Aug .90, Sep 1.00,
  Oct 1.03, Nov 1.10, Dec 1.15. Day of week: Mon .92 ... Fri 1.08, Sat 1.12, Sun .97.
- View rate by format: 12% / 7% / 9%; clicks = 5.5% of flyer views.
- **Visit rate (store visits per click)** = 0.6 × (1 − share of individuals buying online in 2025, Eurostat
  `isoc_ec_ib20`): IT 33.7%, ES 24.2%, FR 17.8%, DE 17.8%. "Inspired by", not a measured relationship.
- National holidays (Nager.Date): visit rate × 0.6, except Italy 10-17 August (×1.55 on 10-14, ×1.3 on 15, ×1.2 on 16-17),
  in both years.
- From July 2026: activity × 2.4 in DE and × 0.65 in IT (volume shift), and visit rate × 1.05 everywhere.

## Billing
- Price per 1,000 flyer views by format (€20 / €14 / €26) minus a retailer discount (0-15%).
- One invoice per campaign and service month, on deduplicated views, issued on the last day of the month.
- 24 make-good credit notes (5-15% of an invoice) booked in their service month, plus the R017 exception.

## CRM
- Renewal decisions: each decided renewal has a 28% chance of following an "at-risk episode" (views falling over 10 weeks, 4x support
  tickets over 120 days); churn probability 55% after an episode, 5% otherwise.
- Support tickets: 0.4 a month per retailer on average.
- 220 campaign notes from 8 neutral templates, plus one note with an injected instruction (R029).

## Processes
- Step durations, error rates, risk and feasibility scores, and the share of each step an agent could take are written in
  `src/simulate_platform.py` (`PROCESS`) and shown in `docs/process_maps.md`. They are assumptions to validate with the
  teams in week 1, not measurements.

## The 8 hidden events
Listed in the report (page 6) and checked by `sql/99_tests.sql`. The answer file `data/_hidden_truth.csv` is generated
locally and not published.
