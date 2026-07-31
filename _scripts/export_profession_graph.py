#!/usr/bin/env python3
"""Export the CRM's profession network as a replace-in-place HTML file."""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

try:
    from .crm_database import DEFAULT_DB, open_db
except ImportError:
    from crm_database import DEFAULT_DB, open_db


OUTPUT_PATH = Path(__file__).resolve().parent.parent / "exports" / "profession-network.html"

_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Founders & executives", (r"\bfounder\b", r"\bco-founder\b", r"\bceo\b", r"\bchief executive\b", r"\bpresident\b")),
    ("Investors", (r"\binvestor\b", r"\bventure capital\b", r"\bprivate equity\b", r"\bangel\b")),
    ("Sales & business development", (r"\bsales\b", r"\bbusiness development\b", r"\bpartnerships?\b", r"\baccount executive\b")),
    ("Marketing & communications", (r"\bmarketing\b", r"\bcommunications?\b", r"\bpublic relations\b", r"\bbrand\b")),
    ("Engineering & technology", (r"\bengineer\b", r"\bdeveloper\b", r"\bsoftware\b", r"\bmachine learning\b", r"\bdata scientist\b", r"\barchitect\b")),
    ("Product", (r"\bproduct\b", r"\bproduct manager\b")),
    ("Design", (r"\bdesigner\b", r"\bdesign\b", r"\bux\b", r"\bui\b")),
    ("Recruiting & HR", (r"\brecruit", r"\bhuman resources\b", r"\bpeople operations\b", r"\btalent\b")),
    ("Operations", (r"\boperations?\b", r"\bchief operating\b", r"\bprogram manager\b", r"\bproject manager\b")),
    ("Finance & legal", (r"\bfinance\b", r"\bfinancial\b", r"\baccountant\b", r"\blawyer\b", r"\blegal\b")),
    ("Research & academia", (r"\bresearch", r"\bprofessor\b", r"\bacademic\b", r"\bscientist\b")),
    ("Consulting", (r"\bconsult", r"\badvisor\b", r"\bfreelance\b")),
)


def profession_group(role_function: str, position: str) -> str:
    """Prefer the existing enrichment taxonomy, then classify title text."""
    role = role_function.strip().casefold()
    known = {
        "founder": "Founders & executives", "executive": "Founders & executives",
        "investor": "Investors", "sales_bd": "Sales & business development",
        "marketing": "Marketing & communications", "engineering": "Engineering & technology",
        "product": "Product", "design": "Design", "recruiting_hr": "Recruiting & HR",
        "operations": "Operations", "finance": "Finance & legal",
        "academia_research": "Research & academia", "consulting_freelance": "Consulting",
    }
    if role in known:
        return known[role]
    text = position.casefold()
    for label, patterns in _RULES:
        if any(re.search(pattern, text) for pattern in patterns):
            return label
    return "Other / unknown"


def build_network(conn) -> dict:
    contacts = conn.execute(
        "SELECT id, name, source_position, role_function, seniority, enrichment_status FROM contacts ORDER BY name"
    ).fetchall()
    group_by_contact: dict[int, str] = {}
    nodes: dict[str, dict] = defaultdict(lambda: {"count": 0, "seniority": Counter(), "examples": []})
    for contact_id, name, position, role_function, seniority, status in contacts:
        group = profession_group(role_function or "", position or "")
        group_by_contact[contact_id] = group
        node = nodes[group]
        node["count"] += 1
        if seniority:
            node["seniority"][seniority] += 1
        if position and len(node["examples"]) < 8:
            node["examples"].append({"name": name, "position": position, "status": status or ""})

    company_groups: dict[int, set[str]] = defaultdict(set)
    for contact_id, company_id in conn.execute("SELECT contact_id, company_id FROM contact_companies WHERE is_current=1"):
        if contact_id in group_by_contact:
            company_groups[company_id].add(group_by_contact[contact_id])
    edge_counts: Counter[tuple[str, str]] = Counter()
    for groups in company_groups.values():
        ordered = sorted(groups)
        for left_index, left in enumerate(ordered):
            for right in ordered[left_index + 1:]:
                edge_counts[(left, right)] += 1

    interaction_counts = Counter(group_by_contact[row[0]] for row in conn.execute("SELECT contact_id FROM interactions WHERE contact_id IS NOT NULL") if row[0] in group_by_contact)
    for group, count in interaction_counts.items():
        nodes[group]["interactions"] = count
    for group in nodes:
        nodes[group].setdefault("interactions", 0)

    return {
        "nodes": [
            {"id": group, "count": value["count"], "interactions": value["interactions"],
             "seniority": value["seniority"].most_common(), "examples": value["examples"]}
            for group, value in sorted(nodes.items(), key=lambda item: (-item[1]["count"], item[0]))
        ],
        "edges": [{"source": left, "target": right, "shared_companies": weight} for (left, right), weight in edge_counts.most_common()],
        "metadata": {"contact_count": len(contacts), "company_count": len(company_groups), "interaction_count": sum(interaction_counts.values())},
    }


