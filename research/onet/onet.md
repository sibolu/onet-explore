# O*NET 31.0 Exploration — Agent Research Log

- **Original Goal:** Evaluate O*NET as the underlying occupation and skill database for the Climate Career Exploration Tool — audit the actual O*NET 31.0 schema, test role extraction on a technical benchmark role (`Data Scientists`, `15-2051.00`), and design a multi-layer occupation graph for discovering adjacent career paths and Stage 3 job-board search terms.
- **Date Searched:** 2026-12-03
- **Scope & Sources Checked:**
  - O*NET Resource Center download page (`https://www.onetcenter.org/database.html`) and O*NET 31.0 CSV flat-file archive (`https://www.onetcenter.org/dl_files/database/db_31_0_csv.zip`, 15.4 MB, 45 tables, 1,120,006 rows) loaded into local SQLite (`../../data/onet.db`, gitignored).
  - O*NET documentation on Content Model updates, O*NET-SOC 2019 taxonomy, O*NET Web Services API v2, `Related Occupations` tiers, and the O*NET 24.2 retirement of standalone Green Economy tables.
  - Empirical SQL/Python profiling and multi-layer subgraph experiments centered on `Data Scientists` (`15-2051.00`), plus targeted similarity checks against economics and climate-titled occupations (`19-3011.00`, `19-3011.01`, `19-2041.00`, `19-2041.01`, `19-2099.01`, etc.).
- **Spreadsheet:** None (core local O*NET database exploration; external climate datasets are tracked separately in [`../climate-datasets/climate-datasets-for-onet.xlsx`](../climate-datasets/climate-datasets-for-onet.xlsx) and curated near-term picks in [`../../prioritized_data.xlsx`](../../prioritized_data.xlsx)).
- **Generated Scripts & Artifacts:**
  - Notebooks: [`notebooks/01_explore_role.ipynb`](notebooks/01_explore_role.ipynb), [`notebooks/02_role_subgraph.ipynb`](notebooks/02_role_subgraph.ipynb)
  - Scripts: [`scripts/fetch_onet.py`](scripts/fetch_onet.py), [`scripts/inspect_role.py`](scripts/inspect_role.py), [`scripts/build_subgraph.py`](scripts/build_subgraph.py)
  - Role & subgraph outputs: [`explorations/data_scientists_15-2051.00.md`](explorations/data_scientists_15-2051.00.md), [`explorations/data_scientists_15-2051.00_subgraph.md`](explorations/data_scientists_15-2051.00_subgraph.md), [`explorations/data_scientists_15-2051.00_subgraph.html`](explorations/data_scientists_15-2051.00_subgraph.html), [`explorations/data_scientists_15-2051.00_subgraph.json`](explorations/data_scientists_15-2051.00_subgraph.json)
  - Local gitignored DB: `../../data/onet.db` (reproducible via `python3 research/onet/scripts/fetch_onet.py`)

---

## Summary of Findings

- **O*NET 31.0 is best traversed via a multi-layer IDF-weighted graph** combining Detailed Work Activities (`DWAs`), Intermediate Work Activities (`IWAs`), `Software Skills`, and curated `Related Occupations` — rather than the broad 35-skill vectors alone.
- **Exact DWA overlap has a severe cross-domain blind spot:** `Data Scientists` (`15-2051.00`) has **`0.000`** exact DWA overlap with `Economists`, `Environmental Economists`, `Environmental Scientists`, `Climate Change Policy Analysts`, and `Remote Sensing Scientists`; rolling up one level to **IWAs** and adding **IDF-weighted Software Skills** restores those bridges.
- **Software Skills (`31,821` rows) are much fresher than Tasks/DWAs**, but require **IDF weighting** (to suppress `Excel`/`Office` hub bias) and **activity gating** (`DWA + IWA > 0.05`) to eliminate teaching/sales/management false positives.
- **Alternate Job Titles (`job_titles`, `54,269` rows) are strong Stage 3 search vocabulary:** e.g., `Data Scientists` maps to 29 real-world titles (*Applied Scientist*, *Data Economist*, *Machine Learning Scientist*, *Quantitative Researcher*, etc.).
- **O*NET has no active climate/sector taxonomy:** Standalone Green Economy tables were discontinued starting in O*NET 24.2 (Feb 2020), so climate fields, sub-sectors, and companies must be joined from external sources.

---

## Decisions

