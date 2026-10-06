-- Aggregate each many-to-many relation independently before the final joins.
CREATE OR REPLACE TEMP TABLE _p02_movies AS
SELECT *, CASE WHEN catalog_source='movielens_archive' THEN NULL ELSE release_date END AS exact_date,
 CASE WHEN catalog_source='movielens_archive' THEN 'YEAR' WHEN release_date IS NOT NULL THEN 'DAY' ELSE 'UNKNOWN' END AS date_precision
FROM dim_movie;

-- Numeric mapping alone is insufficient: reject Kaggle title/year mismatch.
-- Identical required values deduplicate; multiple versions for a movie exclude.
CREATE OR REPLACE TEMP TABLE _p02_trusted_kaggle AS
WITH candidates AS (
 SELECT DISTINCT s.tmdb_id,s.name,s.year,s.score,s.votes,s.budget,s.gross,s.runtime
 FROM silver_kaggle_movie s JOIN _p02_movies m ON s.tmdb_id=m.movie_key
 WHERE s.year=m.release_year AND p02_normalize_title(s.name) IS NOT NULL
 AND p02_normalize_title(s.name) IN(p02_normalize_title(m.title),p02_normalize_title(m.original_title))
), trusted_keys AS (
 SELECT tmdb_id FROM candidates GROUP BY 1 HAVING count(*)=1
)
SELECT c.* FROM candidates c JOIN trusted_keys USING(tmdb_id);

CREATE OR REPLACE TEMP TABLE _p02_finance AS
SELECT m.movie_key,
 CASE WHEN s.budget>0 AND isfinite(s.budget) THEN s.budget
 WHEN k.budget>0 AND isfinite(k.budget) THEN k.budget END AS budget,
 CASE WHEN s.revenue>0 AND isfinite(s.revenue) THEN s.revenue
 WHEN k.gross>0 AND isfinite(k.gross) THEN k.gross END AS revenue,
 CASE WHEN s.budget>0 AND isfinite(s.budget) THEN 'silver_tmdb'
 WHEN k.budget>0 AND isfinite(k.budget) THEN 'strict_kaggle' ELSE 'UNAVAILABLE' END AS budget_source,
 CASE WHEN s.revenue>0 AND isfinite(s.revenue) THEN 'silver_tmdb'
 WHEN k.gross>0 AND isfinite(k.gross) THEN 'strict_kaggle' ELSE 'UNAVAILABLE' END AS revenue_source
FROM _p02_movies m LEFT JOIN silver_movie s ON m.movie_key=s.tmdb_id AND m.catalog_source='tmdb_2026'
LEFT JOIN _p02_trusted_kaggle k ON m.movie_key=k.tmdb_id;

CREATE OR REPLACE TEMP TABLE _p02_people AS
SELECT DISTINCT p.movie_key,p.person_key,
 CASE WHEN lower(p.credit_type)='cast' THEN 'cast' ELSE 'director' END AS role,
 bool_or(lower(p.credit_type)='cast' AND p.credit_order BETWEEN 0 AND 4) AS lead
FROM bridge_movie_person p JOIN _p02_movies m USING(movie_key)
WHERE p.person_key IS NOT NULL AND (lower(p.credit_type)='cast' OR
 (lower(p.credit_type)='crew' AND lower(p.job)='director'))
GROUP BY p.movie_key,p.person_key,role;

-- Totals across DISTINCT movie-person pairs let leave-one-film-out be calculated
-- without a quadratic self join. Target revenue is subtracted only if observed.
CREATE OR REPLACE TEMP TABLE _p02_person_revenue AS
SELECT p.person_key,p.role,sum(ln(1+f.revenue)) AS log_sum,count(*) AS films
FROM _p02_people p JOIN _p02_finance f USING(movie_key)
WHERE f.revenue>0 AND isfinite(f.revenue) GROUP BY p.person_key,p.role;

