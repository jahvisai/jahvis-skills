-- Four ready questions. Run one with:
--   node scripts/ads_db.mjs query --question cost_per_result_by_week
-- Each is one read-only SELECT. "no data" means the database holds no number for it. It never means 0.
-- Weeks start on Monday, the same as the weekly report.

-- name: cost_per_result_by_week
-- ask: What did one result cost each week, next to the target in force that week?
-- The target is the newest one saved on or before the last day of the week.
WITH weekly AS (
  SELECT client_key,
         date_trunc('week', day)::date AS week_start,
         max(result_event) AS result_event,
         max(currency) AS currency,
         sum(spend) AS spend,
         sum(results) AS results,
         count(*) FILTER (WHERE results IS NULL) AS rows_with_no_result_data
  FROM ad_days
  GROUP BY client_key, date_trunc('week', day)
)
SELECT w.client_key,
       w.week_start,
       w.result_event,
       w.currency,
       round(w.spend, 2) AS spend,
       w.results,
       CASE WHEN w.results > 0 THEN round(w.spend / w.results, 2) END AS cost_per_result,
       k.target_cost_per_result AS target,
       k.max_cost_per_result AS maximum,
       CASE
         WHEN w.results IS NULL THEN 'no data'
         WHEN w.results = 0 THEN 'no results'
         WHEN k.target_cost_per_result IS NULL THEN 'no target saved'
         WHEN w.spend / w.results <= k.target_cost_per_result THEN 'within target'
         WHEN k.max_cost_per_result IS NOT NULL AND w.spend / w.results > k.max_cost_per_result THEN 'over the maximum'
         ELSE 'above target'
       END AS against_target,
       w.rows_with_no_result_data
FROM weekly w
LEFT JOIN LATERAL (
  SELECT target_cost_per_result, max_cost_per_result
  FROM kpi_targets t
  WHERE t.client_key = w.client_key AND t.valid_from <= w.week_start + 6
  ORDER BY t.valid_from DESC, t.id DESC
  LIMIT 1
) k ON true
ORDER BY w.client_key, w.week_start;

-- name: spend_with_no_results
-- ask: Which ads spent money and got 0 results, and how much?
SELECT client_key,
       ad_name,
       max(currency) AS currency,
       round(sum(spend), 2) AS spend,
       sum(results) AS results,
       min(day) AS first_day,
       max(day) AS last_day,
       count(*) FILTER (WHERE results IS NULL) AS days_with_no_result_data
FROM ad_days
GROUP BY client_key, ad_id, ad_name
HAVING sum(spend) > 0 AND sum(results) = 0
ORDER BY sum(spend) DESC;
-- Ads whose every day has no result data are left out on purpose: no data is not 0.

-- name: best_idea_by_cost_per_lead
-- ask: Which idea has the lowest cost per lead across all clients (at least 10 leads)?
-- Change 10 to the number of leads you need before you trust a cost. Ads are matched to ideas by ad name.
SELECT d.client_key,
       l.idea_id,
       i.name AS idea,
       i.hook,
       count(DISTINCT d.ad_id) AS ads,
       max(d.currency) AS currency,
       round(sum(d.spend), 2) AS spend,
       sum(d.results) AS leads,
       round(sum(d.spend) / sum(d.results), 2) AS cost_per_lead
FROM ad_days d
JOIN launch_ads l ON l.client_key = d.client_key AND l.ad_name = d.ad_name
LEFT JOIN ad_ideas i ON i.client_key = l.client_key AND i.idea_id = l.idea_id
WHERE d.result_event = 'lead' AND l.idea_id IS NOT NULL
GROUP BY d.client_key, l.idea_id, i.name, i.hook
HAVING sum(d.results) >= 10
ORDER BY sum(d.spend) / sum(d.results) ASC;

-- name: meta_leads_vs_own_records
-- ask: Each week, how many leads did Meta count and how many did the client's own records show?
-- A week with no records saved shows "no data" in own_leads. It is not 0.
SELECT coalesce(m.client_key, o.client_key) AS client_key,
       coalesce(m.week_start, o.week_start) AS week_start,
       m.meta_leads,
       o.own_leads,
       m.meta_leads - o.own_leads AS gap
FROM (
  SELECT client_key, date_trunc('week', day)::date AS week_start, sum(results) AS meta_leads
  FROM ad_days WHERE result_event = 'lead'
  GROUP BY client_key, date_trunc('week', day)
) m
FULL JOIN (
  SELECT client_key, date_trunc('week', lead_date)::date AS week_start, count(*) AS own_leads
  FROM leads
  GROUP BY client_key, date_trunc('week', lead_date)
) o ON o.client_key = m.client_key AND o.week_start = m.week_start
ORDER BY 1, 2;