- **2026-12-03 — Prioritize granular O*NET layers over coarse 35-skill vectors:** Focus exploration, matching, and traversal on **DWAs (2,087)**, **IWAs (332)**, **Task Statements (18,838)**, **Software Skills (31,821)**, **Job Titles (54,269)**, and **Related Occupations (18,460)** rather than relying on the 10 Essential + 25 Transferable Skills alone.
- **2026-12-03 — Full local SQLite dump over O*NET Web Services API:** Download the full O*NET 31.0 CSV archive (`db_31_0_csv.zip`) into gitignored `data/raw/` and load all 45 tables into an indexed SQLite database (`data/onet.db`) via [`scripts/fetch_onet.py`](scripts/fetch_onet.py). Keeps multi-hop graph traversal instant with zero rate limits or API keys.
- **2026-12-03 — Keep O*NET core ingestion cleanly separated from external crosswalks:** Do not mix archived O*NET 24.1 Green files or external NAICS/ESCO crosswalks into `data/onet.db` yet; treat O*NET 31.0 as a clean occupational backbone first.
- **2026-12-03 — Multi-layer subgraph scoring & noise filters:** Score candidate neighbors with IDF-weighted cosine similarity (`idf(x) = log(923 / df(x))`) using default weights `0.35 * DWA + 0.30 * IWA + 0.25 * Software + 0.10 * Curated`, paired with optional filters for **Activity Overlap (`DWA + IWA > 0.05`)** and **Job Zone proximity (`JZ >= 4`)**.

---

## Detailed Findings

### 1. O*NET 31.0 Actual Schema (Verified from `data/onet.db`)
- **Download source:** `https://www.onetcenter.org/dl_files/database/db_31_0_csv.zip` (15.4 MB ZIP → 45 CSV tables, 1,120,006 rows, 232.3 MB indexed SQLite DB).
- **Unit of observation:** 8-digit O*NET-SOC 2019 codes (aligned to 2018 SOC): **1,016** total occupations in `occupation_data`, **923** data-level occupations with full ratings in `job_zones`.
- **Key schema changes vs. older O*NET releases (~2015–2024):**
  - Classic `Skills` is split into **`essential_skills`** (10 skills, 18,200 rows), **`transferable_skills`** (25 skills, 45,500 rows), and **`software_skills`** (31,821 rows, formerly *Technology Skills*, with `workplace_example`, `hot_technology`, and `in_demand` flags).
  - Classic `Alternate Titles` is renamed **`job_titles`** (54,269 rows), alongside `sample_of_reported_titles` (8,189 rows).
  - Activity hierarchy is provided as clean denormalized tables: `task_statements` (18,838) → `tasks_to_dwas` (24,087, keyed on `dwa_element_id`) → `gwas_to_iwas_to_dwas` (2,087 DWAs → 332 IWAs → 41 GWAs) and `gwas_to_iwas` (332 rows).
  - **`job_zone_reference`** merges Job Zones 1 & 2 into `Job Zone 1-2: Very Little to Some Preparation Needed` (4 reference tiers coded `2, 3, 4, 5`).
  - **`specific_interest_areas`** (73,062 rows, `scale_id = 'OI'` for scores vs. `'DS'` for display rank) adds finer-grained interest domains beneath the 6 RIASEC `career_interest_types`.
  - **`education`** uses both `RL` and `RQ` scale IDs for required education percentages (joined to `education_categories` on `element_id`, `scale_id`, `category`).
  - **`related_occupations`** (18,460 rows = 923 × 20 neighbors) partitions curated neighbors into `Primary-Short` (`index` 1–5), `Primary-Long` (6–10), and `Supplemental` (11–20).
- **Core join keys indexed in `data/onet.db`:** `onet_soc_code`, `related_onet_soc_code`, `element_id`, `dwa_element_id`, `iwa_element_id`, `gwa_element_id`, `task_id`, `scale_id`, `workplace_example`, `job_title`.

### 2. Benchmark Role Extraction: `Data Scientists` (`15-2051.00`)
Full extraction in [`explorations/data_scientists_15-2051.00.md`](explorations/data_scientists_15-2051.00.md).