def render_html(network: dict) -> str:
    payload = json.dumps(network, ensure_ascii=False).replace("</", "<\\/")
    title = "CRM profession network"
    return """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>CRM profession network</title>
<style>
body{font:14px system-ui,sans-serif;margin:0;color:#17202a;background:#f7f5f0}main{max-width:1400px;margin:auto;padding:24px}h1{margin:0 0 4px}p{color:#52606d}.toolbar{display:flex;gap:16px;align-items:center;margin:18px 0;flex-wrap:wrap}.card{background:white;border:1px solid #d8d3c8;border-radius:10px;padding:12px}svg{width:100%;height:680px;background:#fff;border:1px solid #d8d3c8;border-radius:10px}.edge{stroke:#b8b1a5;stroke-opacity:.45}.node{cursor:pointer;stroke:#fff;stroke-width:2}.label{font-size:12px;pointer-events:none}.detail{margin-top:16px;min-height:80px}.muted{color:#6b7280}table{border-collapse:collapse;width:100%;margin-top:8px}td,th{text-align:left;padding:5px;border-bottom:1px solid #eee}
</style></head><body><main><h1>CRM profession network</h1><p id="meta"></p><div class="toolbar card"><label>Minimum contacts <input id="minimum" type="number" min="1" value="1"></label><label><input id="showEdges" type="checkbox" checked> show shared-company edges</label><button id="reset">reset</button></div><svg id="graph" viewBox="0 0 1200 680" role="img" aria-label="Profession network graph"></svg><section id="detail" class="detail card"><span class="muted">Click a profession node for details.</span></section></main>
<script>const DATA=__PAYLOAD__;const svg=document.getElementById('graph');const NS='http://www.w3.org/2000/svg';const colors=['#315c72','#a35d3d','#6f7d4d','#8b5e83','#c08a3e','#527a68','#8e4d4d','#5a6b9a','#707070','#a06b4e'];
function el(tag,attrs){const x=document.createElementNS(NS,tag);for(const [k,v] of Object.entries(attrs||{}))x.setAttribute(k,v);return x}
function draw(){svg.replaceChildren();const min=+document.getElementById('minimum').value||1;const visible=DATA.nodes.filter(n=>n.count>=min);const ids=new Set(visible.map(n=>n.id));const pos={};const cx=600,cy=335,rx=430,ry=245;visible.forEach((n,i)=>{const a=-Math.PI/2+i*2*Math.PI/visible.length;pos[n.id]=[cx+rx*Math.cos(a),cy+ry*Math.sin(a)]});if(document.getElementById('showEdges').checked)DATA.edges.filter(e=>ids.has(e.source)&&ids.has(e.target)).forEach(e=>{const a=pos[e.source],b=pos[e.target];svg.append(el('line',{x1:a[0],y1:a[1],x2:b[0],y2:b[1],class:'edge','stroke-width':Math.min(10,1+e.shared_companies/2)}))});visible.forEach((n,i)=>{const [x,y]=pos[n.id],r=10+Math.sqrt(n.count)*2.2,g=el('g');const c=el('circle',{cx:x,cy:y,r,class:'node',fill:colors[i%colors.length]});c.onclick=()=>detail(n);g.append(c);const t=el('text',{x:x,y:y+r+16,'text-anchor':'middle',class:'label'});t.textContent=n.id+' ('+n.count+')';g.append(t);svg.append(g)});document.getElementById('meta').textContent=DATA.metadata.contact_count+' contacts · '+visible.length+' profession groups shown · '+DATA.metadata.company_count+' companies · '+DATA.metadata.interaction_count+' interactions';}
function detail(n){const seniority=n.seniority.map(x=>x[0]+': '+x[1]).join(' · ')||'not classified';const rows=n.examples.map(x=>'<tr><td>'+esc(x.name)+'</td><td>'+esc(x.position)+'</td></tr>').join('');document.getElementById('detail').innerHTML='<h2>'+esc(n.id)+'</h2><p>'+n.count+' contacts · '+n.interactions+' interactions · '+esc(seniority)+'</p><table><tr><th>Name</th><th>Title</th></tr>'+rows+'</table>'}function esc(s){return String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}document.getElementById('minimum').oninput=draw;document.getElementById('showEdges').onchange=draw;document.getElementById('reset').onclick=()=>{document.getElementById('minimum').value=1;document.getElementById('showEdges').checked=true;draw()};draw();</script></body></html>""".replace("__PAYLOAD__", payload)


def export_graph(db: Path, output: Path) -> Path:
    conn = open_db(db)
    network = build_network(conn)
    conn.close()
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{output.name}.", suffix=".tmp", dir=output.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(render_html(network))
        os.replace(temporary, output)
    except Exception:
        Path(temporary).unlink(missing_ok=True)
        raise
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args()
    print(export_graph(args.db, args.output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
