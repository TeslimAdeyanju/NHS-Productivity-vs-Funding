-- MySQL 8+ schema for published NHS productivity growth estimates.
-- Source grain: publication vintage × provider × YTD comparison month.

CREATE TABLE IF NOT EXISTS dim_trust (
    ods_code       VARCHAR(10)  NOT NULL PRIMARY KEY,
    trust_name     VARCHAR(255) NOT NULL,
    trust_type     VARCHAR(100) NOT NULL,
    updated_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                   ON UPDATE CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS dim_period (
    period_key         CHAR(7)     NOT NULL PRIMARY KEY, -- YYYY-MM, YTD end month
    financial_year     CHAR(7)     NOT NULL,
    ytd_month          DATE        NOT NULL,
    ytd_month_number   TINYINT UNSIGNED NOT NULL,
    CONSTRAINT uq_period_year_month UNIQUE (financial_year, ytd_month_number),
    CONSTRAINT ck_ytd_month_number CHECK (ytd_month_number BETWEEN 1 AND 12)
);

CREATE TABLE IF NOT EXISTS dim_release (
    release_id        VARCHAR(80)  NOT NULL PRIMARY KEY,
    publication_date  DATE         NOT NULL,
    release_status    VARCHAR(40)  NOT NULL,
    period_start      DATE         NOT NULL,
    period_end        DATE         NOT NULL,
    source_file       VARCHAR(255) NOT NULL,
    source_sha256     CHAR(64)     NULL,
    publication_url   VARCHAR(500) NOT NULL,
    download_url      VARCHAR(1000) NOT NULL
);

CREATE TABLE IF NOT EXISTS fact_productivity_estimate (
    release_id                    VARCHAR(80)  NOT NULL,
    ods_code                      VARCHAR(10)  NOT NULL,
    period_key                    CHAR(7)      NOT NULL,
    estimate_status               VARCHAR(40)  NOT NULL,
    productivity_growth           DECIMAL(9,6) NULL,
    activity_growth               DECIMAL(9,6) NULL,
    resource_growth               DECIMAL(9,6) NULL,
    implied_productivity_growth   DECIMAL(9,6) NULL,
    productivity_formula_error    DECIMAL(9,6) NULL,
    resource_growth_rank          SMALLINT UNSIGNED NOT NULL,
    resource_growth_group         VARCHAR(40) NOT NULL,
    notes                         VARCHAR(1000) NULL,
    PRIMARY KEY (release_id, ods_code, period_key),
    CONSTRAINT fk_productivity_release FOREIGN KEY (release_id)
        REFERENCES dim_release (release_id),
    CONSTRAINT fk_productivity_trust FOREIGN KEY (ods_code)
        REFERENCES dim_trust (ods_code),
    CONSTRAINT fk_productivity_period FOREIGN KEY (period_key)
        REFERENCES dim_period (period_key)
);

CREATE INDEX ix_productivity_by_period ON fact_productivity_estimate (period_key, ods_code);
CREATE INDEX ix_productivity_by_release_status ON fact_productivity_estimate (release_id, estimate_status);
