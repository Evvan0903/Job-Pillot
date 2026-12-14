-- 01_inventory
SELECT count(*) postings,count(distinct job_id) ids,count(distinct board) boards,count(distinct company) names,
 count(distinct apply_url) links,count(*) filter(where location='Unknown') unknown_location,
 count(*) filter(where details->>'skills' is not null) with_skills,count(pay_low) comparable_pay
FROM market;
-- 02_segment
SELECT category,count(*) n,round(100.0*count(*)/sum(count(*)) over(),2) pct,
 count(*) filter(where bay_area) bay_area FROM market GROUP BY category ORDER BY n DESC;
-- 03_demand
WITH base AS (SELECT * FROM market WHERE category IN ('Analytics/BI','Data Science'))
SELECT skill,count(*) n,round(100.0*count(*)/(SELECT count(*) FROM base),2) pct,
 count(*) filter(where bay_area) bay_area FROM base JOIN job_skills USING(job_id) GROUP BY skill ORDER BY n DESC,skill;
-- 04_seniority
SELECT category,CASE WHEN title ~* '\m(staff|principal|senior|sr)\M' THEN 'senior+' WHEN title ~* '\m(junior|intern|graduate|entry|new grad)\M' THEN 'early' ELSE 'other or unstated' END AS level,count(*) n FROM market GROUP BY 1,2 ORDER BY 1,3 DESC;
-- 05_geo
SELECT geo,count(*) n,count(*) filter(where category in ('Analytics/BI','Data Science')) target
FROM market GROUP BY geo ORDER BY n DESC;
-- 06_pairs
SELECT a.skill skill_a,b.skill skill_b,count(*) n,count(*) filter(where bay_area) bay_area
FROM market JOIN job_skills a USING(job_id) JOIN job_skills b USING(job_id)
WHERE a.skill<b.skill AND category IN ('Analytics/BI','Data Science') GROUP BY 1,2 ORDER BY n DESC,1,2 LIMIT 20;
-- 07_pay
SELECT board,pay_currency,pay_period,pay_type,count(*) n,
 percentile_cont(0.5) within group(order by (pay_low+pay_high)/2.0) median_midpoint
FROM market WHERE (pay_currency,pay_period,pay_type)=('USD','annual','base')
GROUP BY 1,2,3,4 ORDER BY n DESC;
-- 08_concentration
WITH t AS (SELECT board,count(*) n FROM market WHERE category IN ('Analytics/BI','Data Science') GROUP BY board)
SELECT board,n,dense_rank() over(order by n DESC) position,round(100.0*n/sum(n) over(),2) share FROM t ORDER BY n DESC,board;
-- 09_coverage
SELECT profile,count(*) retrieved,count(*) filter(where excluded='') eligible,
 least(10,count(*) filter(where excluded='')) slots FROM candidates JOIN market USING(job_id) GROUP BY profile ORDER BY profile;
-- 10_exclusions
WITH t AS (SELECT profile,regexp_replace(excluded,'[0-9]+','N','g') reason,count(*) n FROM candidates WHERE excluded<>'' GROUP BY 1,2)
SELECT *,row_number() over(partition by profile order by n desc,reason) reason_rank FROM t ORDER BY profile,reason_rank;
-- 11_missing
SELECT category,count(*) n,count(*) filter(where pay_low is null) unverified_pay,
 count(*) filter(where details->>'skills' is null) no_dictionary_match FROM market GROUP BY category ORDER BY n DESC;
-- 12_overlap
WITH membership AS (SELECT DISTINCT job_id,snapshot FROM observations JOIN ingestion_runs USING(run_id))
SELECT count(*) filter(where archived and captured) shared,count(*) filter(where archived and not captured) archive_only,
 count(*) filter(where captured and not archived) capture_only FROM
 (SELECT job_id,bool_or(snapshot='archive') archived,bool_or(snapshot='current') captured FROM membership GROUP BY job_id) s;
-- 13_sensitivity
WITH segment AS (
 SELECT board,job_id FROM market WHERE category IN ('Analytics/BI','Data Science')
), counts AS (
 SELECT board,count(distinct job_id) AS n,count(*) FILTER (WHERE skill='SQL') AS s,
 count(*) FILTER (WHERE skill='Python') AS p FROM segment LEFT JOIN job_skills USING(job_id) GROUP BY board
), gaps AS (
 SELECT board AS omitted_board,
 100.0*(sum(s-p) OVER ()-s+p)/nullif(sum(n) OVER ()-n,0) AS gap_pp FROM counts
)
SELECT count(*) AS boards,round(min(gap_pp),2) AS low_pp,round(max(gap_pp),2) AS high_pp,
 count(*) FILTER (WHERE gap_pp<=0) AS nonpositive FROM gaps;
