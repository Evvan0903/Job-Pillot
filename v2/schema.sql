CREATE TABLE IF NOT EXISTS companies (
 board text PRIMARY KEY, display_name text NOT NULL
);
CREATE TABLE IF NOT EXISTS ingestion_runs (
 run_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 snapshot text NOT NULL, loaded_at timestamptz NOT NULL DEFAULT now(),
 received int NOT NULL, rejected int NOT NULL, duplicates int NOT NULL,
 inserted int NOT NULL, updated int NOT NULL, unchanged int NOT NULL,
 CHECK(received=rejected+duplicates+inserted+updated+unchanged)
);
CREATE TABLE IF NOT EXISTS jobs (
 job_id text PRIMARY KEY, board text NOT NULL REFERENCES companies,
 upstream_id bigint NOT NULL, title text NOT NULL, location text NOT NULL,
 category text NOT NULL, seniority text NOT NULL, geo text NOT NULL, bay_area boolean NOT NULL,
 apply_url text NOT NULL, observed_at timestamptz NOT NULL, source_updated text,
 pay_low int, pay_high int, pay_currency text, pay_period text, pay_type text,
 content_hash text NOT NULL, details jsonb NOT NULL,
 UNIQUE(board,upstream_id),
 CHECK(job_id='greenhouse-'||board||'-'||upstream_id),
 CHECK((pay_low IS NULL AND pay_high IS NULL) OR
       (pay_low IS NOT NULL AND pay_high IS NOT NULL AND pay_low>0 AND pay_high>=pay_low))
);
CREATE TABLE IF NOT EXISTS skills (skill text PRIMARY KEY);
CREATE TABLE IF NOT EXISTS job_skills (
 job_id text REFERENCES jobs, skill text REFERENCES skills, PRIMARY KEY(job_id,skill)
);
CREATE TABLE IF NOT EXISTS observations (
 run_id bigint REFERENCES ingestion_runs, job_id text REFERENCES jobs,
 PRIMARY KEY(run_id,job_id)
);
CREATE INDEX IF NOT EXISTS jobs_role_geo ON jobs(category,geo);
CREATE INDEX IF NOT EXISTS skill_postings ON job_skills(skill,job_id);
CREATE OR REPLACE VIEW market AS
 SELECT j.*,c.display_name AS company FROM jobs j JOIN companies c USING(board)
 JOIN observations o USING(job_id)
 WHERE o.run_id=(SELECT max(run_id) FROM ingestion_runs WHERE snapshot='current');
