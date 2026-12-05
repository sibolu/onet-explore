#!/usr/bin/env python3
"""Build a multi-layer O*NET exploration subgraph around a seed occupation.

Combines four edge layers:
  1. DWA overlap (IDF-weighted cosine similarity)
  2. IWA overlap (IDF-weighted cosine similarity — catches cross-domain functional bridges)
  3. Software Skills overlap (IDF-weighted cosine similarity — suppresses Excel/Office hub bias)
  4. Curated Related Occupations (Primary-Short / Primary-Long / Supplemental)

Outputs:
  - <out-dir>/<slug>_subgraph.json  (structured nodes, ego edges, peer-to-peer edges)
  - <out-dir>/<slug>_subgraph.md    (readable exploration summary table)
  - <out-dir>/<slug>_subgraph.html  (standalone interactive browser explorer)

Usage:
    python3 research/onet/scripts/build_subgraph.py 15-2051.00 --top 40 --out-dir research/onet/explorations
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sqlite3
from collections import defaultdict
from pathlib import Path

TOPIC_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = Path(__file__).resolve().parents[3]
DB_PATH = REPO_ROOT / "data" / "onet.db"

CURATED_WEIGHTS = {
    "Primary-Short": 1.0,
    "Primary-Long": 0.7,
    "Supplemental": 0.4,
}


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def resolve_occupation(conn: sqlite3.Connection, query: str) -> tuple[str, str, str]:
    row = conn.execute(
        "SELECT onet_soc_code, title, description FROM occupation_data WHERE onet_soc_code = ?",
        (query.strip(),),
    ).fetchone()
    if row:
        return row
    rows = conn.execute(
        "SELECT onet_soc_code, title, description FROM occupation_data WHERE lower(title) LIKE lower(?) ORDER BY onet_soc_code",
        (f"%{query.strip()}%",),
    ).fetchall()
    if len(rows) == 1:
        return rows[0]
    if not rows:
        raise SystemExit(f"No occupation matched '{query}'.")
    opts = "\n".join(f"  {r[0]}  {r[1]}" for r in rows[:15])
    raise SystemExit(f"Multiple occupations matched '{query}':\n{opts}")


def idf_cosine(set_a: set[str], set_b: set[str], idf_map: dict[str, float]) -> float:
    if not set_a or not set_b:
        return 0.0
    inter = set_a & set_b
    if not inter:
        return 0.0
    num = sum(idf_map[x] ** 2 for x in inter)
    norm_a = math.sqrt(sum(idf_map[x] ** 2 for x in set_a))
    norm_b = math.sqrt(sum(idf_map[x] ** 2 for x in set_b))
    return num / (norm_a * norm_b) if norm_a and norm_b else 0.0


def build_subgraph_data(conn: sqlite3.Connection, seed_code: str, top_k: int = 40) -> dict:
    total_occs = conn.execute("SELECT COUNT(DISTINCT onet_soc_code) FROM job_zones").fetchone()[0]

    titles: dict[str, str] = {}
    descriptions: dict[str, str] = {}
    for code, title, desc in conn.execute(
        "SELECT onet_soc_code, title, description FROM occupation_data"
    ):
        titles[code] = title
        descriptions[code] = desc

    job_zones: dict[str, int] = dict(
        conn.execute("SELECT onet_soc_code, job_zone FROM job_zones").fetchall()
    )

    # Load feature sets per occupation
    occ_dwa: dict[str, set[str]] = defaultdict(set)
    dwa_names: dict[str, str] = {}
    for code, dwa_id, dwa_name in conn.execute(
        "SELECT DISTINCT onet_soc_code, dwa_element_id, dwa_element_name FROM tasks_to_dwas"
    ):
        occ_dwa[code].add(dwa_id)
        dwa_names[dwa_id] = dwa_name

    occ_iwa: dict[str, set[str]] = defaultdict(set)
    iwa_names: dict[str, str] = {}
    for code, iwa_id, iwa_name in conn.execute(
        """
        SELECT DISTINCT t.onet_soc_code, h.iwa_element_id, h.iwa_element_name
        FROM tasks_to_dwas t
        JOIN gwas_to_iwas_to_dwas h ON t.dwa_element_id = h.dwa_element_id
        """
    ):
        occ_iwa[code].add(iwa_id)
        iwa_names[iwa_id] = iwa_name

    occ_sw: dict[str, set[str]] = defaultdict(set)
    occ_hot_sw: dict[str, set[str]] = defaultdict(set)
    for code, ex, hot in conn.execute(
        "SELECT DISTINCT onet_soc_code, workplace_example, hot_technology FROM software_skills"
    ):
        occ_sw[code].add(ex)
        if hot == "Y":
            occ_hot_sw[code].add(ex)

    # Document frequency and IDF maps
    dwa_df: dict[str, int] = defaultdict(int)
    for s in occ_dwa.values():
        for x in s:
            dwa_df[x] += 1
    dwa_idf = {k: math.log(total_occs / max(1, v)) for k, v in dwa_df.items()}

    iwa_df: dict[str, int] = defaultdict(int)
    for s in occ_iwa.values():
        for x in s:
            iwa_df[x] += 1
    iwa_idf = {k: math.log(total_occs / max(1, v)) for k, v in iwa_df.items()}

    sw_df: dict[str, int] = defaultdict(int)
    for s in occ_sw.values():
        for x in s:
            sw_df[x] += 1
    sw_idf = {k: math.log(total_occs / max(1, v)) for k, v in sw_df.items()}

    # Curated related occupations for seed + all pairwise curated links
    seed_curated: dict[str, tuple[str, int]] = {}
    for rel_code, tier, idx in conn.execute(
        'SELECT related_onet_soc_code, relatedness_tier, "index" FROM related_occupations WHERE onet_soc_code = ?',
        (seed_code,),
    ):
        seed_curated[rel_code] = (tier, idx)

    all_curated_pairs: dict[tuple[str, str], str] = {}
    for src, dst, tier in conn.execute(
        "SELECT onet_soc_code, related_onet_soc_code, relatedness_tier FROM related_occupations"
    ):
        all_curated_pairs[(src, dst)] = tier

    # Score every data-level occupation against the seed
    scored = []
    seed_dwas = occ_dwa.get(seed_code, set())
    seed_iwas = occ_iwa.get(seed_code, set())
    seed_sws = occ_sw.get(seed_code, set())

    for code in job_zones:
        if code == seed_code:
            continue
        s_dwa = idf_cosine(seed_dwas, occ_dwa.get(code, set()), dwa_idf)
        s_iwa = idf_cosine(seed_iwas, occ_iwa.get(code, set()), iwa_idf)
        s_sw = idf_cosine(seed_sws, occ_sw.get(code, set()), sw_idf)
        tier, rank_idx = seed_curated.get(code, ("", None))
        s_cur = CURATED_WEIGHTS.get(tier, 0.0)
        # Default balanced composite
        composite = 0.35 * s_dwa + 0.30 * s_iwa + 0.25 * s_sw + 0.10 * s_cur
        scored.append(
            {
                "code": code,
                "composite": composite,
                "dwa_score": s_dwa,
                "iwa_score": s_iwa,
                "sw_score": s_sw,
                "curated_score": s_cur,
                "curated_tier": tier,
                "curated_rank": rank_idx,
            }
        )

    # Select subgraph nodes:
    # - Always include all curated related occupations (up to 20)
    # - Plus top graph-discovered occupations across combined score, IWA, DWA, and Software
    selected_codes: set[str] = set(seed_curated.keys())

    for item in sorted(scored, key=lambda x: x["composite"], reverse=True):
        if len(selected_codes) >= top_k:
            break
        selected_codes.add(item["code"])

    # Also ensure top IWA-only bridges (like Economists / Environmental Economists) and top SW bridges
    # have a chance to enter if top_k allows extra slots (up to top_k + 6 max)
    extra_budget = 6
    for key in ("iwa_score", "sw_score"):
        added = 0
        for item in sorted(scored, key=lambda x: x[key], reverse=True):
            if item["code"] not in selected_codes and item[key] >= 0.16:
                selected_codes.add(item["code"])
                added += 1
                if added >= extra_budget // 2:
                    break

    scored_by_code = {s["code"]: s for s in scored}

    # Fetch alternate titles and top 4 core tasks for selected nodes + seed
    all_node_codes = [seed_code] + sorted(
        selected_codes, key=lambda c: scored_by_code[c]["composite"], reverse=True
    )
    placeholders = ",".join("?" for _ in all_node_codes)

    alt_titles: dict[str, list[str]] = defaultdict(list)
    for code, jt in conn.execute(
        f"SELECT onet_soc_code, job_title FROM job_titles WHERE onet_soc_code IN ({placeholders}) ORDER BY job_title",
        all_node_codes,
    ):
        alt_titles[code].append(jt)

    top_tasks: dict[str, list[dict]] = defaultdict(list)
    for code, task, task_type, im in conn.execute(
        f"""
        SELECT
            ts.onet_soc_code,
            ts.task,
            ts.task_type,
            MAX(CASE WHEN tr.scale_id = 'IM' THEN tr.data_value END) AS importance
        FROM task_statements ts
        LEFT JOIN task_ratings tr
          ON ts.onet_soc_code = tr.onet_soc_code AND ts.task_id = tr.task_id
        WHERE ts.onet_soc_code IN ({placeholders})
        GROUP BY ts.onet_soc_code, ts.task_id, ts.task, ts.task_type
        ORDER BY ts.onet_soc_code,
                 CASE ts.task_type WHEN 'Core' THEN 0 ELSE 1 END,
                 importance DESC NULLS LAST
        """,
        all_node_codes,
    ):
        if len(top_tasks[code]) < 4:
            top_tasks[code].append(
                {
                    "task": task,
                    "type": task_type or "Core",
                    "importance": round(im, 2) if im is not None else None,
                }
            )

    # Build node records
    nodes = []
    for code in all_node_codes:
        is_seed = code == seed_code
        soc_major = code[:2]
        if is_seed:
            node = {
                "id": code,
                "title": titles[code],
                "description": descriptions[code],
                "job_zone": job_zones.get(code),
                "soc_major": soc_major,
                "is_seed": True,
                "group": "seed",
                "curated_tier": "Seed",
                "curated_rank": 0,
                "scores": {"composite": 1.0, "dwa": 1.0, "iwa": 1.0, "sw": 1.0, "curated": 1.0},
                "counts": {
                    "dwas": len(seed_dwas),
                    "iwas": len(seed_iwas),
                    "software": len(seed_sws),
                },
                "shared_dwas": [
                    {"name": dwa_names[x], "df": dwa_df[x]}
                    for x in sorted(seed_dwas, key=lambda k: dwa_df[k])
                ],
                "shared_iwas": [
                    {"name": iwa_names[x], "df": iwa_df[x]}
                    for x in sorted(seed_iwas, key=lambda k: iwa_df[k])
                ],
                "shared_software": [
                    {"name": x, "df": sw_df[x], "hot": x in occ_hot_sw[code]}
                    for x in sorted(seed_sws, key=lambda k: sw_df[k])[:15]
                ],
                "job_titles": alt_titles[code][:15],
                "top_tasks": top_tasks[code],
            }
        else:
            st = scored_by_code[code]
            sh_dwas = seed_dwas & occ_dwa.get(code, set())
            sh_iwas = seed_iwas & occ_iwa.get(code, set())
            sh_sws = seed_sws & occ_sw.get(code, set())
            tier = st["curated_tier"]
            if tier in ("Primary-Short", "Primary-Long"):
                group = "curated_primary"
            elif tier == "Supplemental":
                group = "curated_supplemental"
            else:
                group = "graph_discovered"

            node = {
                "id": code,
                "title": titles[code],
                "description": descriptions[code],
                "job_zone": job_zones.get(code),
                "soc_major": soc_major,
                "is_seed": False,
                "group": group,
                "curated_tier": tier or None,
                "curated_rank": st["curated_rank"],
                "scores": {
                    "composite": round(st["composite"], 4),
                    "dwa": round(st["dwa_score"], 4),
                    "iwa": round(st["iwa_score"], 4),
                    "sw": round(st["sw_score"], 4),
                    "curated": round(st["curated_score"], 4),
                },
                "counts": {
                    "dwas": len(occ_dwa.get(code, set())),
                    "iwas": len(occ_iwa.get(code, set())),
                    "software": len(occ_sw.get(code, set())),
                    "shared_dwas": len(sh_dwas),
                    "shared_iwas": len(sh_iwas),
                    "shared_software": len(sh_sws),
                },
                "shared_dwas": [
                    {"name": dwa_names[x], "df": dwa_df[x]}
                    for x in sorted(sh_dwas, key=lambda k: dwa_df[k])
                ],
                "shared_iwas": [
                    {"name": iwa_names[x], "df": iwa_df[x]}
                    for x in sorted(sh_iwas, key=lambda k: iwa_df[k])
                ],
                "shared_software": [
                    {"name": x, "df": sw_df[x], "hot": x in occ_hot_sw[code]}
                    for x in sorted(sh_sws, key=lambda k: sw_df[k])[:14]
                ],
                "job_titles": alt_titles[code][:15],
                "top_tasks": top_tasks[code],
            }
        nodes.append(node)

    # Build ego edges (seed -> each neighbor) and peer-to-peer edges (neighbor <-> neighbor)
    ego_edges = []
    for n in nodes:
        if n["is_seed"]:
            continue
        ego_edges.append(
            {
                "source": seed_code,
                "target": n["id"],
                "kind": "ego",
                "dwa": n["scores"]["dwa"],
                "iwa": n["scores"]["iwa"],
                "sw": n["scores"]["sw"],
                "curated": n["scores"]["curated"],
                "composite": n["scores"]["composite"],
            }
        )

    peer_edges = []
    neighbor_codes = [n["id"] for n in nodes if not n["is_seed"]]
    for i in range(len(neighbor_codes)):
        a = neighbor_codes[i]
        for j in range(i + 1, len(neighbor_codes)):
            b = neighbor_codes[j]
            p_dwa = idf_cosine(occ_dwa.get(a, set()), occ_dwa.get(b, set()), dwa_idf)
            p_iwa = idf_cosine(occ_iwa.get(a, set()), occ_iwa.get(b, set()), iwa_idf)
            p_sw = idf_cosine(occ_sw.get(a, set()), occ_sw.get(b, set()), sw_idf)
            cur_ab = CURATED_WEIGHTS.get(all_curated_pairs.get((a, b), ""), 0.0)
            cur_ba = CURATED_WEIGHTS.get(all_curated_pairs.get((b, a), ""), 0.0)
            p_cur = max(cur_ab, cur_ba)
            p_comp = 0.35 * p_dwa + 0.30 * p_iwa + 0.25 * p_sw + 0.10 * p_cur
            if p_comp >= 0.22 or p_cur >= 0.7:
                peer_edges.append(
                    {
                        "source": a,
                        "target": b,
                        "kind": "peer",
                        "dwa": round(p_dwa, 4),
                        "iwa": round(p_iwa, 4),
                        "sw": round(p_sw, 4),
                        "curated": round(p_cur, 4),
                        "composite": round(p_comp, 4),
                    }
                )

    return {
        "meta": {
            "onet_version": "31.0",
            "total_data_level_occupations": total_occs,
            "seed_code": seed_code,
            "seed_title": titles[seed_code],
            "node_count": len(nodes),
            "ego_edge_count": len(ego_edges),
            "peer_edge_count": len(peer_edges),
            "default_weights": {"dwa": 0.35, "iwa": 0.30, "sw": 0.25, "curated": 0.10},
        },
        "nodes": nodes,
        "ego_edges": ego_edges,
        "peer_edges": peer_edges,
    }


def render_markdown(graph: dict) -> str:
    meta = graph["meta"]
    neighbors = [n for n in graph["nodes"] if not n["is_seed"]]
    curated = [n for n in neighbors if n["curated_tier"]]
    discovered = [n for n in neighbors if not n["curated_tier"]]

    lines = [
        f"# Multi-Layer O*NET Subgraph: {meta['seed_title']} (`{meta['seed_code']}`)",
        "",
        f"- **O*NET Version:** {meta['onet_version']} ({meta['total_data_level_occupations']} data-level occupations)",
        f"- **Subgraph Size:** {meta['node_count']} nodes ({len(curated)} O*NET curated + {len(discovered)} graph-discovered), "
        f"{meta['ego_edge_count']} ego edges, {meta['peer_edge_count']} peer-to-peer edges",
        "- **Default Scoring:** `0.35 × DWA_IDF + 0.30 × IWA_IDF + 0.25 × Software_IDF + 0.10 × Curated`",
        "",
        "## Newly Surfaced by Multi-Layer Graph (Not in O*NET's 20 Curated Related Occupations)",
        "| Code | Occupation | JZ | Comp | DWA | IWA | SW (IDF) | Top Rare Shared Tools / Bridges |",
        "|---|---|---:|---:|---:|---:|---:|---|",
    ]

    for n in sorted(discovered, key=lambda x: x["scores"]["composite"], reverse=True):
        bridges = [s["name"] for s in n["shared_software"][:3]]
        if n["shared_dwas"]:
            bridges = [f"DWA: {n['shared_dwas'][0]['name']}"] + bridges[:2]
        elif n["shared_iwas"]:
            bridges = [f"IWA: {n['shared_iwas'][0]['name']}"] + bridges[:2]
        lines.append(
            f"| `{n['id']}` | {n['title']} | {n['job_zone'] or '-'} | "
            f"{n['scores']['composite']:.3f} | {n['scores']['dwa']:.3f} | "
            f"{n['scores']['iwa']:.3f} | {n['scores']['sw']:.3f} | "
            f"{'; '.join(bridges) or '—'} |"
        )

    lines.extend(
        [
            "",
            "## O*NET Curated Related Occupations (Ranked by Multi-Layer Score)",
            "| Code | Occupation | Tier | JZ | Comp | DWA | IWA | SW (IDF) |",
            "|---|---|---|---:|---:|---:|---:|---:|",
        ]
    )
    for n in sorted(curated, key=lambda x: x["scores"]["composite"], reverse=True):
        lines.append(
            f"| `{n['id']}` | {n['title']} | {n['curated_tier']} (#{n['curated_rank']}) | "
            f"{n['job_zone'] or '-'} | {n['scores']['composite']:.3f} | "
            f"{n['scores']['dwa']:.3f} | {n['scores']['iwa']:.3f} | {n['scores']['sw']:.3f} |"
        )
    lines.append("")
    return "\n".join(lines)


def render_standalone_html(graph: dict, for_antigravity_artifact: bool = False) -> str:
    """Render an interactive HTML subgraph explorer.

    When for_antigravity_artifact=True, uses the Antigravity semantic theme CSS variables
    and gstatic Tailwind script; otherwise includes self-contained fallback styling so the
    repo HTML file also opens cleanly directly in Chrome/Safari offline.
    """
    payload = json.dumps(graph, ensure_ascii=False)
    tailwind_tag = (
        '<script src="https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js"></script>'
    )
    fallback_css = (
        ""
        if for_antigravity_artifact
        else """
  <style>
    :root {
      --background: #0f172a;
      --card: #1e293b;
      --border: #334155;
      --card-border: #334155;
      --foreground: #f1f5f9;
      --muted-foreground: #94a3b8;
      --primary: #38bdf8;
      --primary-foreground: #0f172a;
      --accent: #1e3a5f;
      --chart-1: #38bdf8;
      --chart-2: #34d399;
      --chart-3: #fbbf24;
      --chart-4: #a78bfa;
      --chart-5: #f472b6;
      --chart-6: #fb923c;
    }
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
  </style>"""
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>O*NET Subgraph Explorer — {graph['meta']['seed_title']}</title>
  {tailwind_tag}
  {fallback_css}
  <style>
    .graph-canvas {{ touch-action: none; user-select: none; }}
    input[type="range"] {{ height: 4px; }}
  </style>
</head>
<body class="bg-[var(--background)] text-[var(--foreground)] antialiased m-0 p-3 sm:p-4">
  <div class="max-w-7xl mx-auto space-y-3">
    <!-- Header -->
    <div class="flex flex-wrap items-baseline justify-between gap-2 pb-2 border-b border-[var(--border)]">
      <div>
        <h1 class="text-base sm:text-lg font-semibold tracking-tight">
          O*NET 31.0 Multi-Layer Subgraph: <span id="seedTitle" class="text-[var(--primary)]"></span>
        </h1>
        <p class="text-xs text-[var(--muted-foreground)] mt-0.5">
          Click any occupation node to inspect shared DWAs, IWAs, rare software tools, and job-board titles. Drag nodes or adjust layer weights live.
        </p>
      </div>
      <div id="statsReadout" class="text-xs font-mono text-[var(--muted-foreground)]"></div>
    </div>

    <!-- Controls Card -->
    <div class="bg-[var(--card)] border border-[var(--border)] rounded-lg p-3 space-y-3">
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
        <label class="space-y-1">
          <div class="flex justify-between">
            <span class="font-medium">DWA Weight (Exact Activity)</span>
            <span id="wDwaVal" class="font-mono text-[var(--muted-foreground)]">0.35</span>
          </div>
          <input id="wDwa" type="range" min="0" max="1" step="0.05" value="0.35" class="w-full accent-[var(--primary)]" />
        </label>
        <label class="space-y-1">
          <div class="flex justify-between">
            <span class="font-medium">IWA Weight (Functional Bridge)</span>
            <span id="wIwaVal" class="font-mono text-[var(--muted-foreground)]">0.30</span>
          </div>
          <input id="wIwa" type="range" min="0" max="1" step="0.05" value="0.30" class="w-full accent-[var(--primary)]" />
        </label>
        <label class="space-y-1">
          <div class="flex justify-between">
            <span class="font-medium">Software Weight (IDF)</span>
            <span id="wSwVal" class="font-mono text-[var(--muted-foreground)]">0.25</span>
          </div>
          <input id="wSw" type="range" min="0" max="1" step="0.05" value="0.25" class="w-full accent-[var(--primary)]" />
        </label>
        <label class="space-y-1">
          <div class="flex justify-between">
            <span class="font-medium">Curated Related Weight</span>
            <span id="wCurVal" class="font-mono text-[var(--muted-foreground)]">0.10</span>
          </div>
          <input id="wCur" type="range" min="0" max="1" step="0.05" value="0.10" class="w-full accent-[var(--primary)]" />
        </label>
      </div>

      <div class="flex flex-wrap items-center gap-2 pt-2 border-t border-[var(--border)] text-xs">
        <div class="flex flex-wrap gap-1.5" id="filterPills">
          <button data-filter="all" class="filter-btn px-2.5 py-1 rounded-md border border-[var(--border)] font-medium">All</button>
          <button data-filter="graph_discovered" class="filter-btn px-2.5 py-1 rounded-md border border-[var(--border)]">Discovered by Graph</button>
          <button data-filter="curated" class="filter-btn px-2.5 py-1 rounded-md border border-[var(--border)]">O*NET Curated</button>
          <button data-filter="jz45" class="filter-btn px-2.5 py-1 rounded-md border border-[var(--border)]">Job Zone 4–5</button>
        </div>

        <label class="inline-flex items-center gap-1.5 ml-auto cursor-pointer select-none">
          <input id="requireActivity" type="checkbox" checked class="accent-[var(--primary)]" />
          <span>Require Activity Overlap (DWA+IWA &gt; 0.05)</span>
        </label>

        <label class="inline-flex items-center gap-1.5 cursor-pointer select-none">
          <input id="showPeers" type="checkbox" checked class="accent-[var(--primary)]" />
          <span>Show Peer Clusters</span>
        </label>

        <input id="searchBox" type="text" placeholder="Filter title or tool..."
          class="px-2.5 py-1 rounded-md bg-[var(--background)] border border-[var(--border)] text-xs w-44 focus:outline-none focus:border-[var(--primary)]" />
      </div>
    </div>

    <!-- Main Grid: Graph + Inspector -->
    <div class="grid grid-cols-1 lg:grid-cols-12 gap-3">
      <!-- Graph Panel -->
      <div class="lg:col-span-7 bg-[var(--card)] border border-[var(--border)] rounded-lg overflow-hidden flex flex-col">
        <div class="flex flex-wrap items-center justify-between gap-2 px-3 py-2 border-b border-[var(--border)] text-xs">
          <div class="flex flex-wrap items-center gap-3">
            <span class="inline-flex items-center gap-1.5"><span class="w-2.5 h-2.5 rounded-full inline-block" style="background:var(--chart-1)"></span>Seed</span>
            <span class="inline-flex items-center gap-1.5"><span class="w-2.5 h-2.5 rounded-full inline-block" style="background:var(--chart-2)"></span>Curated Primary</span>
            <span class="inline-flex items-center gap-1.5"><span class="w-2.5 h-2.5 rounded-full inline-block" style="background:var(--chart-4)"></span>Curated Supp.</span>
            <span class="inline-flex items-center gap-1.5"><span class="w-2.5 h-2.5 rounded-full inline-block" style="background:var(--chart-3)"></span>Graph-Discovered</span>
          </div>
          <div class="flex items-center gap-1.5">
            <button id="presetBalanced" class="px-2 py-0.5 rounded border border-[var(--border)] hover:border-[var(--primary)]">Balanced</button>
            <button id="presetActivity" class="px-2 py-0.5 rounded border border-[var(--border)] hover:border-[var(--primary)]">Activity Only</button>
            <button id="presetSoftware" class="px-2 py-0.5 rounded border border-[var(--border)] hover:border-[var(--primary)]">Tech Stack</button>
            <button id="resetLayout" class="px-2 py-0.5 rounded border border-[var(--border)] hover:border-[var(--primary)]">Reset View</button>
          </div>
        </div>
        <div class="relative w-full" style="height: 540px;">
          <canvas id="graphCanvas" class="graph-canvas w-full h-full block"></canvas>
          <div id="hoverTooltip" class="hidden pointer-events-none absolute z-10 px-2.5 py-1.5 rounded-md bg-[var(--background)] border border-[var(--border)] text-xs shadow-md max-w-xs"></div>
        </div>
      </div>

      <!-- Inspector Panel -->
      <div class="lg:col-span-5 bg-[var(--card)] border border-[var(--border)] rounded-lg p-3.5 flex flex-col gap-3" style="max-height: 582px; overflow-y: auto;">
        <div id="inspector"></div>
      </div>
    </div>

    <!-- Ranked Table -->
    <div class="bg-[var(--card)] border border-[var(--border)] rounded-lg overflow-hidden">
      <div class="px-3 py-2 border-b border-[var(--border)] flex items-center justify-between text-xs">
        <span class="font-semibold">Ranked Neighbors (Updates Live with Sliders)</span>
        <span class="text-[var(--muted-foreground)]">Click any row to highlight &amp; inspect</span>
      </div>
      <div class="overflow-x-auto">
        <table class="w-full text-xs text-left border-collapse">
          <thead class="border-b border-[var(--border)] text-[var(--muted-foreground)]">
            <tr>
              <th class="py-2 px-3">#</th>
              <th class="py-2 px-2">Occupation</th>
              <th class="py-2 px-2">Source</th>
              <th class="py-2 px-2 text-right">JZ</th>
              <th class="py-2 px-2 text-right">Score</th>
              <th class="py-2 px-2 text-right">DWA</th>
              <th class="py-2 px-2 text-right">IWA</th>
              <th class="py-2 px-2 text-right">SW</th>
              <th class="py-2 px-3">Top Bridge</th>
            </tr>
          </thead>
          <tbody id="rankTableBody" class="divide-y divide-[var(--border)]"></tbody>
        </table>
      </div>
    </div>
  </div>

<script>
const GRAPH = {payload};

const state = {{
  weights: {{ ...GRAPH.meta.default_weights }},
  filter: "all",
  requireActivity: true,
  showPeers: true,
  search: "",
  selectedId: GRAPH.meta.seed_code,
  hoveredId: null,
  positions: {{}},
  velocities: {{}},
  draggingId: null,
  panX: 0,
  panY: 0,
  zoom: 1,
  isPanning: false,
  panStart: null,
}};

const canvas = document.getElementById("graphCanvas");
const ctx = canvas.getContext("2d");
const tooltip = document.getElementById("hoverTooltip");

document.getElementById("seedTitle").textContent = `${{GRAPH.meta.seed_title}} (${{GRAPH.meta.seed_code}})`;

const nodeMap = new Map(GRAPH.nodes.map(n => [n.id, n]));

function getThemeColors() {{
  const s = getComputedStyle(document.documentElement);
  const g = (v, fb) => (s.getPropertyValue(v).trim() || fb);
  return {{
    bg: g("--card", "#1e293b"),
    fg: g("--foreground", "#f1f5f9"),
    muted: g("--muted-foreground", "#94a3b8"),
    border: g("--border", "#334155"),
    seed: g("--chart-1", "#38bdf8"),
    curated_primary: g("--chart-2", "#34d399"),
    curated_supplemental: g("--chart-4", "#a78bfa"),
    graph_discovered: g("--chart-3", "#fbbf24"),
    peerEdge: g("--border", "#475569"),
  }};
}}

function computeScore(node) {{
  if (node.is_seed) return 1.0;
  const w = state.weights;
  const wSum = w.dwa + w.iwa + w.sw + w.curated;
  if (wSum <= 0) return 0;
  return (
    w.dwa * node.scores.dwa +
    w.iwa * node.scores.iwa +
    w.sw * node.scores.sw +
    w.curated * node.scores.curated
  ) / wSum;
}}

function getVisibleNodes() {{
  const q = state.search.trim().toLowerCase();
  return GRAPH.nodes.filter(n => {{
    if (n.is_seed) return true;
    if (state.requireActivity && (n.scores.dwa + n.scores.iwa) <= 0.05) return false;
    if (state.filter === "graph_discovered" && n.group !== "graph_discovered") return false;
    if (state.filter === "curated" && n.group === "graph_discovered") return false;
    if (state.filter === "jz45" && (n.job_zone || 0) < 4) return false;
    if (q) {{
      const hay = (
        n.title + " " + n.id + " " +
        n.shared_software.map(s => s.name).join(" ") + " " +
        n.shared_dwas.map(d => d.name).join(" ") + " " +
        n.job_titles.join(" ")
      ).toLowerCase();
      if (!hay.includes(q)) return false;
    }}
    return true;
  }});
}}

function initPositions() {{
  const W = canvas.clientWidth || 700;
  const H = canvas.clientHeight || 540;
  const cx = W / 2, cy = H / 2;
  const neighbors = GRAPH.nodes.filter(n => !n.is_seed);
  // Seed at center
  state.positions[GRAPH.meta.seed_code] = {{ x: cx, y: cy }};
  state.velocities[GRAPH.meta.seed_code] = {{ vx: 0, vy: 0 }};

  // Group initial angle roughly by dominant layer so clusters separate cleanly
  neighbors.forEach((n, idx) => {{
    const angle = (2 * Math.PI * idx) / neighbors.length;
    const score = Math.max(0.05, computeScore(n));
    const radius = Math.min(W, H) * (0.44 - Math.min(0.28, score * 0.55));
    state.positions[n.id] = {{
      x: cx + Math.cos(angle) * radius,
      y: cy + Math.sin(angle) * radius,
    }};
    state.velocities[n.id] = {{ vx: 0, vy: 0 }};
  }});
}}

function stepSimulation(iterations = 1) {{
  const W = canvas.clientWidth || 700;
  const H = canvas.clientHeight || 540;
  const cx = W / 2, cy = H / 2;
  const visible = getVisibleNodes();
  const visSet = new Set(visible.map(n => n.id));
  const maxR = Math.min(W, H) * 0.43;

  for (let it = 0; it < iterations; it++) {{
    // Repulsion between visible nodes
    for (let i = 0; i < visible.length; i++) {{
      const a = visible[i];
      const pa = state.positions[a.id];
      for (let j = i + 1; j < visible.length; j++) {{
        const b = visible[j];
        const pb = state.positions[b.id];
        let dx = pb.x - pa.x;
        let dy = pb.y - pa.y;
        let dist2 = dx * dx + dy * dy + 0.01;
        let dist = Math.sqrt(dist2);
        const rep = 1350 / dist2;
        const fx = (dx / dist) * rep;
        const fy = (dy / dist) * rep;
        if (!a.is_seed && state.draggingId !== a.id) {{
          state.velocities[a.id].vx -= fx;
          state.velocities[a.id].vy -= fy;
        }}
        if (!b.is_seed && state.draggingId !== b.id) {{
          state.velocities[b.id].vx += fx;
          state.velocities[b.id].vy += fy;
        }}
      }}
    }}

    // Radial spring to target distance from seed based on live score
    const scores = visible.filter(n => !n.is_seed).map(computeScore);
    const maxS = Math.max(0.15, ...scores);
    for (const n of visible) {{
      if (n.is_seed) {{
        state.positions[n.id].x = cx;
        state.positions[n.id].y = cy;
        continue;
      }}
      if (state.draggingId === n.id) continue;
      const p = state.positions[n.id];
      const dx = p.x - cx;
      const dy = p.y - cy;
      const dist = Math.sqrt(dx * dx + dy * dy) || 1;
      const normS = computeScore(n) / maxS;
      const targetR = maxR * (1.0 - 0.68 * normS) + 48;
      const pull = (targetR - dist) * 0.045;
      state.velocities[n.id].vx += (dx / dist) * pull;
      state.velocities[n.id].vy += (dy / dist) * pull;
    }}

    // Peer attraction pulls clustered roles together
    if (state.showPeers) {{
      for (const e of GRAPH.peer_edges) {{
        if (!visSet.has(e.source) || !visSet.has(e.target)) continue;
        const pa = state.positions[e.source];
        const pb = state.positions[e.target];
        const dx = pb.x - pa.x;
        const dy = pb.y - pa.y;
        const dist = Math.sqrt(dx * dx + dy * dy) || 1;
        const ideal = 85;
        const force = (dist - ideal) * 0.008 * e.composite;
        const fx = (dx / dist) * force;
        const fy = (dy / dist) * force;
        if (state.draggingId !== e.source) {{
          state.velocities[e.source].vx += fx;
          state.velocities[e.source].vy += fy;
        }}
        if (state.draggingId !== e.target) {{
          state.velocities[e.target].vx -= fx;
          state.velocities[e.target].vy -= fy;
        }}
      }}
    }}

    // Integrate + damp + soft bounds
    for (const n of visible) {{
      if (n.is_seed || state.draggingId === n.id) continue;
      const v = state.velocities[n.id];
      const p = state.positions[n.id];
      v.vx *= 0.78;
      v.vy *= 0.78;
      p.x = Math.max(36, Math.min(W - 36, p.x + Math.max(-8, Math.min(8, v.vx))));
      p.y = Math.max(28, Math.min(H - 28, p.y + Math.max(-8, Math.min(8, v.vy))));
    }}
  }}
}}

function toScreen(p) {{
  return {{
    x: p.x * state.zoom + state.panX,
    y: p.y * state.zoom + state.panY,
  }};
}}

function toWorld(sx, sy) {{
  return {{
    x: (sx - state.panX) / state.zoom,
    y: (sy - state.panY) / state.zoom,
  }};
}}

function nodeRadius(n) {{
  if (n.is_seed) return 15;
  return 6 + Math.min(9, computeScore(n) * 18);
}}

function shortLabel(title) {{
  if (title.length <= 24) return title;
  return title.slice(0, 22).trim() + "…";
}}

function draw() {{
  const dpr = window.devicePixelRatio || 1;
  const W = canvas.clientWidth;
  const H = canvas.clientHeight;
  if (canvas.width !== Math.floor(W * dpr) || canvas.height !== Math.floor(H * dpr)) {{
    canvas.width = Math.floor(W * dpr);
    canvas.height = Math.floor(H * dpr);
  }}
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

  const colors = getThemeColors();
  ctx.clearRect(0, 0, W, H);

  const visible = getVisibleNodes();
  const visSet = new Set(visible.map(n => n.id));
  const activeId = state.hoveredId || state.selectedId;

  // Peer-to-peer edges
  if (state.showPeers) {{
    for (const e of GRAPH.peer_edges) {{
      if (!visSet.has(e.source) || !visSet.has(e.target)) continue;
      const a = toScreen(state.positions[e.source]);
      const b = toScreen(state.positions[e.target]);
      const isHighlighted = activeId && (e.source === activeId || e.target === activeId);
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      ctx.strokeStyle = isHighlighted ? colors.seed : colors.peerEdge;
      ctx.globalAlpha = isHighlighted ? 0.55 : 0.18;
      ctx.lineWidth = isHighlighted ? 1.5 : 0.8;
      ctx.stroke();
    }}
  }}

  // Ego edges
  const seedPos = toScreen(state.positions[GRAPH.meta.seed_code]);
  for (const n of visible) {{
    if (n.is_seed) continue;
    const p = toScreen(state.positions[n.id]);
    const score = computeScore(n);
    const isSel = n.id === state.selectedId || n.id === state.hoveredId;
    ctx.beginPath();
    ctx.moveTo(seedPos.x, seedPos.y);
    ctx.lineTo(p.x, p.y);
    ctx.strokeStyle = colors[n.group] || colors.muted;
    ctx.globalAlpha = isSel ? 0.9 : Math.max(0.15, Math.min(0.6, score * 1.4));
    ctx.lineWidth = isSel ? 2.4 : Math.max(0.8, score * 4.5);
    ctx.stroke();
  }}

  ctx.globalAlpha = 1;

  // Nodes + Labels
  const rankedTopIds = new Set(
    visible
      .filter(n => !n.is_seed)
      .sort((a, b) => computeScore(b) - computeScore(a))
      .slice(0, 14)
      .map(n => n.id)
  );

  for (const n of visible) {{
    const p = toScreen(state.positions[n.id]);
    const r = nodeRadius(n);
    const isSel = n.id === state.selectedId;
    const isHov = n.id === state.hoveredId;

    ctx.beginPath();
    ctx.arc(p.x, p.y, r + (isSel ? 3 : 0), 0, Math.PI * 2);
    ctx.fillStyle = colors[n.group] || colors.muted;
    ctx.fill();

    if (isSel || isHov || n.is_seed) {{
      ctx.lineWidth = isSel ? 2.5 : 1.5;
      ctx.strokeStyle = colors.fg;
      ctx.stroke();
    }}

    // Label top nodes, selected, hovered, seed, or when filtered to <= 20 nodes
    if (n.is_seed || isSel || isHov || rankedTopIds.has(n.id) || visible.length <= 20) {{
      ctx.font = (n.is_seed || isSel ? "600 " : "400 ") + "12px -apple-system, BlinkMacSystemFont, sans-serif";
      ctx.textAlign = "center";
      ctx.textBaseline = "top";
      ctx.fillStyle = isSel || n.is_seed ? colors.fg : colors.muted;
      ctx.fillText(shortLabel(n.title), p.x, p.y + r + 4);
    }}
  }}
}}

function renderInspector() {{
  const n = nodeMap.get(state.selectedId) || nodeMap.get(GRAPH.meta.seed_code);
  const el = document.getElementById("inspector");
  const liveScore = computeScore(n);

  const badgeMap = {{
    seed: ["Seed Occupation", "var(--chart-1)"],
    curated_primary: [`O*NET ${{n.curated_tier}} (#${{n.curated_rank}})`, "var(--chart-2)"],
    curated_supplemental: [`O*NET ${{n.curated_tier}} (#${{n.curated_rank}})`, "var(--chart-4)"],
    graph_discovered: ["Discovered by Multi-Layer Graph", "var(--chart-3)"],
  }};
  const [badgeLabel, badgeColor] = badgeMap[n.group] || ["Occupation", "var(--muted-foreground)"];

  const bar = (label, val, color) => `
    <div class="space-y-0.5">
      <div class="flex justify-between text-xs">
        <span class="text-[var(--muted-foreground)]">${{label}}</span>
        <span class="font-mono">${{val.toFixed(3)}}</span>
      </div>
      <div class="w-full h-1.5 rounded-full bg-[var(--background)] overflow-hidden">
        <div class="h-full rounded-full" style="width:${{Math.min(100, val * 100)}}%; background:${{color}};"></div>
      </div>
    </div>`;

  const dwaHtml = n.shared_dwas.length
    ? n.shared_dwas.map(d => `<li class="flex justify-between gap-2"><span>${{d.name}}</span><span class="font-mono text-[var(--muted-foreground)] shrink-0">${{d.df}} occs</span></li>`).join("")
    : `<li class="text-[var(--muted-foreground)] italic">No exact DWA overlap (bridged via IWA / Software)</li>`;

  const iwaHtml = n.shared_iwas.length
    ? n.shared_iwas.map(d => `<li class="flex justify-between gap-2"><span>${{d.name}}</span><span class="font-mono text-[var(--muted-foreground)] shrink-0">${{d.df}} occs</span></li>`).join("")
    : `<li class="text-[var(--muted-foreground)] italic">None</li>`;

  const swHtml = n.shared_software.length
    ? n.shared_software.map(s => `<span class="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-[var(--background)] border border-[var(--border)] text-xs">${{s.name}} <span class="text-[var(--muted-foreground)] font-mono">${{s.df}}</span></span>`).join("")
    : `<span class="text-xs text-[var(--muted-foreground)] italic">None</span>`;

  const titleHtml = n.job_titles.length
    ? n.job_titles.join(", ")
    : "No alternate titles listed";

  const taskHtml = n.top_tasks
    .map(t => `<li>${{t.task}} ${{t.importance ? `<span class="font-mono text-[var(--muted-foreground)]">(IM ${{t.importance}})</span>` : ""}}</li>`)
    .join("");

  el.innerHTML = `
    <div class="space-y-1.5 pb-2 border-b border-[var(--border)]">
      <div class="flex flex-wrap items-center gap-2">
        <span class="px-2 py-0.5 rounded text-xs font-medium" style="background:color-mix(in srgb, ${{badgeColor}} 18%, transparent); color:${{badgeColor}};">${{badgeLabel}}</span>
        <span class="text-xs font-mono text-[var(--muted-foreground)]">${{n.id}} · Job Zone ${{n.job_zone || "—"}}</span>
      </div>
      <h2 class="text-base font-semibold">${{n.title}}</h2>
      <p class="text-xs text-[var(--muted-foreground)] leading-relaxed">${{n.description}}</p>
    </div>

    ${{!n.is_seed ? `
    <div class="space-y-2 pb-2 border-b border-[var(--border)]">
      <div class="flex justify-between items-center text-xs">
        <span class="font-semibold">Live Composite Similarity</span>
        <span class="font-mono font-semibold text-[var(--primary)]">${{liveScore.toFixed(3)}}</span>
      </div>
      <div class="grid grid-cols-2 gap-x-4 gap-y-2">
        ${{bar("DWA Overlap (IDF)", n.scores.dwa, "var(--chart-1)")}}
        ${{bar("IWA Bridge (IDF)", n.scores.iwa, "var(--chart-2)")}}
        ${{bar("Software Stack (IDF)", n.scores.sw, "var(--chart-3)")}}
        ${{bar("O*NET Curated", n.scores.curated, "var(--chart-4)")}}
      </div>
    </div>` : ""}}

    <div class="space-y-2.5 text-xs">
      <div>
        <div class="font-semibold mb-1">${{n.is_seed ? "DWAs" : "Shared DWAs"}} (${{n.shared_dwas.length}})</div>
        <ul class="space-y-1 pl-3 list-disc">${{dwaHtml}}</ul>
      </div>

      <div>
        <div class="font-semibold mb-1">${{n.is_seed ? "IWAs" : "Shared IWAs (Functional Bridges)"}} (${{n.shared_iwas.length}})</div>
        <ul class="space-y-1 pl-3 list-disc">${{iwaHtml}}</ul>
      </div>

      <div>
        <div class="font-semibold mb-1">${{n.is_seed ? "Rarest Software Skills" : "Top Shared Software (Sorted by Rarity)"}}</div>
        <div class="flex flex-wrap gap-1.5">${{swHtml}}</div>
      </div>

      <div>
        <div class="font-semibold mb-1">Alternate Job Titles (Stage 3 Search Terms)</div>
        <p class="text-[var(--muted-foreground)] leading-relaxed">${{titleHtml}}</p>
      </div>

      <div>
        <div class="font-semibold mb-1">Top Core Tasks</div>
        <ul class="space-y-1 pl-3 list-disc text-[var(--muted-foreground)]">${{taskHtml}}</ul>
      </div>
    </div>
  `;
}}

function renderTable() {{
  const visible = getVisibleNodes()
    .filter(n => !n.is_seed)
    .sort((a, b) => computeScore(b) - computeScore(a));

  document.getElementById("statsReadout").textContent =
    `Showing ${{visible.length}} neighbors (+ seed) · ${{GRAPH.peer_edges.length}} peer links`;

  const tbody = document.getElementById("rankTableBody");
  tbody.innerHTML = visible.map((n, i) => {{
    const s = computeScore(n);
    const isSel = n.id === state.selectedId;
    const srcTag = n.curated_tier
      ? `${{n.curated_tier}} (#${{n.curated_rank}})`
      : `<span style="color:var(--chart-3);font-weight:600;">Graph-Discovered</span>`;
    let bridge = "—";
    if (n.shared_dwas.length) bridge = `DWA: ${{n.shared_dwas[0].name}}`;
    else if (n.shared_iwas.length) bridge = `IWA: ${{n.shared_iwas[0].name}}`;
    else if (n.shared_software.length) bridge = `SW: ${{n.shared_software.slice(0, 3).map(x => x.name).join(", ")}}`;

    return `
      <tr data-id="${{n.id}}" class="cursor-pointer hover:bg-[var(--accent)] ${{isSel ? "bg-[var(--accent)]" : ""}}">
        <td class="py-1.5 px-3 font-mono text-[var(--muted-foreground)]">${{i + 1}}</td>
        <td class="py-1.5 px-2 font-medium">${{n.title}} <span class="font-mono text-[var(--muted-foreground)]">${{n.id}}</span></td>
        <td class="py-1.5 px-2 whitespace-nowrap">${{srcTag}}</td>
        <td class="py-1.5 px-2 text-right font-mono">${{n.job_zone || "—"}}</td>
        <td class="py-1.5 px-2 text-right font-mono font-semibold">${{s.toFixed(3)}}</td>
        <td class="py-1.5 px-2 text-right font-mono">${{n.scores.dwa.toFixed(2)}}</td>
        <td class="py-1.5 px-2 text-right font-mono">${{n.scores.iwa.toFixed(2)}}</td>
        <td class="py-1.5 px-2 text-right font-mono">${{n.scores.sw.toFixed(2)}}</td>
        <td class="py-1.5 px-3 text-[var(--muted-foreground)] max-w-xs truncate">${{bridge}}</td>
      </tr>`;
  }}).join("");

  tbody.querySelectorAll("tr").forEach(tr => {{
    tr.addEventListener("click", () => {{
      state.selectedId = tr.dataset.id;
      renderInspector();
      renderTable();
      draw();
    }});
  }});
}}

function refreshAll(reSimulate = true) {{
  if (reSimulate) stepSimulation(25);
  renderInspector();
  renderTable();
  draw();
}}

// Pointer interactions on canvas
function hitTest(mx, my) {{
  const visible = getVisibleNodes();
  for (let i = visible.length - 1; i >= 0; i--) {{
    const n = visible[i];
    const p = toScreen(state.positions[n.id]);
    const r = nodeRadius(n) + 5;
    if ((mx - p.x) ** 2 + (my - p.y) ** 2 <= r * r) return n;
  }}
  return null;
}}

canvas.addEventListener("pointerdown", e => {{
  const rect = canvas.getBoundingClientRect();
  const mx = e.clientX - rect.left, my = e.clientY - rect.top;
  const hit = hitTest(mx, my);
  if (hit) {{
    state.selectedId = hit.id;
    if (!hit.is_seed) state.draggingId = hit.id;
    renderInspector();
    renderTable();
    draw();
  }} else {{
    state.isPanning = true;
    state.panStart = {{ x: e.clientX - state.panX, y: e.clientY - state.panY }};
  }}
  canvas.setPointerCapture(e.pointerId);
}});

canvas.addEventListener("pointermove", e => {{
  const rect = canvas.getBoundingClientRect();
  const mx = e.clientX - rect.left, my = e.clientY - rect.top;
  if (state.draggingId) {{
    const w = toWorld(mx, my);
    state.positions[state.draggingId] = {{ x: w.x, y: w.y }};
    draw();
    return;
  }}
  if (state.isPanning && state.panStart) {{
    state.panX = e.clientX - state.panStart.x;
    state.panY = e.clientY - state.panStart.y;
    draw();
    return;
  }}
  const hit = hitTest(mx, my);
  const newHover = hit ? hit.id : null;
  if (newHover !== state.hoveredId) {{
    state.hoveredId = newHover;
    canvas.style.cursor = hit ? "pointer" : "grab";
    draw();
  }}
  if (hit) {{
    tooltip.classList.remove("hidden");
    tooltip.style.left = Math.min(rect.width - 200, mx + 12) + "px";
    tooltip.style.top = Math.max(8, my - 10) + "px";
    tooltip.innerHTML = `<div class="font-semibold">${{hit.title}}</div>
      <div class="text-[var(--muted-foreground)] font-mono">${{hit.id}} · Score ${{computeScore(hit).toFixed(3)}} · JZ ${{hit.job_zone || "—"}}</div>`;
  }} else {{
    tooltip.classList.add("hidden");
  }}
}});

canvas.addEventListener("pointerup", () => {{
  state.draggingId = null;
  state.isPanning = false;
}});

canvas.addEventListener("wheel", e => {{
  e.preventDefault();
  const factor = e.deltaY < 0 ? 1.08 : 0.92;
  const rect = canvas.getBoundingClientRect();
  const mx = e.clientX - rect.left, my = e.clientY - rect.top;
  const newZoom = Math.max(0.5, Math.min(2.5, state.zoom * factor));
  state.panX = mx - (mx - state.panX) * (newZoom / state.zoom);
  state.panY = my - (my - state.panY) * (newZoom / state.zoom);
  state.zoom = newZoom;
  draw();
}}, {{ passive: false }});

// Wire controls
function bindSlider(id, valId, key) {{
  const el = document.getElementById(id);
  const vEl = document.getElementById(valId);
  el.addEventListener("input", () => {{
    state.weights[key] = parseFloat(el.value);
    vEl.textContent = state.weights[key].toFixed(2);
    refreshAll(true);
  }});
}}
bindSlider("wDwa", "wDwaVal", "dwa");
bindSlider("wIwa", "wIwaVal", "iwa");
bindSlider("wSw", "wSwVal", "sw");
bindSlider("wCur", "wCurVal", "curated");

function applyPreset(w) {{
  state.weights = {{ ...w }};
  document.getElementById("wDwa").value = w.dwa; document.getElementById("wDwaVal").textContent = w.dwa.toFixed(2);
  document.getElementById("wIwa").value = w.iwa; document.getElementById("wIwaVal").textContent = w.iwa.toFixed(2);
  document.getElementById("wSw").value = w.sw; document.getElementById("wSwVal").textContent = w.sw.toFixed(2);
  document.getElementById("wCur").value = w.curated; document.getElementById("wCurVal").textContent = w.curated.toFixed(2);
  refreshAll(true);
}}

document.getElementById("presetBalanced").onclick = () => applyPreset({{ dwa: 0.35, iwa: 0.30, sw: 0.25, curated: 0.10 }});
document.getElementById("presetActivity").onclick = () => applyPreset({{ dwa: 0.55, iwa: 0.45, sw: 0.0, curated: 0.0 }});
document.getElementById("presetSoftware").onclick = () => applyPreset({{ dwa: 0.0, iwa: 0.0, sw: 1.0, curated: 0.0 }});
document.getElementById("resetLayout").onclick = () => {{
  state.panX = 0; state.panY = 0; state.zoom = 1;
  initPositions();
  stepSimulation(90);
  draw();
}};

function updateFilterButtons() {{
  document.querySelectorAll(".filter-btn").forEach(btn => {{
    const active = btn.dataset.filter === state.filter;
    btn.style.background = active ? "var(--primary)" : "transparent";
    btn.style.color = active ? "var(--primary-foreground)" : "var(--foreground)";
  }});
}}
document.querySelectorAll(".filter-btn").forEach(btn => {{
  btn.addEventListener("click", () => {{
    state.filter = btn.dataset.filter;
    updateFilterButtons();
    refreshAll(true);
  }});
}});

document.getElementById("requireActivity").addEventListener("change", e => {{
  state.requireActivity = e.target.checked;
  refreshAll(true);
}});
document.getElementById("showPeers").addEventListener("change", e => {{
  state.showPeers = e.target.checked;
  refreshAll(true);
}});
document.getElementById("searchBox").addEventListener("input", e => {{
  state.search = e.target.value;
  refreshAll(false);
}});

window.addEventListener("resize", () => draw());
window.addEventListener("themechange", () => draw());

// Boot
updateFilterButtons();
initPositions();
stepSimulation(120);
refreshAll(false);
</script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a multi-layer O*NET exploration subgraph.")
    parser.add_argument("query", help="O*NET-SOC code (e.g. 15-2051.00) or title substring.")
    parser.add_argument("--top", type=int, default=40, help="Target number of neighbor nodes (default 40).")
    parser.add_argument("--out-dir", type=Path, default=TOPIC_DIR / "explorations")
    args = parser.parse_args()

    if not DB_PATH.exists():
        raise SystemExit(
            f"Database not found at {DB_PATH}. Run python3 research/onet/scripts/fetch_onet.py first."
        )

    conn = sqlite3.connect(DB_PATH)
    code, title, _ = resolve_occupation(conn, args.query)
    graph = build_subgraph_data(conn, code, top_k=args.top)
    conn.close()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    base = f"{slugify(title)}_{code}_subgraph"

    json_path = args.out_dir / f"{base}.json"
    md_path = args.out_dir / f"{base}.md"
    html_path = args.out_dir / f"{base}.html"

    json_path.write_text(json.dumps(graph, indent=2), encoding="utf-8")
    md_path.write_text(render_markdown(graph), encoding="utf-8")
    html_path.write_text(render_standalone_html(graph, for_antigravity_artifact=False), encoding="utf-8")

    print(f"[wrote] {json_path}")
    print(f"[wrote] {md_path}")
    print(f"[wrote] {html_path}")
    print(
        f"[summary] {graph['meta']['node_count']} nodes, "
        f"{graph['meta']['ego_edge_count']} ego edges, "
        f"{graph['meta']['peer_edge_count']} peer edges"
    )


if __name__ == "__main__":
    main()
