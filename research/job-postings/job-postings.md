# Public Job Postings & Job Title Validation Corpora — Agent Research Log

- **Original Goal:** Identify open, public data sources of real-world job postings (ideally from the last 1–2 years, 2024–2026, not required to be real-time) providing a relatively large, diverse set of real-world job titles to validate the local **O*NET 31.0** database (`data/onet.db`) being built for the Climate Career Exploration Tool.
- **Date Searched:** 2026-12-03
- **Scope & Sources Checked:**
  - **Academic & ML Repositories:** Hugging Face Hub (`HeadcountLabs`, `edwarddgao`, `istrelov`, `NextGig-Rocks`, `loyoladatamining`, `abigailhaddad`, `TechWolf`, `lukebarousse`, `tabiya`, `chenshuangcufe`, `gpriday`, `jjzha`, `aida-ugent`), Kaggle (`asaniczka`, `arshkon`, `ravindrasinghrana`), Zenodo (`CMap`, `TalentCLEF 2025/2026`), Harvard Dataverse, GitHub (`elliottdehn/open-jobs`, `jneidel/job-titles`, `hiring-lab/job_postings_tracker`, `workforce-data-initiative`, `mpalinski/green-jobs-identification`, `nestauk/dap_prinz_green_jobs`, `bloudermilk/climatescape`).
  - **Government & Public Labor Agencies:** U.S. DOL OFLC (H-1B LCA, PERM, Prevailing Wage, H-2A, H-2B), USAJOBS (`HistoricJoa`, `AnnouncementText`, live Search API), U.S. Census Bureau (Alphabetical Index of Occupations), BLS (2018 SOC Direct Match Title File), National Labor Exchange (NLx) Research Hub & CareerOneStop, Data.gov / NYC Open Data (`kpav-sd4t`), Canada Open Government Portal (National Job Bank, StatCan NOC 2021), Sweden Arbetsförmedlingen (JobTech / Platsbanken), Norway NAV (`pam-stilling-feed`), France Travail (`Offres d'emploi`), EU Cedefop Skills-OVATE / Eurostat WIH OJA, EU EURES, ESCO v1.2/v1.2.1, UK ONS (SOC 2020 Coding Index, Adzuna Online Job Advert Estimates) & DWP Find a Job, Australia Jobs and Skills Australia (IVI / TNV), Germany Bundesagentur für Arbeit.
  - **Web Crawls, Public ATS Feeds & Open Job APIs:** Web Data Commons (`schema.org/JobPosting` Common Crawl subsets `2024-12`+), Common Crawl CC-Index / HF Storage Bucket, Greenhouse / Lever / Ashby public unauthenticated JSON board endpoints, Himalayas, The Muse, Arbeitnow, Remotive, Adzuna, Jooble, Techmap / JobDataAPI / TheirStack / JobDataPool, Wikidata Occupations (`P919` US SOC), Lightcast Open Skills & Titles.
  - **Climate & Green-Job Specific Corpora & Boards:** World Bank WPS10908 (`mpalinski/green-jobs-identification`), ESCO v1.2.1 Green Skills & Occupations + official ESCO–O*NET crosswalk, Urban Institute Clean Energy Job Quality (2024), archived O*NET 24.1 Green Economy files, DOE/BW Research USEER, E2 Clean Jobs America, Brookings Metro, IREC Clean Energy Career Maps, ILO Refined Green Dictionary (`10.54394/JKGV7887`), OECD Green & Brown Occupations (2023), Nesta PRINZ, `chenshuangcufe/Bert-greenjob`, LinkedIn Economic Graph / World Bank Data360, and climate job boards (Climatebase, Terra.do, ClimateTechList, Work on Climate, Green Jobs Network, Conservation Job Board).
- **Spreadsheet:** [`job-postings.xlsx`](job-postings.xlsx) — 4 tabs:
  - `Job Posting Datasets` (20 rows, Tiers 1–3)
  - `Title Benchmarks & Taxonomies` (12 rows)
  - `Climate & Green Validation` (9 rows)
  - `Excluded, Dead Ends & Traps` (17 rows)