CREATE OR REPLACE TEMP TABLE _p02_power AS
WITH individual AS (
 SELECT p.*,r.films-CASE WHEN f.revenue>0 THEN 1 ELSE 0 END AS support,
 (r.log_sum-CASE WHEN f.revenue>0 THEN ln(1+f.revenue) ELSE 0 END)/
 nullif(r.films-CASE WHEN f.revenue>0 THEN 1 ELSE 0 END,0) AS power
 FROM _p02_people p LEFT JOIN _p02_person_revenue r USING(person_key,role)
 LEFT JOIN _p02_finance f USING(movie_key)
 WHERE p.lead OR p.role='director'
)
SELECT movie_key,avg(power) FILTER(WHERE role='cast') AS star_power_snapshot,
 avg(power) FILTER(WHERE role='director') AS director_power_snapshot,
 sum(coalesce(support,0)) FILTER(WHERE role='cast') AS star_power_support_film_person_count,
 sum(coalesce(support,0)) FILTER(WHERE role='director') AS director_power_support_film_person_count,
 count(power) FILTER(WHERE role='cast') AS star_power_supported_people,
 count(power) FILTER(WHERE role='director') AS director_power_supported_people
FROM individual GROUP BY movie_key;

-- A strictly earlier exact release is reconstructed event history, not proof
-- credits were observed at that time. Tied dates never count as earlier.
CREATE OR REPLACE TEMP TABLE _p02_prior_people AS
WITH person_dates AS (
 SELECT person_key,role,exact_date,count(*) AS films
 FROM _p02_people JOIN _p02_movies USING(movie_key) WHERE exact_date IS NOT NULL
 GROUP BY 1,2,3
), history AS (
 SELECT *,coalesce(sum(films) OVER(PARTITION BY person_key,role ORDER BY exact_date
 ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING),0) AS prior
 FROM person_dates
)
SELECT p.movie_key,avg(h.prior) FILTER(WHERE p.role='director') AS director_prior_film_count,
 avg(h.prior) FILTER(WHERE p.role='cast' AND p.lead) AS lead_cast_prior_film_count_mean
FROM _p02_people p JOIN _p02_movies m USING(movie_key)
JOIN history h ON p.person_key=h.person_key AND p.role=h.role AND m.exact_date=h.exact_date
GROUP BY p.movie_key;

CREATE OR REPLACE TEMP TABLE _p02_ratings AS
SELECT r.movie_key,count(r.rating) AS rating_count_snapshot,
 sum(r.rating) AS rating_sum,avg(r.rating) AS rating_mean_snapshot,
 stddev_samp(r.rating) AS rating_stddev_snapshot
FROM fact_movie_ratings r JOIN _p02_movies m USING(movie_key) GROUP BY r.movie_key;

-- Franchise source identities differ from mapped film IDs. Never collapse
-- different source films just because upstream reused a TMDB ID.
CREATE OR REPLACE TEMP TABLE _p02_franchise_source AS
SELECT franchise_name,p02_normalize_title(title_source) AS source_title,release_year,
 min(movie_rank_in_franchise) AS source_rank,max(worldwide_gross_usd) AS gross,
 count(DISTINCT worldwide_gross_usd) AS gross_values
FROM silver_franchise_movie
GROUP BY franchise_name,p02_normalize_title(title_source),release_year;

CREATE OR REPLACE TEMP TABLE _p02_franchise_members AS
WITH candidates AS (
 SELECT DISTINCT s.franchise_name,m.movie_key,p02_normalize_title(s.title_source) AS source_title,
 s.release_year
 FROM silver_franchise_movie s JOIN _p02_movies m ON s.tmdb_id=m.movie_key
 WHERE s.release_year=m.release_year AND p02_normalize_title(s.title_source) IS NOT NULL
 AND p02_normalize_title(s.title_source) IN(p02_normalize_title(m.title),p02_normalize_title(m.original_title))
), unique_candidates AS (
 SELECT franchise_name,movie_key FROM candidates GROUP BY 1,2 HAVING count(*)=1
)
SELECT * FROM unique_candidates;

