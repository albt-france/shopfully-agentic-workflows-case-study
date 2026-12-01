# Metrics dictionary

Generated from `data/metrics.yml` (one definition per metric). SIMULATED platform.

| Metric | Label | Definition | Formula | Unit | Owner |
|---|---|---|---|---|---|
| `impressions` | Impressions | Number of times a flyer or offer was displayed in a feed. | `SUM(impressions)` | count | Marketing |
| `flyer_views` | Flyer views | Number of times a digital flyer was opened (deduplicated tracking events). | `SUM(flyer_views)` | count | Sales |
| `clicks` | Clicks | Clicks on an offer, a store locator or a store page inside a flyer. | `SUM(clicks)` | count | Marketing |
| `store_visits` | Estimated store visits | Modelled store visits attributed to the campaign (an estimate, not a count of people). | `SUM(store_visits_est)` | count | Marketing |
| `flyer_ctr` | Flyer CTR (sales definition) | Clicks divided by flyer views. Used by Sales in account reviews. | `SUM(clicks) / SUM(flyer_views)` | percent | Sales |
| `impression_ctr` | Impression CTR (marketing definition) | Clicks divided by impressions. Used by Marketing in campaign analysis. | `SUM(clicks) / SUM(impressions)` | percent | Marketing |
| `view_rate` | View rate | Flyer views divided by impressions. | `SUM(flyer_views) / SUM(impressions)` | percent | Marketing |
| `visit_rate` | Visit rate | Estimated store visits divided by clicks. | `SUM(store_visits_est) / SUM(clicks)` | percent | Marketing |
| `invoiced_revenue` | Invoiced revenue | Invoiced amount for the service month, before credit notes (EUR). | `SUM(invoiced_eur)` | eur | Finance |
| `credit_notes` | Credit notes | Credit notes for the service month (EUR, positive amounts), whatever the month they were booked in. | `SUM(credited_eur)` | eur | Finance |
| `net_revenue` | Net revenue | Invoiced revenue minus credit notes, by service month (EUR). | `SUM(net_eur)` | eur | Finance |

## Terms that need a choice

Some words mean different things to different teams. The agents never pick one silently; they return both, named.

- **ctr** -> `flyer_ctr`, `impression_ctr`
- **click-through rate** -> `flyer_ctr`, `impression_ctr`