- **Overview:** Job Zone `4` (*Considerable Preparation Needed*); incumbent education distribution: Bachelor's `48.0%`, Master's `44.0%`, Associate's `4.0%`, Ph.D. `4.0%`.
- **Job Titles (`29` alternate titles, `0` sample reported titles):** Includes *Analytics Consultant*, *Applied Scientist*, *Data Analyst*, *Data Architect*, *Data Economist*, *Data Engineer*, *Machine Learning Engineer*, *Machine Learning Scientist*, *Quantitative Methodologist*, *Quantitative Researcher*, *Research Scientist*, *Statistical Consultant* — directly usable for Stage 3 job-board search queries.
- **Tasks (`16` total: `15` Core, `1` Supplemental + `1` Emerging) & DWAs (`16` unique across `13` IWAs and `8` GWAs):**
  - Heavily oriented toward classical statistics, modeling, visualization, sampling, and stakeholder communication.
  - **No explicit tasks** mention causal inference, experimentation / A/B testing, deep learning, LLMs, or MLOps.
  - Every Data Scientist DWA appears in only `5–20` occupations globally, so raw 1-hop DWA counts drop sharply after the top 5 neighbors (`Statisticians` 8, `Biostatisticians` 8, `Mathematicians` 6, `Operations Research Analysts` 6, `GIS Technologists` 6 → drops to 2–3).
- **Software Skills (`87` total: `55` Hot Technologies, `21` In-Demand):**
  - Captures modern stacks far better than tasks: `PyTorch` (4 occs), `TensorFlow` (5), `Snowflake` (6), `Apache Airflow` (6), `Google Looker` (6), `OpenAI ChatGPT` (6), `Scikit-learn` (2), `pandas` (2), `AWS SageMaker` (2), `PySpark` (2), `XGBoost` (1), `BigQuery` (1), `Kubeflow` (1), `Mlflow` (1), `Stata` (54), `GIS` (60), `R` (102), `Python` (132), `SQL` (151).

### 3. Multi-Layer Exploration Subgraph (`15-2051.00`)
Generated via [`scripts/build_subgraph.py`](scripts/build_subgraph.py) into [`explorations/data_scientists_15-2051.00_subgraph.md`](explorations/data_scientists_15-2051.00_subgraph.md), [`explorations/data_scientists_15-2051.00_subgraph.html`](explorations/data_scientists_15-2051.00_subgraph.html), and [`explorations/data_scientists_15-2051.00_subgraph.json`](explorations/data_scientists_15-2051.00_subgraph.json).

- **Graph structure:** `47` nodes (`1` seed + `20` O*NET curated + `26` graph-discovered), `46` ego edges, and `179` peer-to-peer edges (thresholded at `composite >= 0.22` or curated `>= 0.7`) to expose natural occupational clusters (Stats/Quant, Data/Software Engineering, Geospatial/Earth Science, Ops/Risk/Strategy).
- **Cross-domain similarity findings (targeted check against economics & climate roles):**
  - `19-3011.01` *Environmental Economists*: `DWA = 0.000`, `IWA = 0.197`, `SW = 0.072`
  - `19-3011.00` *Economists*: `DWA = 0.000`, `IWA = 0.161`, `SW = 0.082`
  - `19-2041.00` *Environmental Scientists & Specialists*: `DWA = 0.000`, `IWA = 0.171`, `SW = 0.020`
  - `19-2041.01` *Climate Change Policy Analysts*: `DWA = 0.000`, `IWA = 0.088`, `SW = 0.056`
  - `19-2099.01` *Remote Sensing Scientists & Technologists*: `DWA = 0.000`, `IWA = 0.095`, `SW = 0.213`
  - `17-2199.11` *Solar Energy Systems Engineers*: `DWA = 0.000`, `IWA = 0.149`, `SW = 0.037`
  - `17-2199.03` *Energy Engineers, Except Wind and Solar*: `DWA = 0.000`, `IWA = 0.146`, `SW = 0.012`
- **Climate-relevant adjacent roles surfaced beyond O*NET's 20 curated neighbors:**
  - *Atmospheric & Space Scientists* (`19-2021.00`, `IWA = 0.280`), *Transportation Planners* (`19-3099.01`, `IWA = 0.300`), *Actuaries* (`15-2011.00`, `DWA = 0.106`, `IWA = 0.194`), *Financial Risk Specialists* (`13-2054.00`, `DWA = 0.103`, `IWA = 0.197`, shares `PyTorch`/`TensorFlow`), *Logisticians* (`13-1081.00`, `DWA = 0.117`, `IWA = 0.248`), and *Materials Scientists* (`19-2032.00`, `IWA = 0.264`).
  - Among curated links, *Geographic Information Systems Technologists & Technicians* (`15-1299.02`) rises from Supplemental `#16` to **`#5` overall** under multi-layer scoring.