CREATE OR REPLACE TEMP TABLE _p02_momentum AS
WITH ranked AS (
 SELECT *,row_number() OVER(PARTITION BY franchise_name ORDER BY release_year DESC,
 source_rank DESC NULLS LAST,source_title ASC) AS newest
 FROM _p02_franchise_source WHERE gross_values=1 AND gross>0 AND release_year IS NOT NULL
), grouped AS (
 SELECT franchise_name,count(*) AS support,
 avg(gross) FILTER(WHERE newest<=3) AS recent,
 avg(gross) FILTER(WHERE newest BETWEEN 4 AND 6) AS prior
 FROM ranked GROUP BY 1
)
SELECT franchise_name,support,CASE WHEN support>=6 AND prior>0 THEN (recent-prior)/prior END AS momentum
FROM grouped;

CREATE OR REPLACE TEMP TABLE _p02_franchise_agg AS
SELECT p.movie_key,count(DISTINCT p.franchise_name) AS franchise_membership_count,
 avg(CASE WHEN f.total_worldwide_gross_usd>0 THEN ln(1+f.total_worldwide_gross_usd) END) AS franchise_gross_snapshot_log1p,
 avg(m.momentum) AS franchise_momentum_snapshot,
 max(m.support) AS franchise_momentum_source_support
FROM _p02_franchise_members p LEFT JOIN silver_franchise f USING(franchise_name)
LEFT JOIN _p02_momentum m USING(franchise_name) GROUP BY p.movie_key;

CREATE OR REPLACE TEMP TABLE _p02_franchise_prior AS
SELECT target.movie_key,count(DISTINCT other.movie_key) FILTER(WHERE om.exact_date<tm.exact_date) AS franchise_prior_film_count
FROM _p02_franchise_members target JOIN _p02_movies tm ON target.movie_key=tm.movie_key
JOIN _p02_franchise_members other USING(franchise_name)
JOIN _p02_movies om ON other.movie_key=om.movie_key
WHERE tm.exact_date IS NOT NULL GROUP BY target.movie_key;

CREATE OR REPLACE TEMP TABLE _p02_oscars AS
SELECT tmdb_id AS movie_key,
 CASE WHEN count(DISTINCT (awards_count,nominations_count))=1
 AND max(awards_count) IS NOT NULL AND max(nominations_count) IS NOT NULL
 THEN max(awards_count)+0.25*max(nominations_count) END AS oscar_prestige_snapshot
FROM silver_wikipedia_benchmarks s JOIN _p02_movies m ON s.tmdb_id=m.movie_key
WHERE lower(s.benchmark_type)='oscars' AND s.tmdb_id IS NOT NULL
AND s.release_year=m.release_year AND p02_normalize_title(s.title_source) IS NOT NULL
AND p02_normalize_title(s.title_source) IN(p02_normalize_title(m.title),p02_normalize_title(m.original_title))
GROUP BY s.tmdb_id;