- **Generated Scripts & Artifacts:** None committed to repo (workbook was generated from a session-local pure-Python OOXML script and verified directly in [`job-postings.xlsx`](job-postings.xlsx)).

---

## Summary of Findings

- **Best legally clean, massive 2026 private-sector posting corpora are Multi-ATS Parquet dumps on Hugging Face & GitHub:** [`HeadcountLabs/job-postings`](https://huggingface.co/datasets/HeadcountLabs/job-postings) (~4.87M deduplicated jobs / 8.4M–16M+ postings across Workday, iCIMS, Greenhouse, Lever, **ODbL 1.0**, late 2026), [`elliottdehn/open-jobs`](https://github.com/elliottdehn/open-jobs) (~3.1M live jobs across 36 ATS platforms, frozen Oct 2026, **CC0**), and [`edwarddgao/open-apply-jobs`](https://huggingface.co/datasets/edwarddgao/open-apply-jobs) (daily Hive-partitioned ~1M active jobs/day, **MIT** packaging). Column-pruning Parquet via DuckDB (`hf://`) lets you pull just `title` + `company` in minutes.
- **Best ground-truth SOC-labeled employer titles (for automated accuracy checks) come from U.S. DOL OFLC FY2025–FY2026 disclosure data:** ~900k–1M+ filings/yr across LCA (H-1B), PERM, Prevailing Wage (`ETA-9141`), H-2A, and H-2B — U.S. Public Domain, direct `.xlsx`/`.csv`, with every row pairing a real employer-reported `JOB_TITLE` with an official 6-digit `SOC_CODE` and `NAICS_CODE`.
- **Counterbalance tech/white-collar ATS bias with government & web-crawl sources:** Pair ATS dumps with **USAJOBS** (404k+ 2025–2026 postings via unauthenticated `HistoricJoa` API or 3.1M–3.28M Parquet mirrors on HF), **Canada National Job Bank** (monthly 2025–2026 CSVs with `Original Job Title` + `NOC21` + `NAICS`), and **Web Data Commons `schema.org/JobPosting`** (`2024-12` Common Crawl subset covering trades, hospitality, retail, and local SMBs).
- **Avoid circularity with O*NET `job_titles` (54,269 rows already in `data/onet.db`):** Use independent crosswalked title benchmarks — **U.S. Census Alphabetical Index of Occupations** (~31k–34.5k colloquial worker titles → SOC), **Zenodo `CMap` (2025)** (6.2M raw → ~109k standardized titles across 24 sectors, CC BY 4.0), and **`TechWolf/JobBERT-evaluation-dataset`** (~30.9k real English vacancy titles → ESCO URIs, MIT).
- **Climate-only bulk job posting dumps do not openly exist, so slice general open corpora + test against green inventories:** Dedicated climate job boards (Climatebase, Terra.do, ClimateTechList, Work on Climate) have no public APIs or bulk downloads. Validate the climate dimension via **World Bank WPS10908** (695 emerging green titles missing from legacy O*NET), **ESCO v1.2.1 green skills + O*NET crosswalk**, **Urban Institute (2024)** O*NET-SOC clean-energy data, **USAJOBS** filtered to EPA/DOE/NOAA/DOI/USDA, and filtered slices of `HeadcountLabs/job-postings` (or direct Greenhouse/Lever JSON feeds from climate companies).

---

## Decisions

- **2026-12-03 — Prioritize direct-ATS Parquet dumps & public-domain government filings over scraped job boards or rate-limited APIs:** Direct employer ATS datasets (`HeadcountLabs`, `open-jobs`, `open-apply-jobs`) and U.S./Canadian/Swedish public-sector dumps (`DOL OFLC`, `USAJOBS`, `Canada Job Bank`, `Sweden JobTech`) deliver millions of real 2025–2026 job titles with clean licenses (CC0, Public Domain, ODbL, OGL, MIT) and zero scraping friction, outperforming ToS-sensitive Kaggle LinkedIn scrapes and rate-limited live APIs (Jooble, Remotive, Adzuna).
- **2026-12-03 — Require a multi-source blend to prevent occupational/sector skew:** Every single corpus has a structural bias (LCA/PERM & Greenhouse/Lever skew tech/white-collar; USAJOBS is public-sector formal; WDC Common Crawl is SEO-noisy). Validation should combine at least one **SOC-labeled ground-truth set** (DOL OFLC), one **modern multi-ATS corpus** (HeadcountLabs or Open Jobs), one **broad non-tech/blue-collar set** (Canada Job Bank, Census Index, or WDC), and one **climate-specific set** (World Bank 695 titles + USAJOBS environmental/energy agencies).
- **2026-12-03 — Explicitly separate circular, synthetic, and false-positive datasets:** Logged synthetic Kaggle sets (`ravindrasinghrana/job-description-dataset`), O*NET-derived circular lists (`gpriday/job-titles`, O*NET `job_titles`), and misleadingly named datasets (`jjzha/green`) on Tab 4 (`Excluded, Dead Ends & Traps`) so they are never accidentally ingested into validation benchmarks.

---

## Detailed Findings

### 1. Tier 1 — Core Recommended Bulk Job-Posting Corpora (2025–2026)
Full structured metadata & direct links in [`job-postings.xlsx`](job-postings.xlsx) (`Job Posting Datasets`, Ranks 1–9).

1. **U.S. DOL OFLC Public Disclosure Data (`LCA`, `PERM`, `Prevailing Wage`, `H-2A`, `H-2B`)** — `https://www.dol.gov/agencies/eta/foreign-labor/performance`
   - **Volume & Recency:** ~900k–1M+ rows/FY across all programs (**FY2025** and full **FY2026** through Sept 30, 2026, annual release published Nov 2026): ~553,859 LCA applications, ~110,809 new / ~171,079 total PERM determinations, hundreds of thousands of Prevailing Wage (`ETA-9141`) determinations, plus tens of thousands of H-2A/H-2B filings (e.g., 17k–25k+ H-2B filings covering 230k+ positions).
   - **Format & License:** Free direct bulk `.xlsx` / `.csv` + PDF record layouts; U.S. Public Domain (`17 U.S.C. § 105`).
   - **Schema & Join to `data/onet.db`:** `JOB_TITLE`, `SOC_CODE`, `SOC_TITLE`, `EMPLOYER_NAME`, `NAICS_CODE`, worksite city/state, prevailing wage, case status (plus education/experience in PERM & PW). Joins directly on 6-digit `2018 SOC` (`substr(onet_soc_code, 1, 7)`) to `data/onet.db` for automated ground-truth precision/recall scoring.
   - **Bias Mitigation:** LCA/PERM skew tech, engineering, finance, and healthcare; unioning with `PW_Disclosure_Data`, `H-2A`, and `H-2B` expands into hospitality, landscaping, construction, food service, and agriculture.

2. **`HeadcountLabs/job-postings` (Hugging Face & GitHub)** — `https://huggingface.co/datasets/HeadcountLabs/job-postings` | `https://github.com/HeadcountLabs/job-postings`
   - **Companion Subsets:** `HeadcountLabs/healthcare-jobs`, `HeadcountLabs/tech-jobs`, `HeadcountLabs/remote-jobs` (~186k), `HeadcountLabs/pay-transparency-jobs` (~3.15M).
   - **Volume & Recency:** ~4.87M unique deduplicated jobs (`jobs` table) / ~5.72M board-level postings (`postings` table) across ~12,073 employers (overall corpus reported 8.4M–16M+ rows; late 2026 snapshots).
   - **Format & License:** Relational Apache Parquet (`jobs`, `postings`, `job_locations`, `companies`) on HF Hub; **ODbL 1.0** (normalized/derived fields under DbCL 1.0). Intentionally **omits full job description text** to stay lightweight and avoid publisher copyright issues.
   - **Schema & Usage:** `job_id`, `title`, `employer_name`, `work_arrangement`, `posted_at`, `currentness`, `pay_min`/`pay_max`/`pay_currency`/`pay_interval`, `employment_type`, `source_type`, `country`/`region`/`locality`/`zip`/`cbsa_code`, `posting_url`. Includes enterprise ATSs (**Workday, iCIMS, SmartRecruiters**) alongside Greenhouse/Lever — far broader than startup-only crawls. Queryable directly via DuckDB `hf://` with column pruning (titles + employers only).

3. **`elliottdehn/open-jobs` (GitHub)** — `https://github.com/elliottdehn/open-jobs`
   - **Volume & Recency:** ~3.1M live jobs across **36 ATS platforms** (~31 GB frozen archive `open-jobs-latest.tar`; daily crawlers retired **Oct 2026**, final snapshot preserved).
   - **Format & License:** Parquet (one file per ATS) + JSON manifests + community ATS company slug lists; **CC0 1.0 (Public Domain)**.
   - **Schema & Usage:** Job titles, full descriptions, LLM-extracted structured fields, and 1536-d embeddings. Cleanest possible license and single frozen snapshot (no multi-day temporal bloat); tradeoff is the 31 GB download size due to bundled embeddings/descriptions.

4. **`edwarddgao/open-apply-jobs` (Hugging Face)** — `https://huggingface.co/datasets/edwarddgao/open-apply-jobs`
   - **Volume & Recency:** 117.8M cumulative rows (~65 GB across daily partitions; ~1M active postings/day) from Greenhouse, Lever, Ashby, Workday, Rippling, Gem, and SmartRecruiters; refreshed daily through **2026**.
   - **Format & License:** Hive-partitioned Parquet (`date=YYYY-MM-DD/source={ats}`); **MIT** packaging (employer descriptions under fair use).
   - **Schema & Usage:** `title`, `source_slug`, `description_html`, `locations`, `employment_type`, `posted_at`, `updated_at`, compensation, `apply_url`. Ideal when you want a single clean 2026 day's partition (~1M jobs) **with full HTML descriptions** to validate task/skill extraction alongside titles.

5. **USAJOBS — Official Historic JOA API & Ready-Made HF Parquet Mirrors**
   - **Official Unauthenticated API:** `https://data.usajobs.gov/api/historicjoa` + `/api/historicjoa/announcementtext` + `/api/codelist/occupationalseries` (docs: `https://developer.usajobs.gov/`). **168,516** announcements in 2025 and **236,216** in 2026 (~404k+ in 2025–2026). No API key required for `historicjoa` (uses `continuationtoken` pagination). Public Domain / OPEN Government Data Act.
   - **HF Mirror 1 — `loyoladatamining/usajobs` & `usajobs_coded`:** `https://huggingface.co/datasets/loyoladatamining/usajobs` | `https://huggingface.co/datasets/loyoladatamining/usajobs_coded`. 3.1M+ postings (Jan 2017 – Mar 2026, monthly `YYYY_MM` Parquet splits, MIT/Public Domain). `usajobs_coded` joins on `usajobsControlNumber` and adds **JAAT NLP-assigned O*NET codes (`title_code` + `title_score`), O*NET tasks, ESCO skills, wages, WFH, and AI-requirement flags** *(caveat: NLP-assigned, not human-labeled)*.
   - **HF Mirror 2 — `abigailhaddad/usajobs-scraping`:** `https://huggingface.co/datasets/abigailhaddad/usajobs-scraping` (GitHub: `https://github.com/abigailhaddad/usajobs_historical`). ~3.28M postings (Sept 2013 – Sept 2026, daily updated monthly Parquet, MIT/Public Domain). 53 columns including official 4-digit OPM **`occupationalSeries`** (crosswalkable to SOC/O*NET via official OPM–SOC tables).
   - **Climate Value:** Filterable by **EPA, DOE, NOAA, DOI (NPS/USFWS/USGS), and USDA Forest Service** for public-sector climate, environmental science, hydrology, forestry, and grid/energy roles.

6. **Canada National Job Bank Open Dataset (ESDC)** — `https://open.canada.ca/data/dataset/ea639e28-c0fc-48bf-b5dd-b8899bd43072`
   - **Volume & Recency:** Tens of thousands of active postings per monthly release (~hundreds of thousands/yr, EN & FR), continuously published through **2025–2026**.
   - **Format & License:** Direct monthly CSV/TSV/JSON downloads (no login); **Open Government Licence – Canada**.
   - **Schema & Join:** `Job Title`, `Original Job Title`, `NOC21 Code` & `Name` (joins to O*NET via The Dais `noc2021_onet26.csv` crosswalk), `NAICS`, vacancy count, education, experience, wage, region. Broad non-tech private-sector economy balance (employer names omitted for privacy).

7. **Web Data Commons — Schema.org `JobPosting` Subset (Common Crawl)** — `https://webdatacommons.org/structureddata/` (`2024-12` confirmed; check portal for `2025-12`)
   - **Volume & Recency:** Full `2024-12` Schema.org corpus has 136.77B quads across 12.27M PLDs; the class-specific `schema:JobPosting` subset contains **millions of job postings** across tens of thousands of domains (~5–10+ GB compressed `.nq.gz` split by Pay-Level Domain, plus JSON Table Corpus).
   - **Format & License:** Direct HTTP download; Common Crawl ToS (extraction code Apache 2.0).
   - **Schema & Usage:** Stream triples with predicate `<http://schema.org/title>` / `<https://schema.org/title>` on `JobPosting` subjects, plus `hiringOrganization`, `jobLocation`, `baseSalary`, and `occupationalCategory` (occasionally populated with SOC/O*NET codes). Best source for SMB, local trades, hospitality, and staffing-agency titles outside ATSs; requires filtering English/US domains and stripping SEO spam (e.g., *"Hiring Now! CDL-A Driver - $1,500 Sign-On Bonus"*).

### 2. Tier 2 & Tier 3 — Lightweight, Domain-Specific, International & Fallback Sources
Full table on [`job-postings.xlsx`](job-postings.xlsx) (`Job Posting Datasets`, Ranks 10–20):
- **Instant Prototype Sample:** [`NextGig-Rocks/global-job-postings-multi-ats`](https://huggingface.co/datasets/NextGig-Rocks/global-job-postings-multi-ats) — **112,816 rows**, **39.8 MB** Parquet, **CC-BY-4.0**, 2025–2026. Best for rapid local script testing in seconds.
- **Large Tech/Startup Alternative:** [`istrelov/freehire-jobs`](https://huggingface.co/datasets/istrelov/freehire-jobs) (~4.7M–6.04M postings across ~168 ATSs, Aug 2026, pre-parsed `skills`, `seniority`, `category`, `work_mode`, `education_level`; HF license listed `unknown`, codebase MIT).
- **International Public-Domain / Open-Data Job Banks:**
  - **Sweden Arbetsförmedlingen JobTech (`Platsbanken`)** (`https://data.jobtechdev.se/annonser/historiska/`): 7M+ ads since 2016 in `.jsonl.zst` (**CC0 1.0**), annual + monthly + enriched (`/berikade/`) dumps + live `jobstream.api.jobtechdev.se`; filter to English subset for clean tech/corporate/energy titles mapped to SSYK/ISCO-08.
  - **Norway NAV `stilling-feed`** (`https://github.com/navikt/pam-stilling-feed`): Replaced retired `pam-public-feed` on May 1, 2025; live event stream mapped to ESCO & STYRK-08.
  - **France Travail `Offres d'emploi`** (`https://francetravail.io/`): Official free OAuth API mapped to ROME (live search, French-only).
- **Direct Public ATS JSON Endpoints (DIY Climate Company Slice):** Unauthenticated GET endpoints for **Greenhouse** (`https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true`), **Lever** (`https://api.lever.co/v0/postings/{clientname}?mode=json`), and **Ashby** (`https://api.ashbyhq.com/posting-api/job-board/{organizationName}?includeCompensation=true`). Pair with open slug lists (`elliottdehn/open-jobs`, `AkshatBhat/find-companies-using-ashby-job-boards`) or climate company directories.
- **Municipal Slice:** **Jobs NYC Postings (`kpav-sd4t`)** (`https://data.cityofnewyork.us/City-Government/Jobs-NYC-Postings/kpav-sd4t`, ~2.5k–2.7k weekly postings, CC0, Socrata CSV/JSON) — useful contrast between formal `civil_service_title` and colloquial `business_title`.
- **Scraped / Domain Fallbacks (Tier 3):**
  - [`asaniczka/1-3m-linkedin-jobs-and-skills-2024`](https://www.kaggle.com/datasets/asaniczka/1-3m-linkedin-jobs-and-skills-2024) (~1.3M LinkedIn 2024 postings + skills, Kaggle) & [`arshkon/linkedin-job-postings`](https://www.kaggle.com/datasets/arshkon/linkedin-job-postings) (124k relational LinkedIn 2023–2024 postings, Kaggle) — internal validation only due to LinkedIn scraping ToS.
  - [`lukebarousse/data_jobs`](https://huggingface.co/datasets/lukebarousse/data_jobs) (~785.7k 2023 data-domain postings, Apache-2.0, HF Parquet) — great targeted check for `15-2051.00` *Data Scientists* title variants.
  - **Free Live Niche APIs:** Himalayas (`https://himalayas.app/jobs/api`, 10k req/day w/ free key), The Muse (`https://www.themuse.com/developers/api/v2`, 500–3,600 req/hr), Arbeitnow (`https://www.arbeitnow.com/api/job-board-api`) — clean JSON, but slower and narrower than bulk Parquet.

### 3. Independent Title Benchmarks & Taxonomies (Non-Circular vs. O*NET `job_titles`)
Full table on [`job-postings.xlsx`](job-postings.xlsx) (`Title Benchmarks & Taxonomies`, 12 rows):
- **U.S. Census Alphabetical Index of Occupations** (`https://www.census.gov/programs-surveys/demo/guidance/industry-occupation.html`, Public Domain `.xlsx`) — ~31k–34.5k worker-reported colloquial titles mapped to Census codes → 2018 SOC.
- **CMap Career Map Database** (`https://doi.org/10.5281/zenodo.15260189`, 2025, **CC BY 4.0**) — 6.2M raw CV/profile titles standardized into ~109k unique titles across 24 industry sectors.
- **`TechWolf/JobBERT-evaluation-dataset`** (`https://huggingface.co/datasets/TechWolf/JobBERT-evaluation-dataset`, **MIT**) — ~30,900 real English vacancy titles mapped to ESCO URIs (crosswalkable to O*NET).
- **ESCO v1.2 / v1.2.1** (`https://esco.ec.europa.eu/en/use-esco/download`, **CC BY 4.0**) — 3,039 occupations + ~25k–30k English `altLabels` (v1.2 added AI-extracted labor-market synonyms); mirrored in developer-friendly CSV/Parquet by **Tabiya** (`https://github.com/tabiya-tech/tabiya-open-dataset`, `https://huggingface.co/tabiya`).
- **UK ONS SOC 2020 Vol. 2: The Coding Index** (~30,110 UK titles → UK SOC 2020 + ISCO-08, **OGL v3.0**), **BLS 2018 SOC Direct Match Title File** (`https://www.bls.gov/soc/2018/soc_2018_direct_match_title_file.xlsx`, ~6,500 unambiguous 1-to-1 SOC titles, Public Domain), **TalentCLEF 2025 & 2026** (`10.5281/zenodo.15038364`, `10.5281/zenodo.18715011`, **CC BY 4.0**), **StatCan NOC 2021 Elements**, **Wikidata Occupations** (`P919` US SOC, CC0), **`jneidel/job-titles`** (~70k JSON, no root LICENSE), and **Indeed Hiring Lab `sector-job-title-examples.csv`**.

### 4. Climate & Green-Job Validation Slice
Full table on [`job-postings.xlsx`](job-postings.xlsx) (`Climate & Green Validation`, 9 rows; complements [`../climate-datasets/climate-datasets.md`](../climate-datasets/climate-datasets.md) specifically for job-title validation):
- **Title Recall Stress-Test:** **World Bank WPS10908** ([`mpalinski/green-jobs-identification`](https://github.com/mpalinski/green-jobs-identification), Sept 2024) — **695 emerging green job titles** across 25 sectors specifically mined to uncover green titles absent from legacy O*NET.
- **Occupation & Skill Ground Truth:** **ESCO v1.2.1 Green Skills** (~629–636 green skills + `greenShareOcc.csv`) via official **ESCO–O*NET crosswalk** + **Urban Institute Clean Energy Job Quality (2024)** (native O*NET-SOC, ODC-BY) + **archived O*NET 24.1** (204 Green Occs + 1,386 Green Tasks) + **IREC Clean Energy Career Maps** (44 Solar + 55 Green Buildings roles).
- **Open Green-Tagging Tools for Slicing Raw 2026 ATS Corpora:** [`chenshuangcufe/Bert-greenjob`](https://huggingface.co/chenshuangcufe/Bert-greenjob) (Apache 2.0 BERT classifier), [`nestauk/dap_prinz_green_jobs`](https://github.com/nestauk/dap_prinz_green_jobs) (MIT/ODbL Python scoring pipeline), and **ILO Refined Green Dictionary** (472 terms across 9 environmental domains, `10.54394/JKGV7887`).

### 5. Recommended Starter Validation Stack (Balanced Coverage Without Tech Bias)
1. **Precision / Automated SOC Accuracy:** **DOL OFLC FY2026** (LCA + PERM + Prevailing Wage + H-2B) + **BLS 2018 SOC Direct Match Title File** + **`TechWolf/JobBERT-evaluation-dataset`** (via ESCO–O*NET crosswalk).
2. **Recall on Messy Modern Private-Sector Titles (2026):** Column-pruned **`HeadcountLabs/job-postings`** (or single day of `edwarddgao/open-apply-jobs` / frozen `elliottdehn/open-jobs`) + **Canada National Job Bank 2026 CSVs** + **U.S. Census Alphabetical Index** (blue-collar/colloquial coverage).
3. **Climate-Domain Recall Check:** **World Bank 695 Emerging Green Titles** + **USAJOBS** (EPA/DOE/NOAA/DOI/USDA) + filtered climate slice of `HeadcountLabs/job-postings` (or live Greenhouse/Lever JSON pulls for curated climate companies).

---

## Exclusions, Dead Ends & False Positives

Logged in full on Tab 4 (`Excluded, Dead Ends & Traps`, 17 rows) of [`job-postings.xlsx`](job-postings.xlsx):

- **Synthetic Kaggle datasets (DO NOT USE):** `ravindrasinghrana/job-description-dataset` (~1.6M rows) and multiple large "AI Jobs & Salaries" Kaggle uploads are synthetically generated, not real job postings.
- **Circular taxonomy compilations (DO NOT USE for holdout validation):** `gpriday/job-titles` (~65k on HF, compiled from O*NET v29.3 + ESCO + OSCA) and O*NET's own `job_titles` / `sample_of_reported_titles` (already inside `data/onet.db`).
- **`jjzha/green` on Hugging Face (FALSE POSITIVE):** Named after author Thomas *Green* (LREC 2022) for general UK job-ad skill NER — **not** environmental/climate jobs.
- **Dedicated Climate Job Boards (no open API or bulk export):** Climatebase, Terra.do, ClimateTechList, Work on Climate, Green Jobs Network, and Conservation Job Board do not expose public REST APIs, open RSS feeds, or bulk dumps.
- **National Labor Exchange (NLx) Research Hub & Legacy CareerOneStop Job APIs (governance-gated):** 155M+ US job ads (2010–2026), but microdata requires formal NLx Data Trust Governance Board approval (`nlxresearchhub@naswa.org`, generally limited to state LMI agencies and nonprofit/academic research). Legacy CareerOneStop Job Search APIs transitioned under NLx governance.
- **EU Cedefop Skills-OVATE / Eurostat WIH OJA & EU EURES (dashboard-only / gated):** Skills-OVATE provides public Tableau dashboards only (microdata requires Eurostat research-entity approval); EURES has no official bulk download or developer API for raw listings.
- **UK ONS Online Job Advert Estimates / DWP Find a Job / Adzuna (discontinued / commercial):** ONS discontinued its Adzuna-based estimates in late 2024; DWP *Find a Job* is operated commercially by Adzuna; Adzuna API offers only a 14-day trial for organizations/academics before paid licensing.
- **Australia Jobs and Skills Australia IVI / TNV & LinkedIn/World Bank Data360 (aggregates only):** Publish macro counts/indicators only — no raw job postings or job titles.
- **Lightcast Open Titles & Job Postings API (enterprise/gated):** Open Skills is browsable on web, but programmatic access to the 75k+ Titles Taxonomy or Job Postings API requires enterprise or approved developer credentials.
- **Workforce Data Initiative — Open Skills API (`api.dataatwork.org`) (DEAD):** Live endpoint has been unmaintained/down for years.
- **Commercial Vendors (paywalled):** Techmap, JobDataAPI, TheirStack, and JobDataPool only offer tiny evaluation samples for free.
- **Rate-Limited / Tiny / Non-English Sets:** **Jooble API** (100 req/day), **Remotive API** (2 req/min, small remote-tech subset), **`aida-ugent/JobHop`** (91.4% Dutch resumes), **`aida-ugent/Occupation_coding_datasets`** (only 100 real postings), **Germany BA Jobsuche** (no official public API), and **Harvard Dataverse** (mostly aggregate summaries or non-English replication packages).

---

## Gaps & Open Questions

- **Verify Web Data Commons `2025-12` release status:** Search confirmed the `2024-12` Schema.org `JobPosting` release (published Jan 2025); before downloading WDC, check `https://webdatacommons.org/structureddata/` to see if a `2025-12` or `2026-12` annual extraction is live.
- **Title cleaning & deduplication pipeline:** Multi-ATS dumps (`HeadcountLabs`, `open-apply-jobs`) and WDC include location suffixes, level tags, and SEO phrases (e.g., *"Senior Data Scientist (Remote - US)"*); define a lightweight normalization step before measuring exact/fuzzy match rates against `data/onet.db`'s `job_titles` and `occupation_data`.
- **Quantify baseline O*NET 31.0 coverage:** Prototype a quick DuckDB + Python validation script using `NextGig-Rocks` (39.8 MB) + **DOL OFLC FY2026** + **World Bank 695 green titles** to measure: (a) raw exact/fuzzy hit rate against O*NET 31.0 `job_titles`, (b) SOC accuracy on DOL OFLC ground truth, and (c) top unmatched 2026 job titles (general and climate-specific).
- **Cross-check `Climatescape` slug freshness:** As noted in [`../climate-datasets/climate-datasets.md`](../climate-datasets/climate-datasets.md), Climatescape's repo only holds frontend code tied to a private Airtable key — for DIY climate ATS polling, prefer verified active company lists (`yc-oss` climate JSON, `elliottdehn/open-jobs` slug manifests, SBIR/USAspending, and climate ETF holdings) instead of Climatescape's repo.