---

## Exclusions, Dead Ends & False Positives

- **O*NET Web Services API v2 (deferred/excluded for graph work):** Clean OpenAPI JSON, but unnecessary overhead and rate limits compared to downloading the entire 15.4 MB CSV release locally.
- **O*NET Standalone Green Economy Files (retired in active releases):** *Green Occupations*, *Green Task Statements*, *Green DWA Reference*, and *Tasks to Green DWAs* were removed starting in **O*NET 24.2 (Feb 2020)**. Only available as static archives in **O*NET 24.1** on 2010 SOC codes (requiring a 2010→2019 SOC crosswalk if used later).
- **Physical `Tools Used` table (absent in O*NET 31.0):** No longer shipped in the 31.0 CSV bundle; only `software_skills` remains.
- **Broad 35-skill vectors (`essential_skills` + `transferable_skills`) as sole matching layer:** Too coarse to separate distinct modern roles or sub-specializations (e.g., ML engineering vs. causal inference, or videography vs. web design).
- **Unweighted Software Skills overlap:** Severely distorted by ubiquitous office software (`Microsoft Excel` = 859 occs, `Microsoft Office` = 817, `PowerPoint` = 629, `Microsoft Access` = 372). Always use IDF weighting.
- **UNSPSC category labels (`element_name`) in `software_skills`:** Misleading/noisy — `PyTorch`, `NumPy`, and `pandas` are filed under *"Data base user interface and query software"*, `Keras` under *"Operating system software"*, and `Apache MXNet` under *"Industrial control software"*. Always join/match on `workplace_example`, not `element_name`.
- **Exact-DWA-only graph traversal:** Fails across domain boundaries because O*NET creates separate DWAs for semantically near-identical analytical tasks across fields (yielding `0.000` between `Data Scientists` and `Economists` / `Environmental Economists`).
- **Software-only neighbor false positives:** Roles that *teach*, *sell*, or *manage* software rather than execute analytical work (e.g., *Career/Technical Education Teachers, Middle School* `25-2023.00`, `SW = 0.270`, `DWA + IWA = 0.014`; *Architectural & Engineering Managers* `11-9041.00`, `SW = 0.220`, `DWA + IWA = 0.000`; *Sales Engineers* `41-9031.00`, `SW = 0.190`). **Mitigation:** Require `DWA + IWA > 0.05`.
- **Coarse-IWA neighbor false positives:** *CNC Tool Programmers* (`51-9162.00`, `JZ 2`, `IWA = 0.310`) and *Prepress Technicians* (`51-5111.00`, `JZ 3`, `IWA = 0.275`) connect solely because O*NET merges *"Write computer programming code"* and *"Program CNC machines"* into one IWA (`Program computer systems or production equipment`). **Mitigation:** Filter by Job Zone proximity (`JZ >= 4`) or require DWA/Software confirmation.

---

## Gaps & Open Questions

- **Gap — External climate sector/field taxonomy required:** O*NET is strictly an occupation ontology and cannot tell a career switcher which climate sub-sectors (grid optimization, carbon MRV, industrial heat, climate finance, etc.) hire their function. External datasets and crosswalks are tracked in [`../climate-datasets/climate-datasets-for-onet.xlsx`](../climate-datasets/climate-datasets-for-onet.xlsx) and [`../../prioritized_data.xlsx`](../../prioritized_data.xlsx).
- **Open — Non-technical role generalization:** Run [`scripts/inspect_role.py`](scripts/inspect_role.py) and [`scripts/build_subgraph.py`](scripts/build_subgraph.py) on non-technical PRD test cases (e.g., videographer, web designer) to test whether the `DWA + IWA + IDF-Software + Curated` weights and `DWA+IWA > 0.05` / Job Zone filters hold up when `software_skills` is sparser or less discriminative.
- **Open — Fixing the DWA cross-domain blind spot:** Evaluate whether 2-hop traversal (e.g., `Data Scientists` → `Statisticians`/`GIS` → `Environmental Economists`/`Remote Sensing Scientists`) or LLM/semantic matching over `Task Statements` + `DWAs` outperforms raw IWA rollup without introducing coarse-IWA noise.