CREATE OR REPLACE TEMP TABLE _p02_feature_mart AS
WITH genres AS (
 SELECT b.movie_key,count(DISTINCT b.genre_key) AS genre_count,
 string_agg(DISTINCT g.genre_name,'|' ORDER BY g.genre_name) AS genre_signature
 FROM bridge_movie_genre b JOIN dim_genre g USING(genre_key) GROUP BY 1
), credits AS (
 SELECT movie_key,count(DISTINCT person_key) FILTER(WHERE role='cast') AS cast_count,
 count(DISTINCT person_key) FILTER(WHERE role='director') AS director_count,
 count(DISTINCT person_key) FILTER(WHERE lead) AS lead_cast_count FROM _p02_people GROUP BY 1
), languages AS (
 SELECT tmdb_id AS movie_key,count(DISTINCT language_code) AS spoken_language_count
 FROM silver_movie_language WHERE nullif(trim(language_code),'') IS NOT NULL GROUP BY 1
), countries AS (
 SELECT tmdb_id AS movie_key,count(DISTINCT country_code) AS production_country_count
 FROM silver_movie_country WHERE nullif(trim(country_code),'') IS NOT NULL GROUP BY 1
), global_rating AS (
 SELECT sum(rating_sum)/nullif(sum(rating_count_snapshot),0) AS mean FROM _p02_ratings
), dated AS (
 SELECT *,month(exact_date) AS exact_month,
 CASE WHEN exact_date IS NOT NULL THEN count(*) OVER(PARTITION BY year(exact_date),month(exact_date))-1 END AS competition_density_snapshot
 FROM _p02_movies
)
SELECT m.movie_key,m.title,m.catalog_source,m.date_precision,
 'snapshot' AS mode,NULL::DATE AS as_of_date,'UNVERIFIED_HISTORICAL_AVAILABILITY' AS availability_status,
 CASE WHEN m.catalog_source='movielens_archive' THEN 'INFERRED_EXCLUDED' ELSE 'OBSERVED_SNAPSHOT' END AS language_availability,
 (f.budget IS NOT NULL OR f.revenue IS NOT NULL) AS finance_covered,
 f.budget_source,f.revenue_source,c.movie_key IS NOT NULL AS credits_covered,
 g.movie_key IS NOT NULL AS genres_covered,fa.movie_key IS NOT NULL AS franchise_covered,
 (r.movie_key IS NOT NULL OR m.movielens_movie_id IS NOT NULL) AS ratings_covered,
 CASE WHEN f.budget>0 AND isfinite(f.budget) THEN ln(1+f.budget) END AS budget_log1p,
 CASE WHEN m.runtime>0 THEN m.runtime END AS runtime_minutes,m.release_year,
 m.exact_month AS release_month,sin(2*pi()*(m.exact_month-1)/12) AS release_month_sin,
 cos(2*pi()*(m.exact_month-1)/12) AS release_month_cos,
 CASE WHEN m.exact_month IS NOT NULL THEN m.exact_month IN(5,6,7,8) END AS is_summer_release,
 CASE WHEN m.catalog_source<>'movielens_archive' THEN nullif(m.original_language,'') END AS original_language,
 g.genre_count,g.genre_signature,c.cast_count,c.director_count,c.lead_cast_count,
 CASE WHEN m.catalog_source='tmdb_2026' THEN m.collection_id IS NOT NULL END AS has_collection,
 fa.franchise_membership_count,
 CASE WHEN r.movie_key IS NOT NULL OR m.movielens_movie_id IS NOT NULL THEN coalesce(r.rating_count_snapshot,0) END AS rating_count_snapshot,
 r.rating_mean_snapshot,r.rating_stddev_snapshot,
 CASE WHEN r.rating_count_snapshot>0 THEN (r.rating_sum+20*gr.mean)/(r.rating_count_snapshot+20) END AS rating_bayesian_snapshot,
 p.star_power_snapshot,p.director_power_snapshot,
 p.star_power_support_film_person_count,p.director_power_support_film_person_count,
 p.star_power_supported_people,p.director_power_supported_people,
 fa.franchise_gross_snapshot_log1p,fp.franchise_prior_film_count,
 l.spoken_language_count,co.production_country_count,
 pp.director_prior_film_count,pp.lead_cast_prior_film_count_mean,
 o.oscar_prestige_snapshot,m.competition_density_snapshot,
 CASE WHEN f.budget>0 AND isfinite(f.budget) AND m.runtime>0 THEN f.budget/m.runtime END AS budget_per_minute,
 fa.franchise_momentum_snapshot,fa.franchise_momentum_source_support
FROM dated m LEFT JOIN _p02_finance f USING(movie_key)
LEFT JOIN genres g USING(movie_key) LEFT JOIN credits c USING(movie_key)
LEFT JOIN _p02_ratings r USING(movie_key) LEFT JOIN _p02_power p USING(movie_key)
LEFT JOIN _p02_franchise_agg fa USING(movie_key) LEFT JOIN _p02_franchise_prior fp USING(movie_key)
LEFT JOIN languages l USING(movie_key) LEFT JOIN countries co USING(movie_key)
LEFT JOIN _p02_prior_people pp USING(movie_key) LEFT JOIN _p02_oscars o USING(movie_key)
CROSS JOIN global_rating gr;
