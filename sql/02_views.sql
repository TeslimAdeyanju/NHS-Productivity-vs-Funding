-- Trust-level published productivity estimates, retaining source vintage.
CREATE OR REPLACE VIEW vw_trust_productivity AS
SELECT
    f.release_id,
    r.publication_date,
    r.release_status,
    r.period_start,
    r.period_end,
    p.financial_year,
    p.ytd_month,
    p.ytd_month_number,
    f.estimate_status,
    t.ods_code,
    t.trust_name,
    t.trust_type,
    f.activity_growth,
    f.resource_growth,
    f.productivity_growth,
    f.implied_productivity_growth,
    f.productivity_formula_error,
    f.resource_growth_rank,
    f.resource_growth_group,
    f.notes
FROM fact_productivity_estimate AS f
JOIN dim_release AS r USING (release_id)
JOIN dim_trust AS t USING (ods_code)
JOIN dim_period AS p USING (period_key);
