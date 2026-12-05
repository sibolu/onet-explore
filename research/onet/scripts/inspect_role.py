#!/usr/bin/env python3
"""Extract a full O*NET 31.0 profile and 1-hop graph neighborhood for an occupation.

Usage:
    python3 research/onet/scripts/inspect_role.py 15-2051.00
    python3 research/onet/scripts/inspect_role.py "Data Scientists" --out research/onet/explorations/data_scientists.md
    python3 research/onet/scripts/inspect_role.py "Data Scientists" --json data/data_scientists.json
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from collections import defaultdict
from pathlib import Path

TOPIC_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = Path(__file__).resolve().parents[3]
DB_PATH = REPO_ROOT / "data" / "onet.db"


def resolve_occupation(conn: sqlite3.Connection, query: str) -> sqlite3.Row:
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        "SELECT onet_soc_code, title, description FROM occupation_data WHERE onet_soc_code = ?",
        (query.strip(),),
    ).fetchone()
    if row:
        return row

    rows = conn.execute(
        "SELECT onet_soc_code, title, description FROM occupation_data WHERE lower(title) = lower(?)",
        (query.strip(),),
    ).fetchall()
    if len(rows) == 1:
        return rows[0]

    rows = conn.execute(
        "SELECT onet_soc_code, title, description FROM occupation_data WHERE lower(title) LIKE lower(?) ORDER BY onet_soc_code",
        (f"%{query.strip()}%",),
    ).fetchall()
    if len(rows) == 1:
        return rows[0]
    if not rows:
        raise SystemExit(f"No occupation matched '{query}'.")
    options = "\n".join(f"  {r['onet_soc_code']}  {r['title']}" for r in rows[:20])
    raise SystemExit(f"Multiple occupations matched '{query}'. Pick one:\n{options}")


def extract_profile(conn: sqlite3.Connection, code: str) -> dict:
    conn.row_factory = sqlite3.Row
    occ = dict(
        conn.execute(
            "SELECT onet_soc_code, title, description FROM occupation_data WHERE onet_soc_code = ?",
            (code,),
        ).fetchone()
    )

    # Job zone
    jz = conn.execute(
        """
        SELECT jz.job_zone, jzr.name, jzr.education, jzr.experience, jzr.job_training, jzr.svp_range
        FROM job_zones jz
        LEFT JOIN job_zone_reference jzr ON jz.job_zone = jzr.job_zone
        WHERE jz.onet_soc_code = ?
        """,
        (code,),
    ).fetchone()
    occ["job_zone"] = dict(jz) if jz else None

    # Education distribution
    edu_rows = conn.execute(
        """
        SELECT ec.category_description, e.data_value AS pct
        FROM education e
        JOIN education_categories ec
          ON e.element_id = ec.element_id AND e.scale_id = ec.scale_id AND e.category = ec.category
        WHERE e.onet_soc_code = ? AND e.scale_id IN ('RL', 'RQ') AND e.data_value > 0
        ORDER BY e.data_value DESC
        """,
        (code,),
    ).fetchall()
    occ["education_distribution"] = [dict(r) for r in edu_rows]

    # Reported titles & alternate job titles
    reported_titles = [
        dict(r)
        for r in conn.execute(
            """
            SELECT reported_job_title, shown_in_my_next_move
            FROM sample_of_reported_titles
            WHERE onet_soc_code = ?
            ORDER BY shown_in_my_next_move DESC, reported_job_title
            """,
            (code,),
        ).fetchall()
    ]
    job_titles = [
        dict(r)
        for r in conn.execute(
            """
            SELECT job_title, short_title, source_s
            FROM job_titles
            WHERE onet_soc_code = ?
            ORDER BY job_title
            """,
            (code,),
        ).fetchall()
    ]

    # Tasks with IM / RT ratings and linked DWAs
    task_rows = conn.execute(
        """
        SELECT
            ts.task_id,
            ts.task,
            ts.task_type,
            ts.incumbents_responding,
            MAX(CASE WHEN tr.scale_id = 'IM' THEN tr.data_value END) AS importance,
            MAX(CASE WHEN tr.scale_id = 'RT' THEN tr.data_value END) AS relevance
        FROM task_statements ts
        LEFT JOIN task_ratings tr
          ON ts.onet_soc_code = tr.onet_soc_code AND ts.task_id = tr.task_id
        WHERE ts.onet_soc_code = ?
        GROUP BY ts.task_id, ts.task, ts.task_type, ts.incumbents_responding
        ORDER BY
            CASE ts.task_type WHEN 'Core' THEN 0 ELSE 1 END,
            importance DESC NULLS LAST,
            ts.task_id
        """,
        (code,),
    ).fetchall()

    task_dwa_map: dict[str, list[dict]] = defaultdict(list)
    for r in conn.execute(
        """
        SELECT task_id, dwa_element_id, dwa_element_name
        FROM tasks_to_dwas
        WHERE onet_soc_code = ?
        ORDER BY task_id, dwa_element_id
        """,
        (code,),
    ).fetchall():
        task_dwa_map[r["task_id"]].append(
            {"dwa_element_id": r["dwa_element_id"], "dwa_element_name": r["dwa_element_name"]}
        )

    tasks = []
    for r in task_rows:
        d = dict(r)
        d["dwas"] = task_dwa_map.get(r["task_id"], [])
        tasks.append(d)

    emerging_tasks = [
        dict(r)
        for r in conn.execute(
            """
            SELECT task, category, original_task, date
            FROM emerging_tasks
            WHERE onet_soc_code = ?
            ORDER BY category, task
            """,
            (code,),
        ).fetchall()
    ]

    # DWAs -> IWAs -> GWAs + global occupation degree for each DWA
    dwa_rows = conn.execute(
        """
        WITH role_dwas AS (
            SELECT DISTINCT dwa_element_id
            FROM tasks_to_dwas
            WHERE onet_soc_code = ?
        ),
        dwa_occ_counts AS (
            SELECT dwa_element_id, COUNT(DISTINCT onet_soc_code) AS occ_count
            FROM tasks_to_dwas
            GROUP BY dwa_element_id
        )
        SELECT
            h.dwa_element_id,
            h.dwa_element_name,
            h.iwa_element_id,
            h.iwa_element_name,
            h.gwa_element_id,
            h.gwa_element_name,
            COALESCE(c.occ_count, 0) AS total_occupations_with_dwa
        FROM role_dwas rd
        JOIN gwas_to_iwas_to_dwas h ON rd.dwa_element_id = h.dwa_element_id
        LEFT JOIN dwa_occ_counts c ON rd.dwa_element_id = c.dwa_element_id
        ORDER BY total_occupations_with_dwa ASC, h.gwa_element_name, h.dwa_element_name
        """,
        (code,),
    ).fetchall()
    dwas = [dict(r) for r in dwa_rows]

    # Software skills + how many occupations share each software example
    sw_rows = conn.execute(
        """
        WITH sw_counts AS (
            SELECT workplace_example, COUNT(DISTINCT onet_soc_code) AS occ_count
            FROM software_skills
            GROUP BY workplace_example
        )
        SELECT
            s.workplace_example,
            s.element_id,
            s.element_name,
            s.hot_technology,
            s.in_demand,
            COALESCE(c.occ_count, 0) AS total_occupations_with_software
        FROM software_skills s
        LEFT JOIN sw_counts c ON s.workplace_example = c.workplace_example
        WHERE s.onet_soc_code = ?
        ORDER BY
            CASE WHEN s.hot_technology = 'Y' THEN 0 ELSE 1 END,
            CASE WHEN s.in_demand = 'Y' THEN 0 ELSE 1 END,
            s.element_name,
            s.workplace_example
        """,
        (code,),
    ).fetchall()
    software_skills = [dict(r) for r in sw_rows]

    # Curated Related Occupations
    related_rows = conn.execute(
        """
        SELECT
            ro.related_onet_soc_code,
            ro.related_title,
            ro.relatedness_tier,
            ro."index" AS rank_idx,
            jz.job_zone
        FROM related_occupations ro
        LEFT JOIN job_zones jz ON ro.related_onet_soc_code = jz.onet_soc_code
        WHERE ro.onet_soc_code = ?
        ORDER BY ro."index"
        """,
        (code,),
    ).fetchall()
    related_occupations = [dict(r) for r in related_rows]
    curated_map = {
        r["related_onet_soc_code"]: f"{r['relatedness_tier']} (#{r['rank_idx']})"
        for r in related_occupations
    }

    # 1-hop neighbors via shared DWAs
    dwa_neighbors = [
        dict(r)
        for r in conn.execute(
            """
            WITH target_dwas AS (
                SELECT DISTINCT dwa_element_id
                FROM tasks_to_dwas
                WHERE onet_soc_code = ?
            ),
            occ_dwa_totals AS (
                SELECT onet_soc_code, COUNT(DISTINCT dwa_element_id) AS total_dwas
                FROM tasks_to_dwas
                GROUP BY onet_soc_code
            ),
            shared AS (
                SELECT
                    t.onet_soc_code,
                    t.title,
                    COUNT(DISTINCT t.dwa_element_id) AS shared_dwas,
                    GROUP_CONCAT(DISTINCT t.dwa_element_name) AS shared_dwa_names
                FROM tasks_to_dwas t
                JOIN target_dwas td ON t.dwa_element_id = td.dwa_element_id
                WHERE t.onet_soc_code != ?
                GROUP BY t.onet_soc_code, t.title
            )
            SELECT
                s.onet_soc_code,
                s.title,
                jz.job_zone,
                s.shared_dwas,
                ot.total_dwas AS neighbor_total_dwas,
                ROUND(
                    1.0 * s.shared_dwas / ((SELECT COUNT(*) FROM target_dwas) + ot.total_dwas - s.shared_dwas),
                    3
                ) AS jaccard,
                s.shared_dwa_names
            FROM shared s
            JOIN occ_dwa_totals ot ON s.onet_soc_code = ot.onet_soc_code
            LEFT JOIN job_zones jz ON s.onet_soc_code = jz.onet_soc_code
            ORDER BY s.shared_dwas DESC, jaccard DESC
            LIMIT 25
            """,
            (code, code),
        ).fetchall()
    ]
    for n in dwa_neighbors:
        n["in_curated_related"] = curated_map.get(n["onet_soc_code"], "")

    # 1-hop neighbors via shared Software Skills
    sw_neighbors = [
        dict(r)
        for r in conn.execute(
            """
            WITH target_sw AS (
                SELECT DISTINCT workplace_example
                FROM software_skills
                WHERE onet_soc_code = ?
            ),
            occ_sw_totals AS (
                SELECT onet_soc_code, COUNT(DISTINCT workplace_example) AS total_sw
                FROM software_skills
                GROUP BY onet_soc_code
            ),
            shared AS (
                SELECT
                    s.onet_soc_code,
                    s.title,
                    COUNT(DISTINCT s.workplace_example) AS shared_sw
                FROM software_skills s
                JOIN target_sw ts ON s.workplace_example = ts.workplace_example
                WHERE s.onet_soc_code != ?
                GROUP BY s.onet_soc_code, s.title
            )
            SELECT
                s.onet_soc_code,
                s.title,
                jz.job_zone,
                s.shared_sw,
                ot.total_sw AS neighbor_total_sw,
                ROUND(
                    1.0 * s.shared_sw / ((SELECT COUNT(*) FROM target_sw) + ot.total_sw - s.shared_sw),
                    3
                ) AS jaccard
            FROM shared s
            JOIN occ_sw_totals ot ON s.onet_soc_code = ot.onet_soc_code
            LEFT JOIN job_zones jz ON s.onet_soc_code = jz.onet_soc_code
            ORDER BY s.shared_sw DESC, jaccard DESC
            LIMIT 25
            """,
            (code, code),
        ).fetchall()
    ]
    for n in sw_neighbors:
        n["in_curated_related"] = curated_map.get(n["onet_soc_code"], "")

    # Top scored Content Model tables (IM + LV)
    def top_rated(table: str, limit: int = 10) -> list[dict]:
        rows = conn.execute(
            f"""
            SELECT
                element_id,
                element_name,
                MAX(CASE WHEN scale_id = 'IM' THEN data_value END) AS importance,
                MAX(CASE WHEN scale_id = 'LV' THEN data_value END) AS level
            FROM "{table}"
            WHERE onet_soc_code = ?
            GROUP BY element_id, element_name
            ORDER BY importance DESC NULLS LAST, level DESC NULLS LAST
            LIMIT ?
            """,
            (code, limit),
        ).fetchall()
        return [dict(r) for r in rows]

    # Top specific interest areas & career interest types
    interests = [
        dict(r)
        for r in conn.execute(
            """
            SELECT element_id, element_name, scale_id, data_value
            FROM career_interest_types
            WHERE onet_soc_code = ? AND scale_id = 'OI'
            ORDER BY data_value DESC
            """,
            (code,),
        ).fetchall()
    ]
    specific_interests = [
        dict(r)
        for r in conn.execute(
            """
            SELECT element_id, element_name, data_value
            FROM specific_interest_areas
            WHERE onet_soc_code = ? AND scale_id = 'OI'
            ORDER BY data_value DESC
            LIMIT 10
            """,
            (code,),
        ).fetchall()
    ]

    return {
        "occupation": occ,
        "reported_titles": reported_titles,
        "job_titles": job_titles,
        "tasks": tasks,
        "emerging_tasks": emerging_tasks,
        "dwas": dwas,
        "software_skills": software_skills,
        "related_occupations": related_occupations,
        "dwa_neighbors": dwa_neighbors,
        "software_neighbors": sw_neighbors,
        "top_knowledge": top_rated("knowledge", 10),
        "top_essential_skills": top_rated("essential_skills", 10),
        "top_transferable_skills": top_rated("transferable_skills", 10),
        "top_work_activities": top_rated("work_activities", 10),
        "career_interest_types": interests,
        "top_specific_interest_areas": specific_interests,
    }


def render_markdown(data: dict) -> str:
    occ = data["occupation"]
    lines: list[str] = []
    lines.append(f"# O*NET 31.0 Profile: {occ['title']} (`{occ['onet_soc_code']}`)")
    lines.append("")
    lines.append(f"> {occ['description']}")
    lines.append("")

    # Summary counts
    hot_sw = [s for s in data["software_skills"] if s["hot_technology"] == "Y"]
    indemand_sw = [s for s in data["software_skills"] if s["in_demand"] == "Y"]
    core_tasks = [t for t in data["tasks"] if t["task_type"] == "Core"]
    supp_tasks = [t for t in data["tasks"] if t["task_type"] != "Core"]
    lines.append("## Summary Counts")
    lines.append(
        f"- **Job Zone:** {occ['job_zone']['job_zone']} — {occ['job_zone']['name']}"
        if occ["job_zone"]
        else "- **Job Zone:** N/A"
    )
    lines.append(
        f"- **Tasks:** {len(data['tasks'])} total ({len(core_tasks)} Core, {len(supp_tasks)} Supplemental), "
        f"{len(data['emerging_tasks'])} Emerging"
    )
    lines.append(
        f"- **DWAs:** {len(data['dwas'])} unique DWAs across "
        f"{len({d['iwa_element_id'] for d in data['dwas']})} IWAs and "
        f"{len({d['gwa_element_id'] for d in data['dwas']})} GWAs"
    )
    lines.append(
        f"- **Software Skills:** {len(data['software_skills'])} total "
        f"({len(hot_sw)} Hot Technologies, {len(indemand_sw)} In-Demand)"
    )
    lines.append(
        f"- **Titles:** {len(data['reported_titles'])} Sample Reported Titles, "
        f"{len(data['job_titles'])} Alternate Job Titles"
    )
    lines.append(f"- **Curated Related Occupations:** {len(data['related_occupations'])}")
    lines.append("")

    if occ["education_distribution"]:
        lines.append("### Education Distribution (Incumbent Survey)")
        for e in occ["education_distribution"]:
            lines.append(f"- {e['category_description']}: **{e['pct']:.1f}%**")
        lines.append("")

    # Titles
    lines.append("## Job Titles (Search Vocabulary)")
    if data["reported_titles"]:
        lines.append(
            "**Sample of Reported Titles:** "
            + ", ".join(r["reported_job_title"] for r in data["reported_titles"])
        )
        lines.append("")
    if data["job_titles"]:
        lines.append(f"**Alternate Job Titles ({len(data['job_titles'])}):**")
        lines.append(", ".join(r["job_title"] for r in data["job_titles"]))
        lines.append("")

    # Tasks
    lines.append(f"## Task Statements ({len(data['tasks'])})")
    lines.append("| # | Type | IM | RT | Task | Linked DWAs |")
    lines.append("|---|---|---:|---:|---|---|")
    for idx, t in enumerate(data["tasks"], 1):
        im = f"{t['importance']:.2f}" if t["importance"] is not None else "-"
        rt = f"{t['relevance']:.1f}" if t["relevance"] is not None else "-"
        dwa_str = "; ".join(d["dwa_element_name"] for d in t["dwas"]) or "-"
        task_text = t["task"].replace("|", "\\|")
        dwa_str = dwa_str.replace("|", "\\|")
        lines.append(f"| {idx} | {t['task_type'] or '-'} | {im} | {rt} | {task_text} | {dwa_str} |")
    lines.append("")

    if data["emerging_tasks"]:
        lines.append(f"### Emerging Tasks ({len(data['emerging_tasks'])})")
        for et in data["emerging_tasks"]:
            lines.append(f"- **[{et['category']}]** {et['task']}")
        lines.append("")

    # DWAs -> IWAs -> GWAs
    lines.append(f"## Detailed Work Activities (DWAs) — Sorted by Specificity ({len(data['dwas'])})")
    lines.append(
        "*`Total Occs` = how many O*NET occupations share this DWA (lower = more distinctive to this role; higher = broader bridge across occupations).*"
    )
    lines.append("")
    lines.append("| Total Occs | DWA | IWA | GWA |")
    lines.append("|---:|---|---|---|")
    for d in data["dwas"]:
        lines.append(
            f"| {d['total_occupations_with_dwa']} | {d['dwa_element_name']} | "
            f"{d['iwa_element_name']} | {d['gwa_element_name']} |"
        )
    lines.append("")

    # Software Skills
    lines.append(f"## Software Skills ({len(data['software_skills'])})")
    by_cat: dict[str, list[dict]] = defaultdict(list)
    for s in data["software_skills"]:
        by_cat[s["element_name"]].append(s)
    for cat in sorted(by_cat):
        items = []
        for s in by_cat[cat]:
            tags = []
            if s["hot_technology"] == "Y":
                tags.append("HOT")
            if s["in_demand"] == "Y":
                tags.append("IN-DEMAND")
            tag_str = f" `[{', '.join(tags)}]`" if tags else ""
            items.append(f"{s['workplace_example']}{tag_str} ({s['total_occupations_with_software']} occs)")
        lines.append(f"- **{cat}:** " + "; ".join(items))
    lines.append("")

    # Curated Related Occupations
    lines.append(f"## O*NET Curated Related Occupations ({len(data['related_occupations'])})")
    lines.append("| Rank | Tier | Code | Occupation | Job Zone |")
    lines.append("|---:|---|---|---|---:|")
    for r in data["related_occupations"]:
        lines.append(
            f"| {r['rank_idx']} | {r['relatedness_tier']} | `{r['related_onet_soc_code']}` | "
            f"{r['related_title']} | {r['job_zone'] or '-'} |"
        )
    lines.append("")

    # 1-hop DWA neighbors
    lines.append("## 1-Hop Graph Neighbors by Shared DWAs (Top 25)")
    lines.append("| Code | Occupation | JZ | Shared DWAs | Neighbor DWAs | Jaccard | In O*NET Related? |")
    lines.append("|---|---|---:|---:|---:|---:|---|")
    for n in data["dwa_neighbors"]:
        lines.append(
            f"| `{n['onet_soc_code']}` | {n['title']} | {n['job_zone'] or '-'} | "
            f"{n['shared_dwas']} | {n['neighbor_total_dwas']} | {n['jaccard']:.3f} | "
            f"{n['in_curated_related'] or '—'} |"
        )
    lines.append("")

    # 1-hop Software neighbors
    lines.append("## 1-Hop Graph Neighbors by Shared Software Skills (Top 25)")
    lines.append("| Code | Occupation | JZ | Shared Software | Neighbor Software | Jaccard | In O*NET Related? |")
    lines.append("|---|---|---:|---:|---:|---:|---|")
    for n in data["software_neighbors"]:
        lines.append(
            f"| `{n['onet_soc_code']}` | {n['title']} | {n['job_zone'] or '-'} | "
            f"{n['shared_sw']} | {n['neighbor_total_sw']} | {n['jaccard']:.3f} | "
            f"{n['in_curated_related'] or '—'} |"
        )
    lines.append("")

    # Reference scored tables
    lines.append("## Reference: Top Scored Knowledge, Skills & Work Activities")
    for label, key in [
        ("Top Knowledge", "top_knowledge"),
        ("Top Essential Skills (of 10)", "top_essential_skills"),
        ("Top Transferable Skills (of 25)", "top_transferable_skills"),
        ("Top Generalized Work Activities (GWAs)", "top_work_activities"),
    ]:
        lines.append(f"### {label}")
        lines.append("| Element | Importance (1-5) | Level (0-7) |")
        lines.append("|---|---:|---:|")
        for r in data[key]:
            im = f"{r['importance']:.2f}" if r["importance"] is not None else "-"
            lv = f"{r['level']:.2f}" if r["level"] is not None else "-"
            lines.append(f"| {r['element_name']} | {im} | {lv} |")
        lines.append("")

    if data["top_specific_interest_areas"]:
        lines.append("### Top Specific Interest Areas (New in O*NET 31.0)")
        lines.append(
            ", ".join(f"{r['element_name']} ({r['data_value']:.2f})" for r in data["top_specific_interest_areas"])
        )
        lines.append("")

    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect an O*NET occupation and its 1-hop graph neighborhood.")
    parser.add_argument("query", help="O*NET-SOC code (e.g. 15-2051.00) or title substring.")
    parser.add_argument("--out", type=Path, help="Write markdown report to this path.")
    parser.add_argument("--json", type=Path, dest="json_out", help="Write full JSON payload to this path.")
    args = parser.parse_args()

    if not DB_PATH.exists():
        raise SystemExit(
            f"Database not found at {DB_PATH}. Run python3 research/onet/scripts/fetch_onet.py first."
        )

    conn = sqlite3.connect(DB_PATH)
    occ = resolve_occupation(conn, args.query)
    profile = extract_profile(conn, occ["onet_soc_code"])
    conn.close()

    md = render_markdown(profile)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(md, encoding="utf-8")
        print(f"[wrote] {args.out}")
    else:
        print(md)

    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(profile, indent=2), encoding="utf-8")
        print(f"[wrote] {args.json_out}")


if __name__ == "__main__":
    main()
