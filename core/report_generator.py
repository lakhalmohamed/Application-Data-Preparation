"""
Module: core/report_generator.py
Description: Generates comprehensive, executive data preparation reports in HTML, Markdown, and Word,
             distinguishing executed actions from proposed recommendations with detailed explanations.
"""

from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional
import html
import re


def _normalize_dict_item(item):
    """Ensure report items are converted to standard dictionaries."""
    if hasattr(item, "to_dict"):
        return item.to_dict()
    if isinstance(item, dict):
        return item
    return {
        "timestamp": str(getattr(item, "timestamp", "")),
        "operation": str(getattr(item, "op_type", getattr(item, "operation", "Opération"))),
        "column": str(getattr(item, "column", "[Global]")),
        "strategy": str(getattr(item, "strategy", "")),
        "details": str(getattr(item, "details", "")),
        "params": getattr(item, "params", {}) or {}
    }

_REPORT_LOGO = """<svg viewBox="0 0 48 48" width="44" height="44" aria-hidden="true"><defs><linearGradient id="lg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#22d3ee"/><stop offset=".5" stop-color="#6366f1"/><stop offset="1" stop-color="#d946ef"/></linearGradient></defs><rect width="48" height="48" rx="13" fill="url(#lg)"/><path d="M12 33 L19 17 L25 27 L30 20 L36 33" fill="none" stroke="#fff" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/><circle cx="36" cy="14" r="3" fill="#fff"/></svg>"""

_REPORT_CSS = """
:root{--bg:#f6f7fb;--surface:#fff;--surface-2:#f1f3f9;--text:#0f172a;--muted:#64748b;--line:#e4e7f0;--brand:#6366f1;--cyan:#06b6d4;--pink:#d946ef;--ok:#16a34a;--warn:#d97706;--bad:#dc2626;--grad:linear-gradient(135deg,#22d3ee,#6366f1 50%,#d946ef);--shadow:0 1px 2px rgba(15,23,42,.04),0 8px 24px -12px rgba(15,23,42,.12)}
[data-theme=dark]{--bg:#05070f;--surface:#0b1020;--surface-2:#10172b;--text:#e6f1ff;--muted:#8fa0bf;--line:#1c2742;--brand:#818cf8;--shadow:0 0 0 1px rgba(34,211,238,.06),0 12px 30px -16px rgba(0,0,0,.8)}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;font-family:Inter,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;background:var(--bg);color:var(--text);line-height:1.55;font-size:14px;-webkit-font-smoothing:antialiased}
[data-theme=dark] body{background-image:linear-gradient(rgba(34,211,238,.04) 1px,transparent 1px),linear-gradient(90deg,rgba(34,211,238,.04) 1px,transparent 1px);background-size:44px 44px}
a{color:inherit}
.hero{position:relative;overflow:hidden;color:#fff;background:#0b1020;padding:40px 48px 92px}
.hero:before{content:"";position:absolute;inset:0;background:radial-gradient(40rem 22rem at 90% -20%,rgba(217,70,239,.45),transparent 60%),radial-gradient(36rem 22rem at 0% 0%,rgba(34,211,238,.35),transparent 60%);pointer-events:none}
.hero:after{content:"";position:absolute;inset:0;background-image:linear-gradient(rgba(255,255,255,.05) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.05) 1px,transparent 1px);background-size:40px 40px;mask-image:linear-gradient(#000,transparent);pointer-events:none}
.hero-inner{position:relative;z-index:1;max-width:1200px;margin:0 auto}
.brand{display:flex;align-items:center;gap:12px;font-weight:700;letter-spacing:-.01em;font-size:18px}
.brand small{display:block;font-size:10.5px;letter-spacing:.22em;text-transform:uppercase;opacity:.6;font-weight:600}
.hero h1{font-size:34px;line-height:1.15;margin:28px 0 10px;letter-spacing:-.02em;max-width:780px}
.hero h1 span{background:linear-gradient(90deg,#67e8f9,#a5b4fc,#f0abfc);-webkit-background-clip:text;background-clip:text;color:transparent}
.hero-meta{display:flex;flex-wrap:wrap;gap:8px;margin-top:18px}
.chip{display:inline-flex;align-items:center;gap:6px;padding:5px 11px;border-radius:999px;font-size:12px;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.14);font-family:"JetBrains Mono",Consolas,monospace}
.actions{position:absolute;right:0;top:0;display:flex;gap:8px}
.btn{cursor:pointer;border:1px solid rgba(255,255,255,.2);background:rgba(255,255,255,.08);color:#fff;border-radius:10px;padding:8px 14px;font:600 12.5px Inter,sans-serif;backdrop-filter:blur(8px)}
.btn:hover{background:rgba(255,255,255,.16)}
.wrap{max-width:1200px;margin:-64px auto 0;padding:0 24px 48px;position:relative;z-index:2}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:14px;margin-bottom:22px}
.kpi{background:var(--surface);border:1px solid var(--line);border-radius:16px;padding:16px 18px;box-shadow:var(--shadow);position:relative;overflow:hidden}
.kpi:before{content:"";position:absolute;left:0;right:0;top:0;height:3px;background:var(--grad)}
.kpi-title{font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.08em;font-weight:600}
.kpi-value{font-size:24px;font-weight:700;margin-top:6px;letter-spacing:-.01em}
.kpi-sub{font-size:12px;color:var(--muted);font-family:"JetBrains Mono",Consolas,monospace}
.score{display:flex;align-items:center;gap:14px}
.ring{--p:0;width:58px;height:58px;border-radius:50%;background:conic-gradient(var(--c,#6366f1) calc(var(--p)*1%),var(--surface-2) 0);display:grid;place-items:center;flex:none}
.ring b{width:44px;height:44px;border-radius:50%;background:var(--surface);display:grid;place-items:center;font-size:14px}
.toc{position:sticky;top:0;z-index:5;display:flex;gap:6px;overflow-x:auto;padding:10px;margin-bottom:22px;background:color-mix(in srgb,var(--surface) 85%,transparent);backdrop-filter:blur(12px);border:1px solid var(--line);border-radius:14px;box-shadow:var(--shadow)}
.toc a{white-space:nowrap;text-decoration:none;font-size:12.5px;font-weight:600;color:var(--muted);padding:7px 12px;border-radius:9px}
.toc a:hover,.toc a.active{color:var(--text);background:var(--surface-2)}
.toc a.active{box-shadow:inset 0 0 0 1px var(--line)}
.grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:18px;margin-bottom:22px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:18px;margin-bottom:22px;box-shadow:var(--shadow);overflow:hidden;scroll-margin-top:80px}
.grid2 .card{margin-bottom:0}
.card-header{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:16px 20px;border-bottom:1px solid var(--line)}
.card-header h2{margin:0;font-size:16px;letter-spacing:-.01em;display:flex;align-items:center;gap:10px}
.num{display:inline-grid;place-items:center;width:26px;height:26px;border-radius:8px;background:var(--grad);color:#fff;font-size:12px;font-weight:700}
.card-body{padding:20px}.flush{padding:0;overflow-x:auto}
.search{border:1px solid var(--line);background:var(--surface-2);color:var(--text);border-radius:9px;padding:7px 11px;font:13px Inter,sans-serif;min-width:200px}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{padding:11px 16px;text-align:left;border-bottom:1px solid var(--line);vertical-align:top}
th{position:sticky;top:0;background:var(--surface-2);color:var(--muted);font-weight:600;font-size:11px;text-transform:uppercase;letter-spacing:.06em;white-space:nowrap}
tbody tr:hover{background:var(--surface-2)}tbody tr:last-child td{border-bottom:0}
td small{color:var(--muted)}td ul{margin:6px 0;padding-left:18px}
.badge{display:inline-block;padding:3px 9px;border-radius:999px;font-size:11px;font-weight:600;white-space:nowrap}
.badge-conf-élevée,.badge-success{background:rgba(22,163,74,.12);color:#15803d}
.badge-conf-moyenne{background:rgba(234,179,8,.15);color:#a16207}
.badge-conf-faible,.badge-danger{background:rgba(220,38,38,.12);color:#b91c1c}
.badge-warning{background:rgba(234,88,12,.12);color:#c2410c}
.badge-info{background:rgba(99,102,241,.12);color:#4f46e5}
[data-theme=dark] .badge-conf-élevée,[data-theme=dark] .badge-success{color:#4ade80}
[data-theme=dark] .badge-conf-moyenne{color:#facc15}
[data-theme=dark] .badge-conf-faible,[data-theme=dark] .badge-danger{color:#f87171}
[data-theme=dark] .badge-warning{color:#fb923c}
[data-theme=dark] .badge-info{color:#a5b4fc}
code{background:var(--surface-2);padding:2px 7px;border-radius:6px;font:12px "JetBrains Mono",Consolas,monospace;color:var(--pink);border:1px solid var(--line)}
.bars{display:flex;flex-direction:column;gap:10px}
.bar-row{display:grid;grid-template-columns:minmax(90px,150px) 1fr 74px;gap:12px;align-items:center;font-size:12.5px}
.bar-row .lbl{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:600}
.bar-row .val{text-align:right;color:var(--muted);font-family:"JetBrains Mono",Consolas,monospace;font-size:12px}
.track{height:10px;border-radius:999px;background:var(--surface-2);overflow:hidden}
.fill{height:100%;border-radius:999px;background:var(--grad)}
.fill.alt{background:linear-gradient(90deg,#94a3b8,#64748b)}
.empty{color:var(--muted);font-style:italic}
.cfg{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin-bottom:18px}
.cfg div{background:var(--surface-2);border:1px solid var(--line);border-radius:12px;padding:12px 14px}
.cfg span{display:block;font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.07em;font-weight:600}
.cfg b{display:block;margin-top:4px;font-size:14px}
h3{font-size:14px;margin:22px 0 12px;letter-spacing:-.01em}
.alert{padding:13px 16px;border-radius:12px;font-size:13.5px;margin-top:16px;border:1px solid}
.alert ul{margin:6px 0 0;padding-left:20px}
.alert-danger{background:rgba(220,38,38,.07);border-color:rgba(220,38,38,.3);color:#b91c1c}
.alert-success{background:rgba(22,163,74,.07);border-color:rgba(22,163,74,.3);color:#15803d}
[data-theme=dark] .alert-danger{color:#fca5a5}[data-theme=dark] .alert-success{color:#86efac}
.metric-mean{font:700 15px "JetBrains Mono",Consolas,monospace}
.folds{display:flex;gap:4px;align-items:flex-end;height:28px}
.folds i{display:block;width:10px;border-radius:3px 3px 0 0;background:var(--grad);opacity:.85}
.models{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px}
.model{border:1px solid var(--line);border-radius:12px;padding:12px 14px;background:var(--surface-2)}
.model b{display:block}.model small{color:var(--muted)}
.footer{text-align:center;color:var(--muted);font-size:12px;margin-top:30px}
.footer .brand{justify-content:center;font-size:14px;color:var(--text);margin-bottom:6px}
@media (max-width:720px){.hero{padding:28px 20px 84px}.hero h1{font-size:26px}.actions{position:static;margin-top:16px}.wrap{padding:0 12px 32px}}
@media print{.toc,.actions,.search{display:none!important}body{background:#fff!important;font-size:12px}.hero{-webkit-print-color-adjust:exact;print-color-adjust:exact;padding-bottom:40px}.wrap{margin-top:16px}.card,.kpi{box-shadow:none;break-inside:avoid}th{position:static}}
"""

_REPORT_JS = """
(function(){
  var root=document.documentElement, key='adp-report-theme';
  var saved=localStorage.getItem(key); if(saved){root.dataset.theme=saved;}
  var t=document.getElementById('theme-toggle');
  function label(){t.textContent=root.dataset.theme==='dark'?'\\u2600 Clair':'\\u263E Sombre';}
  if(t){label();t.onclick=function(){root.dataset.theme=root.dataset.theme==='dark'?'light':'dark';localStorage.setItem(key,root.dataset.theme);label();};}
  var p=document.getElementById('print-btn'); if(p){p.onclick=function(){window.print();};}
  document.querySelectorAll('input[data-filter]').forEach(function(inp){
    inp.addEventListener('input',function(){
      var q=inp.value.toLowerCase();
      document.querySelectorAll('#'+inp.dataset.filter+' tbody tr').forEach(function(tr){tr.style.display=tr.textContent.toLowerCase().indexOf(q)>-1?'':'none';});
    });
  });
  var links=[].slice.call(document.querySelectorAll('.toc a'));
  if('IntersectionObserver' in window){
    var io=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){links.forEach(function(a){a.classList.toggle('active',a.getAttribute('href')==='#'+e.target.id);});}});},{rootMargin:'-30% 0px -60% 0px'});
    links.forEach(function(a){var s=document.querySelector(a.getAttribute('href'));if(s)io.observe(s);});
  }
})();
"""


class ReportGenerator:
    """Generates detailed Data Preparation Audit & Workflow Reports."""

    def __init__(self, output_dir: str = "reports"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _split_shapes(ml_prep_results: Dict[str, Any]):
        """Train/test shapes from fitted results (DataFrames) or API session metadata (shapes)."""
        if "X_train" in ml_prep_results:
            return ml_prep_results["X_train"].shape, ml_prep_results["X_test"].shape
        return ml_prep_results.get("X_train_shape", ("?", "?")), ml_prep_results.get("X_test_shape", ("?", "?"))

    @staticmethod
    def _ml_validation_lines(ml_prep_results: Dict[str, Any]) -> List[str]:
        """Human-readable SMOTE / cross-validation summary lines ("Label : value")."""
        lines = []
        res = ml_prep_results.get("resampling_info") or {}
        if res.get("applied"):
            lines.append(
                f"Rééchantillonnage SMOTE (train uniquement) : {res.get('class_counts_before')} → "
                f"{res.get('class_counts_after')} (+{res.get('n_synthetic_samples')} exemples synthétiques)"
            )
        elif res.get("method") == "smote":
            lines.append(f"Rééchantillonnage SMOTE : non appliqué ({res.get('reason', 'N/A')})")
        cv = ml_prep_results.get("cv_results")
        if cv:
            if cv.get("error"):
                lines.append(f"Validation croisée : échec ({cv['error']})")
            else:
                scores = ", ".join(f"{k} = {v['mean']} ± {v['std']}" for k, v in cv.get("metrics", {}).items())
                lines.append(f"Validation croisée : {cv['n_folds']} plis {cv['splitter']} ({cv['model']}) — {scores}")
        return lines

    def generate_html_report(
        self,
        metadata: Dict[str, Any],
        analysis_results: Dict[str, Any],
        cleaning_history: List[Dict[str, Any]],
        created_features: List[Dict[str, Any]],
        ml_prep_results: Optional[Dict[str, Any]] = None,
        filename: str = "rapport_preparation.html",
        comparison: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Generates a standalone, beautifully styled HTML report.
        """
        cleaning_history = [_normalize_dict_item(x) for x in (cleaning_history or [])]
        created_features = [_normalize_dict_item(x) for x in (created_features or [])]
        now_str = datetime.now().strftime("%d/%m/%Y à %H:%M:%S")
        summary = analysis_results.get("summary", {})
        profiles = analysis_results.get("profiles", {})
        global_issues = analysis_results.get("global_issues", [])

        # Build Profiles Rows with detailed explanations
        profiles_rows_html = []
        for col, prof in profiles.items():
            conf_badge = f'<span class="badge badge-conf-{prof["confidence"].lower()}">{prof["confidence"]}</span>'
            stats = prof["stats"]
            issues_summary = ", ".join([i["issue"] for i in prof["issues"]]) if prof["issues"] else "Aucun problème"
            recs_summary = ", ".join([r["action"] for r in prof["recommendations"]]) if prof["recommendations"] else "Conserver tel quel"
            
            # Detailed explanation for type detection
            type_explanation = prof.get("meta", {}).get("reason", "Analyse statistique des valeurs")
            
            # Detailed explanation for recommendations
            recs_explanation = ""
            if prof["recommendations"]:
                recs_explanation = "<ul style='margin: 5px 0; padding-left: 20px;'>"
                for rec in prof["recommendations"]:
                    recs_explanation += f"<li><strong>{html.escape(rec['action'])}</strong> : {html.escape(rec.get('justification', 'Amélioration de la qualité des données'))}</li>"
                recs_explanation += "</ul>"

            row = f"""
            <tr>
                <td><strong>{html.escape(col)}</strong></td>
                <td>{html.escape(prof["detected_type"])}<br><small style="color: #64748b; font-size: 11px;">{html.escape(type_explanation)}</small></td>
                <td>{conf_badge}</td>
                <td>{stats.get("missing_count", 0)} ({stats.get("missing_pct", 0)}%)</td>
                <td>{stats.get("unique_count", 0)} ({stats.get("unique_pct", 0)}%)</td>
                <td><small>{html.escape(issues_summary)}</small></td>
                <td><small>{html.escape(recs_summary)}{recs_explanation}</small></td>
            </tr>
            """
            profiles_rows_html.append(row)

        # Build Global Issues Rows
        issues_rows_html = []
        for issue in global_issues:
            sev = issue.get("severity", "Moyenne")
            sev_class = {
                "Critique": "badge-danger",
                "Élevée": "badge-warning",
                "Moyenne": "badge-info",
                "Faible": "badge-success"
            }.get(sev, "badge-info")

            status = issue.get("status", "À traiter")
            status_class = "badge-success" if status == "Corrigé" else "badge-warning"

            row = f"""
            <tr>
                <td><strong>{html.escape(str(issue.get("variable", "")))}</strong></td>
                <td>{html.escape(str(issue.get("issue", "")))}</td>
                <td><span class="badge {sev_class}">{html.escape(sev)}</span></td>
                <td>{issue.get("affected_count", 0)} ({issue.get("affected_pct", 0)}%)</td>
                <td>{html.escape(str(issue.get("action", "")))}</td>
                <td><small>{html.escape(str(issue.get("justification", "")))}</small></td>
                <td><span class="badge {status_class}">{html.escape(status)}</span></td>
            </tr>
            """
            issues_rows_html.append(row)

        # Build Cleaning History Rows with detailed explanations
        history_rows_html = []
        if cleaning_history:
            for item in cleaning_history:
                operation = item.get("operation", "")
                strategy = item.get("strategy", "")
                details = item.get("details", "")
                
                # Detailed explanation for each cleaning operation
                explanation = ""
                if "imputation" in operation.lower():
                    explanation = f"Remplacement des valeurs manquantes par {strategy} pour préserver la distribution des données et éviter les biais."
                elif "outlier" in operation.lower():
                    explanation = f"Traitement des valeurs aberrantes ({strategy}) pour réduire l'impact des points extrêmes sur les modèles."
                elif "duplicate" in operation.lower():
                    explanation = "Suppression des lignes dupliquées pour éviter le sur-apprentissage sur des observations identiques."
                elif "text" in operation.lower():
                    explanation = "Normalisation du texte (espaces, casse) pour une meilleure cohérence des données catégorielles."
                
                row = f"""
                <tr>
                    <td><small>{html.escape(item.get("timestamp", ""))}</small></td>
                    <td><strong>{html.escape(operation)}</strong></td>
                    <td><code>{html.escape(item.get("column", ""))}</code></td>
                    <td>{html.escape(strategy)}</td>
                    <td>{html.escape(details)}<br><small style="color: #64748b;">{html.escape(explanation)}</small></td>
                </tr>
                """
                history_rows_html.append(row)
        else:
            history_rows_html.append("<tr><td colspan='5'><em>Aucune opération de nettoyage manuelle n'a été exécutée.</em></td></tr>")

        # Build Created Features Rows
        feat_rows_html = []
        if created_features:
            for feat in created_features:
                cols = ", ".join(feat.get("created_columns", []))
                row = f"""
                <tr>
                    <td><span class="badge badge-info">{html.escape(feat.get("type", ""))}</span></td>
                    <td><code>{html.escape(feat.get("source_column", ""))}</code></td>
                    <td><strong>{html.escape(cols)}</strong></td>
                    <td><small>{html.escape(feat.get("justification", ""))}</small></td>
                </tr>
                """
                feat_rows_html.append(row)
        else:
            feat_rows_html.append("<tr><td colspan='4'><em>Aucune nouvelle caractéristique créée.</em></td></tr>")

        esc = lambda v: html.escape(str(v))

        def bar_rows(items, fmt, alt=False):
            """items: list of (label, value, pct 0-100)."""
            if not items:
                return "<p class='empty'>Aucune donnée.</p>"
            rows = "".join(
                f"<div class='bar-row'><span class='lbl' title='{esc(lbl)}'>{esc(lbl)}</span>"
                f"<div class='track'><div class='fill{' alt' if alt else ''}' style='width:{max(min(pct, 100), 0.8 if val else 0):.1f}%'></div></div>"
                f"<span class='val'>{fmt(val)}</span></div>"
                for lbl, val, pct in items
            )
            return f"<div class='bars'>{rows}</div>"

        # Overview charts
        missing_items = sorted(
            ((col, p["stats"].get("missing_count", 0), p["stats"].get("missing_pct", 0)) for col, p in profiles.items()),
            key=lambda x: -x[1]
        )
        missing_items = [m for m in missing_items if m[1] > 0][:12]
        missing_chart = bar_rows(missing_items, lambda v: f"{v}") if missing_items else "<p class='alert alert-success'>Aucune valeur manquante détectée.</p>"
        type_counts = summary.get("type_counts") or {}
        n_cols = max(sum(type_counts.values()), 1)
        type_chart = bar_rows([(t, c, c / n_cols * 100) for t, c in sorted(type_counts.items(), key=lambda x: -x[1])], lambda v: f"{v} col.")

        n_rows = metadata.get("rows", summary.get("rows", 0)) or 0
        n_cols_meta = metadata.get("cols", summary.get("cols", 0)) or 0
        total_cells = summary.get("total_cells") or (n_rows * n_cols_meta) or 1
        missing_cells = summary.get("total_missing_cells", 0)
        completeness = max(0.0, 100 - missing_cells / total_cells * 100)
        completeness_color = "#16a34a" if completeness >= 95 else "#d97706" if completeness >= 80 else "#dc2626"
        open_issues = sum(1 for i in global_issues if i.get("status", "À traiter") != "Corrigé")

        # ML section
        ml_section_html = "<p class='empty'>Aucune pipeline Machine Learning n'a encore été configurée.</p>"
        if ml_prep_results:
            mode = ml_prep_results.get("mode", "supervised")
            supervised = mode == "supervised"
            cfg = [("Mode", "Supervisé" if supervised else "Non supervisé"),
                   ("Tâche", ml_prep_results.get("task_type", "N/A"))]
            if supervised:
                train_shape, test_shape = self._split_shapes(ml_prep_results)
                cfg += [("Variable cible", ml_prep_results.get("target_col", "N/A")),
                        ("Split", f"{ml_prep_results.get('split_strategy', 'N/A')} · test {int(ml_prep_results.get('test_size', 0.2) * 100)}%"),
                        ("Train", f"{train_shape[0]} × {train_shape[1]}"),
                        ("Test", f"{test_shape[0]} × {test_shape[1]}")]
            else:
                X_prep = ml_prep_results.get("X_prepared")
                shape = X_prep.shape if X_prep is not None else ml_prep_results.get("X_prepared_shape")
                if shape is not None:
                    cfg.append(("Données préparées", f"{shape[0]} × {shape[1]}"))
            cfg += [("Mise à l'échelle", str(ml_prep_results.get("numeric_scaler", "N/A")).capitalize()),
                    ("Encodage catégoriel", str(ml_prep_results.get("categorical_encoder", "N/A")).capitalize()),
                    ("Variables en sortie", len(ml_prep_results.get("feature_names_out") or []))]
            cfg_html = "".join(f"<div><span>{esc(k)}</span><b>{esc(v)}</b></div>" for k, v in cfg)

            parts = [f"<div class='cfg'>{cfg_html}</div>"]

            imb = ml_prep_results.get("imbalance_info") or {}
            if imb.get("class_counts"):
                total = max(sum(imb["class_counts"].values()), 1)
                parts.append("<h3>Distribution de la cible</h3>" + bar_rows(
                    [(k, v, v / total * 100) for k, v in imb["class_counts"].items()],
                    lambda v: f"{v} ({v / total * 100:.1f}%)"))
                if str(imb.get("is_imbalanced")) == "True" and imb.get("warning"):
                    parts.append(f"<p><small>{esc(imb['warning'])}</small></p>")

            res = ml_prep_results.get("resampling_info") or {}
            if res.get("applied"):
                before, after = res.get("class_counts_before") or {}, res.get("class_counts_after") or {}
                peak = max(list(before.values()) + list(after.values()) + [1])
                rows = []
                for cls in after:
                    rows.append((f"Classe {cls} · avant", before.get(cls, 0), before.get(cls, 0) / peak * 100, True))
                    rows.append((f"Classe {cls} · après", after[cls], after[cls] / peak * 100, False))
                bars = "".join(
                    f"<div class='bar-row'><span class='lbl'>{esc(l)}</span><div class='track'><div class='fill{' alt' if a else ''}' style='width:{p:.1f}%'></div></div><span class='val'>{v}</span></div>"
                    for l, v, p, a in rows)
                parts.append(f"<h3>Rééchantillonnage SMOTE (train uniquement)</h3><div class='bars'>{bars}</div>"
                             f"<p><small>+{esc(res.get('n_synthetic_samples', 0))} exemples synthétiques (k = {esc(res.get('k_neighbors', 5))}). Le jeu de test n'est jamais rééchantillonné.</small></p>")
            elif res.get("method") == "smote":
                parts.append(f"<h3>Rééchantillonnage SMOTE</h3><p class='empty'>Non appliqué : {esc(res.get('reason', 'N/A'))}</p>")

            cv = ml_prep_results.get("cv_results")
            if cv and cv.get("error"):
                parts.append(f"<h3>Validation croisée</h3><div class='alert alert-danger'>Échec : {esc(cv['error'])}</div>")
            elif cv:
                metric_rows = []
                for name, m in (cv.get("metrics") or {}).items():
                    folds = m.get("folds") or []
                    lo, hi = (min(folds), max(folds)) if folds else (0, 1)
                    span = (hi - lo) or 1
                    fold_bars = "".join(f"<i title='{f}' style='height:{30 + 70 * (f - lo) / span:.0f}%'></i>" for f in folds)
                    metric_rows.append(f"<tr><td><strong>{esc(name)}</strong></td><td class='metric-mean'>{m.get('mean')}</td><td>± {m.get('std')}</td><td><div class='folds'>{fold_bars}</div></td></tr>")
                parts.append(
                    f"<h3>Validation croisée · {esc(cv.get('n_folds'))} plis {esc(cv.get('splitter', ''))} · {esc(cv.get('model', ''))}</h3>"
                    f"<div class='flush' style='border:1px solid var(--line);border-radius:12px'><table><thead><tr><th>Métrique</th><th>Moyenne</th><th>Écart-type</th><th>Scores par pli</th></tr></thead><tbody>{''.join(metric_rows)}</tbody></table></div>"
                    f"<p><small>Prétraitement{' et SMOTE' if cv.get('smote_in_folds') else ''} réajustés dans chaque pli : aucune fuite vers les plis de validation.</small></p>")

            leakage = ml_prep_results.get("leakage_warnings") or []
            if leakage:
                items = "".join(f"<li><strong>{esc(l.get('column', ''))}</strong> : {esc(l.get('reason', ''))}</li>" for l in leakage)
                parts.append(f"<div class='alert alert-danger'><strong>Risques de fuite de données (data leakage) :</strong><ul>{items}</ul></div>")
            elif supervised:
                parts.append("<div class='alert alert-success'>Aucun risque de fuite de données détecté.</div>")

            models = ml_prep_results.get("recommended_models") or []
            if models:
                cards = "".join(f"<div class='model'><b>{esc(m.get('name', ''))}</b><small>{esc(m.get('type', ''))}</small><p style='margin:6px 0 0'><small>{esc(m.get('notes', ''))}</small></p></div>" for m in models)
                parts.append(f"<h3>Modèles recommandés</h3><div class='models'>{cards}</div>")
            ml_section_html = "".join(parts)

        def table(tid, headers, rows, search=False):
            head = "".join(f"<th>{h}</th>" for h in headers)
            return f"<div class='card-body flush'><table id='{tid}'><thead><tr>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table></div>"

        def card(sid, num, title, body, search_for=None):
            search = f"<input class='search' data-filter='{search_for}' placeholder='Filtrer…' aria-label='Filtrer le tableau'>" if search_for else ""
            return f"<section class='card' id='{sid}'><div class='card-header'><h2><span class='num'>{num}</span>{title}</h2>{search}</div>{body}</section>"

        ba_html = "<div class='card-body'><p class='empty'>Comparaison indisponible pour cette session.</p></div>"
        if comparison:
            o_, c_, ch_ = comparison["original"], comparison["current"], comparison["changes"]

            def delta_badge(a, b, good="down", suffix=""):
                d = round(b - a, 2)
                if not d:
                    return "<span class='badge'>=</span>"
                cls = "badge-info" if good == "neutral" else ("badge-success" if (d < 0) == (good == "down") else "badge-danger")
                return f"<span class='badge {cls}'>{'+' if d > 0 else ''}{d}{suffix}</span>"

            kpi_rows = [("Lignes", o_["rows"], c_["rows"], "neutral", ""), ("Colonnes", o_["cols"], c_["cols"], "neutral", ""),
                        ("Valeurs manquantes", o_["total_missing"], c_["total_missing"], "down", ""),
                        ("Lignes dupliquées", o_["duplicate_rows"], c_["duplicate_rows"], "down", ""),
                        ("Complétude (%)", o_["completeness_pct"], c_["completeness_pct"], "up", " pts"),
                        ("Mémoire (Ko)", o_["memory_kb"], c_["memory_kb"], "neutral", "")]
            kpi_html = "".join(f"<tr><td><strong>{esc(n)}</strong></td><td>{a}</td><td><strong>{b}</strong></td><td>{delta_badge(a, b, g, sfx)}</td></tr>" for n, a, b, g, sfx in kpi_rows)
            fmt_ba = lambda a, b: "—" if a is None and b is None else (esc(b) if a == b else f"<small>{'—' if a is None else esc(a)}</small> → <strong>{'—' if b is None else esc(b)}</strong>")
            changed = [col for col in comparison.get("columns", []) if col["changed"]]
            status_badge = {"ajoutée": "badge-success", "supprimée": "badge-danger"}
            col_rows = "".join(
                f"<tr><td><strong>{esc(col['column'])}</strong></td><td><span class='badge {status_badge.get(col['status'], 'badge-info')}'>{esc(col['status'] if col['status'] != 'conservée' else 'modifiée')}</span></td>"
                f"<td>{fmt_ba(col['dtype_before'], col['dtype_after'])}</td><td>{fmt_ba(col['missing_before'], col['missing_after'])}</td>"
                f"<td>{fmt_ba(col['unique_before'], col['unique_after'])}</td><td>{fmt_ba(col['mean_before'], col['mean_after'])}</td></tr>"
                for col in changed) or "<tr><td colspan='6' class='empty'>Aucune colonne modifiée.</td></tr>"
            ba_html = (
                "<div class='card-body'><div class='flush' style='border:1px solid var(--line);border-radius:12px'><table><thead><tr><th>Indicateur</th><th>Avant</th><th>Après</th><th>Évolution</th></tr></thead>"
                f"<tbody>{kpi_html}</tbody></table></div>"
                f"<div class='cfg' style='margin-top:16px'><div><span>Colonnes ajoutées</span><b>{esc(', '.join(ch_.get('added_columns', [])) or 'Aucune')}</b></div>"
                f"<div><span>Colonnes supprimées</span><b>{esc(', '.join(ch_.get('removed_columns', [])) or 'Aucune')}</b></div></div>"
                "<h3>Détail des colonnes impactées</h3>"
                "<div class='flush' style='border:1px solid var(--line);border-radius:12px'><table><thead><tr><th>Colonne</th><th>Statut</th><th>Type</th><th>Manquantes</th><th>Distinctes</th><th>Moyenne</th></tr></thead>"
                f"<tbody>{col_rows}</tbody></table></div></div>")

        if not issues_rows_html:
            issues_rows_html = ["<tr><td colspan='7' class='empty'>Aucun problème de qualité détecté.</td></tr>"]

        sections = [
            card("variables", 1, "Identification sémantique des variables",
                 table("t-vars", ["Variable", "Type détecté", "Confiance", "Manquantes", "Distinctes", "Problèmes", "Recommandations"], profiles_rows_html), "t-vars"),
            card("qualite", 2, "Audit de qualité des données",
                 table("t-issues", ["Variable", "Problème", "Gravité", "Impact", "Action proposée", "Justification", "État"], issues_rows_html), "t-issues"),
            card("nettoyage", 3, "Opérations de nettoyage exécutées",
                 table("t-hist", ["Horodatage", "Opération", "Colonne(s)", "Stratégie", "Détails & impact"], history_rows_html)),
            card("features", 4, "Nouvelles caractéristiques (feature engineering)",
                 table("t-feat", ["Type", "Source", "Colonnes générées", "Justification"], feat_rows_html)),
            card("avant-apres", 5, "Comparaison avant / après", ba_html),
            card("ml", 6, "Pipeline Machine Learning (zéro fuite)", f"<div class='card-body'>{ml_section_html}</div>"),
            card("resultats", 7, "Résultats après nettoyage",
                 f"<div class='card-body'><p><strong>{len(cleaning_history)}</strong> opération(s) de nettoyage et <strong>{len(created_features)}</strong> transformation(s) appliquées, chacune tracée et justifiée pour garantir la reproductibilité.</p>"
                 + ("<div class='alert alert-success'>Nettoyage terminé : les données sont prêtes pour l'analyse ou le Machine Learning.</div>" if cleaning_history
                    else "<p class='empty'>Aucune opération de nettoyage n'a été exécutée : les données sont dans leur état brut.</p>") + "</div>"),
        ]
        toc = "".join(f"<a href='#{sid}'>{label}</a>" for sid, label in [
            ("apercu", "Aperçu"), ("variables", "Variables"), ("qualite", "Qualité"), ("nettoyage", "Nettoyage"),
            ("features", "Features"), ("avant-apres", "Avant / Après"), ("ml", "Pipeline ML"), ("resultats", "Résultats")])

        file_name = metadata.get("file_name", "Dataset")
        file_name = re.sub(r"^session_\d+_[a-z0-9]+_", "", str(file_name), flags=re.I)

        html_content = f"""<!DOCTYPE html>
<html lang="fr" data-theme="light">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Rapport AutoDataPrep · {esc(file_name)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;600&display=swap" rel="stylesheet">
<style>{_REPORT_CSS}</style>
</head>
<body>
<header class="hero"><div class="hero-inner">
  <div class="brand">{_REPORT_LOGO}<div>AutoDataPrep<small>Rapport d'audit</small></div></div>
  <div class="actions"><button class="btn" id="theme-toggle" type="button">Sombre</button><button class="btn" id="print-btn" type="button">Imprimer / PDF</button></div>
  <h1>Audit &amp; préparation des données <span>pour le Machine Learning</span></h1>
  <div class="hero-meta">
    <span class="chip">{esc(file_name)}</span>
    <span class="chip">{esc(now_str)}</span>
    <span class="chip">{n_rows} lignes × {n_cols_meta} colonnes</span>
  </div>
</div></header>
<main class="wrap">
  <div class="kpis">
    <div class="kpi"><div class="score"><div class="ring" style="--p:{completeness:.1f};--c:{completeness_color}"><b>{completeness:.0f}%</b></div><div><div class="kpi-title">Complétude</div><div class="kpi-sub">{missing_cells} cellule(s) manquante(s)</div></div></div></div>
    <div class="kpi"><div class="kpi-title">Dimensions</div><div class="kpi-value">{n_rows} × {n_cols_meta}</div><div class="kpi-sub">{esc(metadata.get("memory_formatted", ""))}</div></div>
    <div class="kpi"><div class="kpi-title">Doublons</div><div class="kpi-value">{summary.get("total_duplicates", 0)}</div><div class="kpi-sub">{summary.get("duplicate_pct", 0)}% des lignes</div></div>
    <div class="kpi"><div class="kpi-title">Problèmes ouverts</div><div class="kpi-value">{open_issues}</div><div class="kpi-sub">sur {len(global_issues)} détecté(s)</div></div>
    <div class="kpi"><div class="kpi-title">Opérations</div><div class="kpi-value">{len(cleaning_history)}</div><div class="kpi-sub">{len(created_features)} feature(s) créée(s)</div></div>
  </div>
  <nav class="toc" aria-label="Sommaire">{toc}</nav>
  <div class="grid2" id="apercu" style="scroll-margin-top:80px">
    <section class="card"><div class="card-header"><h2>Valeurs manquantes par variable</h2></div><div class="card-body">{missing_chart}</div></section>
    <section class="card"><div class="card-header"><h2>Types sémantiques détectés</h2></div><div class="card-body">{type_chart}</div></section>
  </div>
  {"".join(sections)}
  <footer class="footer"><div class="brand">{_REPORT_LOGO.replace('width="44" height="44"', 'width="22" height="22"')}AutoDataPrep</div>Généré automatiquement le {esc(now_str)} · © {datetime.now().year}</footer>
</main>
<script>{_REPORT_JS}</script>
</body>
</html>
"""
        report_path = self.output_dir / filename
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(html_content)

        return str(report_path.resolve())

    def generate_markdown_report(
        self,
        metadata: Dict[str, Any],
        analysis_results: Dict[str, Any],
        cleaning_history: List[Dict[str, Any]],
        created_features: List[Dict[str, Any]],
        ml_prep_results: Optional[Dict[str, Any]] = None,
        filename: str = "rapport_preparation.md"
    ) -> str:
        """
        Generates a markdown (.md) report.
        """
        cleaning_history = [_normalize_dict_item(x) for x in (cleaning_history or [])]
        created_features = [_normalize_dict_item(x) for x in (created_features or [])]
        now_str = datetime.now().strftime("%d/%m/%Y à %H:%M:%S")
        summary = analysis_results.get("summary", {})
        profiles = analysis_results.get("profiles", {})
        global_issues = analysis_results.get("global_issues", [])

        md = []
        md.append(f"# AutoDataPrep - Rapport d'Audit & Préparation des Données\n")
        md.append(f"**Dataset :** {metadata.get('file_name', 'N/A')}  ")
        md.append(f"**Date :** {now_str}  ")
        md.append(f"**Dimensions :** {metadata.get('rows', 0)} lignes × {metadata.get('cols', 0)} colonnes  ")
        md.append(f"**Mémoire approximative :** {metadata.get('memory_formatted', '0 Mo')}  \n")

        md.append("## 1. Caractéristiques Initiales & Identification Sémantique\n")
        md.append("| Variable | Type Sémantique | Confiance | Manquantes (%) | Distinctes (%) | Recommandation |")
        md.append("|---|---|---|---|---|---|")
        for col, prof in profiles.items():
            stats = prof["stats"]
            recs = prof["recommendations"][0]["action"] if prof["recommendations"] else "Conserver"
            md.append(f"| `{col}` | {prof['detected_type']} | {prof['confidence']} | {stats.get('missing_pct', 0)}% | {stats.get('unique_pct', 0)}% | {recs} |")
        md.append("\n")

        md.append("## 2. Audit de Qualité des Données\n")
        md.append("| Variable | Problème | Gravité | Action Proposée | État |")
        md.append("|---|---|---|---|---|")
        for issue in global_issues:
            md.append(f"| `{issue.get('variable')}` | {issue.get('issue')} | {issue.get('severity')} | {issue.get('action')} | {issue.get('status')} |")
        md.append("\n")

        md.append("## 3. Opérations de Nettoyage Exécutées\n")
        if cleaning_history:
            md.append("| Horodatage | Opération | Colonne | Stratégie | Détails |")
            md.append("|---|---|---|---|---|")
            for h in cleaning_history:
                md.append(f"| {h.get('timestamp')} | {h.get('operation')} | `{h.get('column')}` | {h.get('strategy')} | {h.get('details')} |")
        else:
            md.append("*Aucune opération de nettoyage manuelle exécutée.*")
        md.append("\n")

        md.append("## 4. Nouvelles Caractéristiques Créées\n")
        if created_features:
            md.append("| Type | Source | Nouvelles Colonnes | Justification |")
            md.append("|---|---|---|---|")
            for feat in created_features:
                md.append(f"| {feat.get('type')} | `{feat.get('source_column')}` | `{', '.join(feat.get('created_columns', []))}` | {feat.get('justification')} |")
        else:
            md.append("*Aucune nouvelle caractéristique créée.*")
        md.append("\n")

        md.append("## 5. Préparation Machine Learning\n")
        if ml_prep_results:
            md.append(f"- **Mode :** {ml_prep_results.get('mode')}")
            md.append(f"- **Tâche Détectée :** {ml_prep_results.get('task_type')}")
            md.append(f"- **Cible :** `{ml_prep_results.get('target_col', 'N/A')}`")
            md.append(f"- **Mise à l'échelle numérique :** {ml_prep_results.get('numeric_scaler')}")
            md.append(f"- **Encodage catégoriel :** {ml_prep_results.get('categorical_encoder')}")
            for line in self._ml_validation_lines(ml_prep_results):
                md.append(f"- {line}")
            if ml_prep_results.get("mode") == "supervised":
                train_shape, test_shape = self._split_shapes(ml_prep_results)
                md.append(f"- **Taille Train/Test :** {tuple(train_shape)} / {tuple(test_shape)}")
        else:
            md.append("*Aucune configuration ML appliquée.*")
        md.append("\n")

        report_path = self.output_dir / filename
        with open(report_path, "w", encoding="utf-8") as f:
            f.write("\n".join(md))

        return str(report_path.resolve())

    def generate_word_report(
        self,
        metadata: Dict[str, Any],
        analysis_results: Dict[str, Any],
        cleaning_history: List[Dict[str, Any]],
        created_features: List[Dict[str, Any]],
        ml_prep_results: Optional[Dict[str, Any]] = None,
        filename: str = "rapport_preparation.docx",
        comparison: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Generates a professionally formatted Word (.docx) report: cover page, table of contents,
        executive summary, charts, audit tables, before/after comparison and ML pipeline.
        """
        try:
            from docx import Document
            from docx.shared import Pt, RGBColor, Cm, Inches
            from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
            from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
            from docx.enum.section import WD_ORIENT
            from docx.oxml.ns import qn
            from docx.oxml import OxmlElement
        except ImportError:
            raise ImportError("python-docx is required for Word export. Install with: pip install python-docx")

        cleaning_history = [_normalize_dict_item(x) for x in (cleaning_history or [])]
        created_features = [_normalize_dict_item(x) for x in (created_features or [])]
        summary = analysis_results.get("summary", {})
        profiles = analysis_results.get("profiles", {})
        global_issues = analysis_results.get("global_issues", [])
        file_name = re.sub(r"^session_\d+_[a-z0-9]+_", "", str(metadata.get("file_name", "Dataset")), flags=re.I)
        now = datetime.now()

        INK, MUTED, BRAND, BRAND_DARK = "0F172A", "64748B", "4F46E5", "0B1020"
        rgb = lambda h: RGBColor.from_string(h)

        doc = Document()
        sec = doc.sections[0]
        sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
        sec.left_margin = sec.right_margin = Cm(2.0)
        sec.top_margin, sec.bottom_margin = Cm(2.0), Cm(1.8)
        sec.different_first_page_header_footer = True

        # Base styles
        normal = doc.styles["Normal"]
        normal.font.name, normal.font.size = "Calibri", Pt(10.5)
        normal.font.color.rgb = rgb(INK)
        normal.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
        normal.paragraph_format.space_after = Pt(4)
        normal.paragraph_format.line_spacing = 1.15
        for lvl, size, color in ((1, 17, BRAND_DARK), (2, 13, BRAND), (3, 11, INK)):
            st = doc.styles[f"Heading {lvl}"]
            st.font.name, st.font.size, st.font.bold = "Calibri", Pt(size), True
            st.font.color.rgb = rgb(color)
            st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
            st.paragraph_format.space_before = Pt(18 if lvl == 1 else 12)
            st.paragraph_format.space_after = Pt(6)
            st.paragraph_format.keep_with_next = True

        def shade(cell, hex_color):
            tc_pr = cell._tc.get_or_add_tcPr()
            shd = OxmlElement("w:shd")
            shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), hex_color)
            tc_pr.append(shd)

        def cell_margins(table, top=70, bottom=70, left=110, right=110):
            tbl_pr = table._tbl.tblPr
            mar = OxmlElement("w:tblCellMar")
            for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
                el = OxmlElement(f"w:{side}"); el.set(qn("w:w"), str(val)); el.set(qn("w:type"), "dxa"); mar.append(el)
            tbl_pr.append(mar)

        def borders(table, color="E2E8F0", inside=True):
            tbl_pr = table._tbl.tblPr
            b = OxmlElement("w:tblBorders")
            edges = ("top", "left", "bottom", "right") + (("insideH", "insideV") if inside else ())
            for edge in edges:
                el = OxmlElement(f"w:{edge}")
                el.set(qn("w:val"), "single"); el.set(qn("w:sz"), "4"); el.set(qn("w:color"), color)
                b.append(el)
            tbl_pr.append(b)

        def write(cell, text, bold=False, size=9, color=INK, align=None, italic=False):
            cell.text = ""
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            if align:
                p.alignment = align
            run = p.add_run("" if text is None else str(text))
            run.bold, run.italic = bold, italic
            run.font.size = Pt(size)
            run.font.color.rgb = rgb(color)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            return p

        def add_note(cell, text, size=8):
            p = cell.add_paragraph()
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(str(text)); r.font.size = Pt(size); r.italic = True; r.font.color.rgb = rgb(MUTED)

        def data_table(headers, rows, widths=None, badge_cols=None):
            table = doc.add_table(rows=1, cols=len(headers))
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            borders(table); cell_margins(table)
            hdr = table.rows[0]
            tr_pr = hdr._tr.get_or_add_trPr()
            rep = OxmlElement("w:tblHeader"); rep.set(qn("w:val"), "true"); tr_pr.append(rep)
            for i, h in enumerate(headers):
                write(hdr.cells[i], h, bold=True, size=8.5, color="FFFFFF"); shade(hdr.cells[i], BRAND)
            for r_idx, row in enumerate(rows):
                cells = table.add_row().cells
                for i, value in enumerate(row):
                    note = None
                    if isinstance(value, tuple):
                        value, note = value
                    color, fill = INK, None
                    if badge_cols and i in badge_cols:
                        color, fill = badge_cols[i](value)
                    write(cells[i], value, size=8.5, color=color, bold=bool(fill))
                    if fill:
                        shade(cells[i], fill)
                    elif r_idx % 2:
                        shade(cells[i], "F5F6FB")
                    if note:
                        add_note(cells[i], note)
            if widths:
                table.autofit = False
                for i, w in enumerate(widths):
                    table.columns[i].width = Cm(w)
                for row in table.rows:
                    for i, w in enumerate(widths):
                        row.cells[i].width = Cm(w)
            doc.add_paragraph().paragraph_format.space_after = Pt(2)
            return table

        def severity_style(value):
            return {
                "Critique": ("B91C1C", "FEE2E2"), "Élevée": ("C2410C", "FFEDD5"),
                "Moyenne": ("A16207", "FEF9C3"), "Faible": ("15803D", "DCFCE7"),
                "Corrigé": ("15803D", "DCFCE7"), "À traiter": ("C2410C", "FFEDD5"),
            }.get(str(value), (INK, None))

        def confidence_style(value):
            return {"Élevée": ("15803D", "DCFCE7"), "Moyenne": ("A16207", "FEF9C3"), "Faible": ("B91C1C", "FEE2E2")}.get(str(value), (INK, None))

        def kv_table(pairs, cols=2):
            n_rows = (len(pairs) + cols - 1) // cols
            table = doc.add_table(rows=n_rows, cols=cols * 2)
            borders(table); cell_margins(table)
            for idx, (k, v) in enumerate(pairs):
                r, c = divmod(idx, cols)
                write(table.cell(r, c * 2), k, size=8.5, color=MUTED, bold=True); shade(table.cell(r, c * 2), "F1F3F9")
                write(table.cell(r, c * 2 + 1), v, size=9.5)
            doc.add_paragraph().paragraph_format.space_after = Pt(2)

        def callout(text, kind="info"):
            colors = {"info": ("EEF2FF", "3730A3"), "ok": ("ECFDF5", "166534"), "warn": ("FFF7ED", "9A3412"), "bad": ("FEF2F2", "991B1B")}
            fill, fg = colors[kind]
            t = doc.add_table(rows=1, cols=1); cell_margins(t, 120, 120, 180, 180)
            borders(t, color=fg, inside=False)
            write(t.cell(0, 0), text, size=9.5, color=fg); shade(t.cell(0, 0), fill)
            doc.add_paragraph().paragraph_format.space_after = Pt(2)

        def add_field(paragraph, instr):
            r = paragraph.add_run()
            b = OxmlElement("w:fldChar"); b.set(qn("w:fldCharType"), "begin")
            i = OxmlElement("w:instrText"); i.set(qn("xml:space"), "preserve"); i.text = instr
            s = OxmlElement("w:fldChar"); s.set(qn("w:fldCharType"), "separate")
            t = OxmlElement("w:t"); t.text = "1"
            e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), "end")
            for el in (b, i, s, t, e):
                r._r.append(el)
            return r

        def chart(fig_fn, width_cm=16.5):
            try:
                import matplotlib
                matplotlib.use("Agg")
                import matplotlib.pyplot as plt
                from io import BytesIO
                plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False,
                                     "axes.spines.right": False, "axes.edgecolor": "#CBD5E1", "axes.labelcolor": "#475569",
                                     "xtick.color": "#475569", "ytick.color": "#475569", "axes.grid": True,
                                     "grid.color": "#EEF0F6", "grid.linewidth": 0.8, "axes.axisbelow": True})
                fig = fig_fn(plt)
                buf = BytesIO()
                fig.savefig(buf, format="png", dpi=200, bbox_inches="tight", facecolor="white")
                plt.close(fig)
                buf.seek(0)
                doc.add_picture(buf, width=Cm(width_cm))
                doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            except Exception:
                pass

        def caption(text):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run(text); r.italic = True; r.font.size = Pt(8.5); r.font.color.rgb = rgb(MUTED)

        # ---------- Header / footer (pages 2+) ----------
        hp = sec.header.paragraphs[0]
        hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r = hp.add_run("AutoDataPrep  ·  "); r.bold = True; r.font.size = Pt(8.5); r.font.color.rgb = rgb(BRAND)
        r = hp.add_run(f"Rapport d'audit — {file_name}"); r.font.size = Pt(8.5); r.font.color.rgb = rgb(MUTED)
        fp = sec.footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = fp.add_run(f"Généré le {now.strftime('%d/%m/%Y')}  ·  Page "); r.font.size = Pt(8); r.font.color.rgb = rgb(MUTED)
        add_field(fp, "PAGE").font.size = Pt(8)
        r = fp.add_run(" / "); r.font.size = Pt(8); r.font.color.rgb = rgb(MUTED)
        add_field(fp, "NUMPAGES").font.size = Pt(8)

        # ---------- Cover ----------
        band = doc.add_table(rows=1, cols=1); cell_margins(band, 500, 500, 500, 500)
        c0 = band.cell(0, 0); shade(c0, BRAND_DARK)
        write(c0, "AUTODATAPREP", bold=True, size=10, color="67E8F9")
        for text, size, color, bold in (
            ("Rapport d'audit &", 30, "FFFFFF", True),
            ("préparation des données", 30, "C4B5FD", True),
            ("Qualité, nettoyage, feature engineering et pipeline Machine Learning sans fuite de données.", 11, "CBD5E1", False),
        ):
            p = c0.add_paragraph(); p.paragraph_format.space_after = Pt(4)
            run = p.add_run(text); run.font.size = Pt(size); run.bold = bold; run.font.color.rgb = rgb(color)
        doc.add_paragraph().paragraph_format.space_after = Pt(18)

        n_rows = metadata.get("rows", summary.get("rows", 0)) or 0
        n_cols = metadata.get("cols", summary.get("cols", 0)) or 0
        total_cells = summary.get("total_cells") or (n_rows * n_cols) or 1
        missing_cells = summary.get("total_missing_cells", 0)
        completeness = max(0.0, 100 - missing_cells / total_cells * 100)
        open_issues = sum(1 for i in global_issues if i.get("status", "À traiter") != "Corrigé")

        kv_table([
            ("Jeu de données", file_name),
            ("Date de génération", now.strftime("%d/%m/%Y à %H:%M")),
            ("Dimensions initiales", f"{n_rows} lignes × {n_cols} colonnes"),
            ("Mémoire", metadata.get("memory_formatted", "—")),
            ("Opérations de nettoyage", str(len(cleaning_history))),
            ("Pipeline ML", (ml_prep_results or {}).get("task_type", "Non configurée") if ml_prep_results else "Non configurée"),
        ])

        # KPI tiles
        tiles = [("COMPLÉTUDE", f"{completeness:.1f} %"), ("VALEURS MANQUANTES", str(missing_cells)),
                 ("DOUBLONS", str(summary.get("total_duplicates", 0))), ("PROBLÈMES OUVERTS", str(open_issues))]
        kt = doc.add_table(rows=1, cols=4); cell_margins(kt, 160, 160, 160, 160); borders(kt, color="FFFFFF")
        for i, (label, value) in enumerate(tiles):
            cell = kt.cell(0, i); shade(cell, "EEF2FF")
            write(cell, label, bold=True, size=7.5, color=MUTED)
            p = cell.add_paragraph(); p.paragraph_format.space_after = Pt(0)
            run = p.add_run(value); run.bold = True; run.font.size = Pt(20); run.font.color.rgb = rgb(BRAND)

        doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

        # ---------- Table of contents ----------
        doc.add_heading("Sommaire", level=1)
        toc_p = doc.add_paragraph()
        r = toc_p.add_run()
        for tag, attr in (("begin", None), ("instr", 'TOC \\o "1-2" \\h \\z \\u'), ("separate", None), ("text", "Clic droit → « Mettre à jour les champs » pour afficher le sommaire."), ("end", None)):
            if tag == "instr":
                el = OxmlElement("w:instrText"); el.set(qn("xml:space"), "preserve"); el.text = attr
            elif tag == "text":
                el = OxmlElement("w:t"); el.text = attr
            else:
                el = OxmlElement("w:fldChar"); el.set(qn("w:fldCharType"), tag)
            r._r.append(el)
        settings = doc.settings.element
        upd = OxmlElement("w:updateFields"); upd.set(qn("w:val"), "true"); settings.append(upd)
        doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

        # ---------- Executive summary ----------
        doc.add_heading("Synthèse exécutive", level=1)
        findings = [f"Le jeu de données « {file_name} » compte {n_rows} lignes et {n_cols} colonnes, avec une complétude de {completeness:.1f} %."]
        if global_issues:
            crit = sum(1 for i in global_issues if i.get("severity") in ("Critique", "Élevée"))
            findings.append(f"{len(global_issues)} problème(s) de qualité détecté(s), dont {crit} de gravité élevée ou critique ; {open_issues} reste(nt) à traiter.")
        else:
            findings.append("Aucun problème de qualité n'a été détecté par l'audit automatique.")
        if comparison:
            ch = comparison.get("changes", {})
            findings.append(
                f"Après préparation : {ch.get('missing_resolved', 0)} valeur(s) manquante(s) résolue(s), {ch.get('duplicates_removed', 0)} doublon(s) supprimé(s), "
                f"{len(ch.get('added_columns', []))} colonne(s) créée(s) ; la complétude passe de {comparison['original']['completeness_pct']} % à {comparison['current']['completeness_pct']} %.")
        findings.append(f"{len(cleaning_history)} opération(s) de nettoyage et {len(created_features)} transformation(s) ont été appliquées et tracées.")
        if ml_prep_results:
            line = f"Pipeline {ml_prep_results.get('mode', '')} configurée ({ml_prep_results.get('task_type', '')})"
            cv = ml_prep_results.get("cv_results") or {}
            if cv.get("metrics"):
                first = next(iter(cv["metrics"].items()))
                line += f", validation croisée {cv.get('n_folds')} plis : {first[0]} = {first[1]['mean']} ± {first[1]['std']}"
            findings.append(line + ".")
        for f in findings:
            doc.add_paragraph(f, style="List Bullet")

        missing_items = sorted(((c, p["stats"].get("missing_pct", 0)) for c, p in profiles.items() if p["stats"].get("missing_count", 0)), key=lambda x: -x[1])[:12]
        if missing_items:
            def fig_missing(plt):
                fig, ax = plt.subplots(figsize=(8, 0.45 * len(missing_items) + 1))
                labels, vals = zip(*missing_items)
                ax.barh(labels[::-1], vals[::-1], color="#6366F1", height=0.55)
                for i, v in enumerate(vals[::-1]):
                    ax.text(v + 0.3, i, f"{v:.1f} %", va="center", fontsize=8, color="#475569")
                ax.set_xlabel("% de valeurs manquantes"); ax.grid(axis="y", visible=False)
                return fig
            chart(fig_missing, 15)
            caption("Figure 1 — Taux de valeurs manquantes par variable (données initiales)")
        else:
            callout("Aucune valeur manquante dans les données initiales.", "ok")

        # ---------- 1. Variables ----------
        doc.add_page_break()
        doc.add_heading("1. Identification sémantique des variables", level=1)
        doc.add_paragraph("Chaque variable est typée automatiquement à partir de ses valeurs ; la confiance indique la robustesse de cette détection.")
        rows = []
        for col, prof in profiles.items():
            stats = prof["stats"]
            meta = prof.get("meta") or {}
            reason = meta.get("reason") if isinstance(meta, dict) else None
            recs = "\n".join(f"• {r['action']}" for r in prof["recommendations"]) if prof["recommendations"] else "Conserver tel quel"
            rows.append([
                col, (prof["detected_type"], reason) if reason else prof["detected_type"], prof["confidence"],
                f"{stats.get('missing_count', 0)} ({stats.get('missing_pct', 0)} %)", f"{stats.get('unique_count', 0)}",
                ", ".join(i["issue"] for i in prof["issues"]) or "Aucun", recs,
            ])
        data_table(["Variable", "Type détecté", "Confiance", "Manquantes", "Distinctes", "Problèmes", "Recommandations"],
                   rows, widths=[2.4, 3.2, 1.8, 2.1, 1.6, 2.6, 3.3], badge_cols={2: confidence_style})

        recs_detail = [(col, r) for col, prof in profiles.items() for r in prof["recommendations"]]
        if recs_detail:
            doc.add_heading("Justification des recommandations", level=2)
            for col, rec in recs_detail:
                p = doc.add_paragraph(style="List Bullet")
                p.add_run(f"{col} — {rec['action']} : ").bold = True
                p.add_run(rec.get("justification", "Amélioration de la qualité des données"))

        # ---------- 2. Quality audit ----------
        doc.add_heading("2. Audit de qualité des données", level=1)
        if global_issues:
            data_table(["Variable", "Problème", "Gravité", "Impact", "Action proposée", "Justification", "État"],
                       [[str(i.get("variable", "")), str(i.get("issue", "")), i.get("severity", "Moyenne"),
                         f"{i.get('affected_count', 0)} ({i.get('affected_pct', 0)} %)", str(i.get("action", "")),
                         str(i.get("justification", "")), i.get("status", "À traiter")] for i in global_issues],
                       widths=[2.3, 2.6, 1.7, 1.8, 2.6, 4.2, 1.8], badge_cols={2: severity_style, 6: severity_style})
        else:
            callout("Aucun problème de qualité détecté.", "ok")

        # ---------- 3. Cleaning ----------
        doc.add_heading("3. Opérations de nettoyage exécutées", level=1)
        if cleaning_history:
            def why(item):
                op = item.get("operation", "").lower()
                if "imputation" in op:
                    return f"Remplacement des valeurs manquantes ({item.get('strategy', '')}) pour préserver la distribution."
                if "outlier" in op or "aberr" in op:
                    return "Réduction de l'influence des valeurs extrêmes sur les modèles."
                if "duplicate" in op or "doublon" in op:
                    return "Évite le sur-apprentissage sur des observations répétées."
                if "text" in op:
                    return "Uniformise les modalités textuelles (espaces, casse)."
                return None
            data_table(["#", "Horodatage", "Opération", "Colonne(s)", "Stratégie", "Détails & justification"],
                       [[str(n), item.get("timestamp", ""), item.get("operation", ""), item.get("column", ""), item.get("strategy", ""),
                         (item.get("details", ""), why(item)) if why(item) else item.get("details", "")]
                        for n, item in enumerate(cleaning_history, 1)],
                       widths=[0.8, 2.6, 3.0, 2.4, 2.2, 6.0])
        else:
            callout("Aucune opération de nettoyage n'a été exécutée : les données sont dans leur état brut.", "info")

        # ---------- 4. Features ----------
        doc.add_heading("4. Nouvelles caractéristiques (feature engineering)", level=1)
        if created_features:
            data_table(["Type", "Source", "Colonnes générées", "Justification"],
                       [[f.get("type", ""), f.get("source_column", ""), ", ".join(f.get("created_columns", [])), f.get("justification", "")] for f in created_features],
                       widths=[3.0, 2.6, 5.4, 6.0])
        else:
            callout("Aucune nouvelle caractéristique n'a été créée.", "info")

        # ---------- 5. Before / after ----------
        doc.add_heading("5. Comparaison avant / après préparation", level=1)
        if comparison:
            o, c, ch = comparison["original"], comparison["current"], comparison["changes"]
            def delta(a, b, suffix=""):
                d = round(b - a, 2)
                return f"{'+' if d > 0 else ''}{d}{suffix}" if d else "="
            data_table(["Indicateur", "Avant", "Après", "Évolution"], [
                ["Lignes", o["rows"], c["rows"], delta(o["rows"], c["rows"])],
                ["Colonnes", o["cols"], c["cols"], delta(o["cols"], c["cols"])],
                ["Valeurs manquantes", o["total_missing"], c["total_missing"], delta(o["total_missing"], c["total_missing"])],
                ["Lignes dupliquées", o["duplicate_rows"], c["duplicate_rows"], delta(o["duplicate_rows"], c["duplicate_rows"])],
                ["Complétude", f"{o['completeness_pct']} %", f"{c['completeness_pct']} %", delta(o["completeness_pct"], c["completeness_pct"], " pts")],
                ["Colonnes numériques / catégorielles", f"{o['numeric_cols']} / {o['categorical_cols']}", f"{c['numeric_cols']} / {c['categorical_cols']}", ""],
                ["Mémoire", f"{o['memory_kb']} Ko", f"{c['memory_kb']} Ko", delta(o["memory_kb"], c["memory_kb"], " Ko")],
            ], widths=[6.0, 3.5, 3.5, 4.0])

            def fig_ba(plt):
                import numpy as np
                labels = ["Manquantes", "Doublons", "Colonnes"]
                a = [o["total_missing"], o["duplicate_rows"], o["cols"]]
                b = [c["total_missing"], c["duplicate_rows"], c["cols"]]
                x = np.arange(len(labels))
                fig, ax = plt.subplots(figsize=(8, 3.2))
                ax.bar(x - 0.18, a, 0.36, label="Avant", color="#CBD5E1")
                ax.bar(x + 0.18, b, 0.36, label="Après", color="#6366F1")
                for xi, v in zip(list(x - 0.18) + list(x + 0.18), a + b):
                    ax.text(xi, v, str(v), ha="center", va="bottom", fontsize=8, color="#334155")
                ax.set_xticks(x); ax.set_xticklabels(labels); ax.legend(frameon=False); ax.grid(axis="x", visible=False)
                return fig
            chart(fig_ba, 15)
            caption("Figure 2 — Indicateurs de qualité avant et après préparation")

            if ch.get("added_columns") or ch.get("removed_columns"):
                kv_table([("Colonnes ajoutées", ", ".join(ch.get("added_columns", [])) or "Aucune"),
                          ("Colonnes supprimées", ", ".join(ch.get("removed_columns", [])) or "Aucune")], cols=1)
            changed = [col for col in comparison.get("columns", []) if col["changed"]]
            if changed:
                doc.add_heading("Détail des colonnes impactées", level=2)
                fmt = lambda a, b: "—" if a is None and b is None else (str(b) if a == b else f"{'—' if a is None else a} → {'—' if b is None else b}")
                data_table(["Colonne", "Statut", "Type", "Manquantes", "Distinctes", "Moyenne"],
                           [[col["column"], col["status"].capitalize() if col["status"] != "conservée" else "Modifiée",
                             fmt(col["dtype_before"], col["dtype_after"]), fmt(col["missing_before"], col["missing_after"]),
                             fmt(col["unique_before"], col["unique_after"]), fmt(col["mean_before"], col["mean_after"])] for col in changed],
                           widths=[3.4, 2.0, 3.0, 2.6, 2.6, 3.4])
        else:
            callout("Comparaison indisponible pour cette session.", "info")

        # ---------- 6. ML ----------
        doc.add_heading("6. Pipeline Machine Learning (garantie zéro fuite)", level=1)
        if ml_prep_results:
            mode = ml_prep_results.get("mode", "supervised")
            pairs = [("Mode", "Supervisé" if mode == "supervised" else "Non supervisé"), ("Tâche", ml_prep_results.get("task_type", "N/A"))]
            if mode == "supervised":
                train_shape, test_shape = self._split_shapes(ml_prep_results)
                pairs += [("Variable cible", ml_prep_results.get("target_col", "N/A")),
                          ("Stratégie de split", f"{ml_prep_results.get('split_strategy', 'N/A')} (test {int(ml_prep_results.get('test_size', 0.2) * 100)} %)"),
                          ("Train", f"{train_shape[0]} × {train_shape[1]}"), ("Test", f"{test_shape[0]} × {test_shape[1]}")]
            pairs += [("Mise à l'échelle", str(ml_prep_results.get("numeric_scaler", "N/A")).capitalize()),
                      ("Encodage catégoriel", str(ml_prep_results.get("categorical_encoder", "N/A")).capitalize()),
                      ("Variables en sortie", str(len(ml_prep_results.get("feature_names_out") or [])))]
            if len(pairs) % 2:
                pairs.append(("", ""))
            kv_table(pairs)

            res = ml_prep_results.get("resampling_info") or {}
            imb = ml_prep_results.get("imbalance_info") or {}
            if res.get("applied") or imb.get("class_counts"):
                def fig_cls(plt):
                    panels = []
                    if imb.get("class_counts"):
                        panels.append(("Distribution de la cible", imb["class_counts"], None))
                    if res.get("applied"):
                        panels.append(("SMOTE sur le train", res.get("class_counts_before", {}), res.get("class_counts_after", {})))
                    fig, axes = plt.subplots(1, len(panels), figsize=(8, 3))
                    axes = axes if len(panels) > 1 else [axes]
                    for ax, (title, a, b) in zip(axes, panels):
                        keys = [str(k) for k in (b or a).keys()]
                        if b is None:
                            ax.bar(keys, list(a.values()), color=["#22D3EE", "#6366F1", "#D946EF", "#A78BFA"][:len(keys)])
                        else:
                            import numpy as np
                            x = np.arange(len(keys))
                            ax.bar(x - 0.2, [a.get(k, a.get(int(k), 0)) if k.isdigit() else a.get(k, 0) for k in keys], 0.4, label="Avant", color="#CBD5E1")
                            ax.bar(x + 0.2, list(b.values()), 0.4, label="Après", color="#6366F1")
                            ax.set_xticks(x); ax.set_xticklabels([f"Classe {k}" for k in keys]); ax.legend(frameon=False, fontsize=8)
                        ax.set_title(title, fontsize=10, color="#0F172A"); ax.grid(axis="x", visible=False)
                    fig.tight_layout()
                    return fig
                chart(fig_cls, 16)
                caption("Figure 3 — Équilibre des classes" + (" et effet du rééchantillonnage SMOTE (train uniquement)" if res.get("applied") else ""))
            if res.get("applied"):
                callout(f"SMOTE appliqué uniquement au jeu d'entraînement : +{res.get('n_synthetic_samples', 0)} exemples synthétiques (k = {res.get('k_neighbors', 5)}). Le jeu de test reste intact.", "info")
            elif res.get("method") == "smote":
                callout(f"SMOTE non appliqué : {res.get('reason', 'N/A')}", "warn")

            cv = ml_prep_results.get("cv_results")
            if cv and cv.get("error"):
                callout(f"Validation croisée en échec : {cv['error']}", "bad")
            elif cv and cv.get("metrics"):
                doc.add_heading(f"Validation croisée — {cv.get('n_folds')} plis {cv.get('splitter', '')} ({cv.get('model', '')})", level=2)
                metrics = cv["metrics"]
                data_table(["Métrique", "Moyenne", "Écart-type", "Scores par pli"],
                           [[name, m.get("mean"), f"± {m.get('std')}", "  ".join(str(f) for f in (m.get("folds") or []))] for name, m in metrics.items()],
                           widths=[4.0, 2.6, 2.6, 7.8])
                def fig_cv(plt):
                    names = list(metrics.keys())
                    fig, ax = plt.subplots(figsize=(8, 2.8))
                    ax.bar(names, [metrics[n]["mean"] for n in names], yerr=[metrics[n]["std"] for n in names],
                           color="#6366F1", capsize=6, width=0.5, error_kw={"ecolor": "#D946EF"})
                    ax.set_ylabel("Score moyen ± écart-type"); ax.grid(axis="x", visible=False)
                    return fig
                chart(fig_cv, 15)
                caption("Figure 4 — Scores de validation croisée (prétraitement" + (" et SMOTE" if cv.get("smote_in_folds") else "") + " réajustés dans chaque pli)")

            leakage = ml_prep_results.get("leakage_warnings") or []
            if leakage:
                callout("Risques de fuite de données : " + "; ".join(f"{l.get('column')} ({l.get('reason')})" for l in leakage), "bad")
            elif mode == "supervised":
                callout("Aucun risque de fuite de données détecté.", "ok")

            models = ml_prep_results.get("recommended_models") or []
            if models:
                doc.add_heading("Modèles recommandés", level=2)
                data_table(["Modèle", "Famille", "Mise à l'échelle", "Notes"],
                           [[m.get("name", ""), m.get("type", ""), "Requise" if m.get("scaling_needed") else "Non requise", m.get("notes", "")] for m in models],
                           widths=[4.0, 3.2, 2.6, 7.2])
        else:
            callout("Aucune pipeline Machine Learning n'a encore été configurée.", "info")

        # ---------- 7. Conclusion ----------
        doc.add_heading("7. Conclusion", level=1)
        doc.add_paragraph(
            "Toutes les opérations ont été appliquées séquentiellement, avec traçabilité complète et justification méthodologique, "
            "ce qui permet de reproduire exactement la préparation. "
            + ("Les données sont prêtes pour l'analyse ou l'entraînement de modèles." if cleaning_history else
               "Aucune opération n'ayant été appliquée, il est recommandé de traiter les problèmes listés à la section 2 avant la modélisation.")
        )

        report_path = self.output_dir / filename
        doc.save(str(report_path))
        return str(report_path.resolve())

    def generate_excel_report(
        self,
        metadata: Dict[str, Any],
        analysis_results: Dict[str, Any],
        cleaning_history: List[Dict[str, Any]],
        created_features: List[Dict[str, Any]],
        ml_prep_results: Optional[Dict[str, Any]] = None,
        filename: str = "rapport_preparation.xlsx"
    ) -> str:
        """
        Generates an Excel (.xlsx) report with detailed explanations per feature.
        """
        try:
            import pandas as pd
            from openpyxl import Workbook
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
            from openpyxl.utils.dataframe import dataframe_to_rows
        except ImportError:
            raise ImportError("openpyxl is required for Excel export. Install with: pip install openpyxl")

        wb = Workbook()
        cleaning_history = [_normalize_dict_item(x) for x in (cleaning_history or [])]
        created_features = [_normalize_dict_item(x) for x in (created_features or [])]
        
        # Sheet 1: Summary
        ws_summary = wb.active
        ws_summary.title = "Résumé"
        
        # Header
        ws_summary['A1'] = "AutoDataPrep - Rapport d'Audit & Préparation des Données"
        ws_summary['A1'].font = Font(size=16, bold=True)
        ws_summary['A2'] = f"Dataset : {metadata.get('file_name', 'N/A')}"
        ws_summary['A3'] = f"Date : {datetime.now().strftime('%d/%m/%Y à %H:%M:%S')}"
        ws_summary['A4'] = f"Dimensions : {metadata.get('rows', 0)} lignes × {metadata.get('cols', 0)} colonnes"
        ws_summary['A5'] = f"Mémoire : {metadata.get('memory_formatted', '0 Mo')}"
        
        summary = analysis_results.get("summary", {})
        ws_summary['A7'] = "Indicateurs Clés"
        ws_summary['A7'].font = Font(bold=True)
        ws_summary['A8'] = "Dimensions"
        ws_summary['B8'] = f"{metadata.get('rows', 0)} × {metadata.get('cols', 0)}"
        ws_summary['A9'] = "Cellules Manquantes"
        ws_summary['B9'] = f"{summary.get('total_missing_cells', 0)} ({metadata.get('missing_pct', 0)}%)"
        ws_summary['A10'] = "Lignes Dupliquées"
        ws_summary['B10'] = f"{summary.get('total_duplicates', 0)} ({summary.get('duplicate_pct', 0)}%)"
        
        # Sheet 2: Feature Analysis
        ws_features = wb.create_sheet("Analyse par Feature")
        profiles = analysis_results.get("profiles", {})
        
        # Headers
        headers = ["Variable", "Type Sémantique", "Confiance", "Manquantes", "Distinctes", "Problèmes Détectés", "Recommandations", "Justification"]
        for col, header in enumerate(headers, 1):
            cell = ws_features.cell(row=1, column=col, value=header)
            cell.font = Font(bold=True)
            cell.fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
            cell.font = Font(bold=True, color="FFFFFF")
        
        # Data
        row = 2
        for col, prof in profiles.items():
            ws_features.cell(row=row, column=1, value=col)
            ws_features.cell(row=row, column=2, value=prof["detected_type"])
            ws_features.cell(row=row, column=3, value=prof["confidence"])
            
            stats = prof["stats"]
            ws_features.cell(row=row, column=4, value=f"{stats.get('missing_count', 0)} ({stats.get('missing_pct', 0)}%)")
            ws_features.cell(row=row, column=5, value=f"{stats.get('unique_count', 0)} ({stats.get('unique_pct', 0)}%)")
            
            issues = ", ".join([i["issue"] for i in prof["issues"]]) if prof["issues"] else "Aucun"
            ws_features.cell(row=row, column=6, value=issues)
            
            # Recommendations with justifications
            if prof["recommendations"]:
                rec_text = ""
                for rec in prof["recommendations"]:
                    rec_text += f"{rec['action']}\nJustification: {rec.get('justification', 'Amélioration qualité')}\n"
                ws_features.cell(row=row, column=7, value=rec_text)
            else:
                ws_features.cell(row=row, column=7, value="Conserver tel quel")
            
            # Type detection reason
            type_explanation = prof.get("meta", {}).get("reason", "Analyse statistique")
            ws_features.cell(row=row, column=8, value=type_explanation)
            
            row += 1
        
        # Sheet 3: Cleaning Operations
        ws_cleaning = wb.create_sheet("Opérations de Nettoyage")
        headers = ["Horodatage", "Opération", "Colonne", "Stratégie", "Détails", "Justification"]
        for col, header in enumerate(headers, 1):
            cell = ws_cleaning.cell(row=1, column=col, value=header)
            cell.font = Font(bold=True)
            cell.fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
            cell.font = Font(bold=True, color="FFFFFF")
        
        row = 2
        for item in cleaning_history:
            operation = item.get("operation", "")
            strategy = item.get("strategy", "")
            
            # Explanation
            explanation = ""
            if "imputation" in operation.lower():
                explanation = f"Remplacement des valeurs manquantes par {strategy} pour préserver la distribution."
            elif "outlier" in operation.lower():
                explanation = f"Traitement des valeurs aberrantes ({strategy}) pour réduire l'impact des points extrêmes."
            elif "duplicate" in operation.lower():
                explanation = "Suppression des doublons pour éviter le sur-apprentissage."
            elif "text" in operation.lower():
                explanation = "Normalisation du texte pour une meilleure cohérence."
            
            ws_cleaning.cell(row=row, column=1, value=item.get("timestamp", ""))
            ws_cleaning.cell(row=row, column=2, value=operation)
            ws_cleaning.cell(row=row, column=3, value=item.get("column", ""))
            ws_cleaning.cell(row=row, column=4, value=strategy)
            ws_cleaning.cell(row=row, column=5, value=item.get("details", ""))
            ws_cleaning.cell(row=row, column=6, value=explanation)
            row += 1
        
        if not cleaning_history:
            ws_cleaning.cell(row=2, column=1, value="Aucune opération de nettoyage exécutée.")
        
        # Sheet 4: ML Configuration
        if ml_prep_results:
            ws_ml = wb.create_sheet("Configuration ML")
            ws_ml['A1'] = "Configuration Machine Learning"
            ws_ml['A1'].font = Font(bold=True, size=14)
            ws_ml['A3'] = "Mode"
            ws_ml['B3'] = ml_prep_results.get("mode", "N/A")
            ws_ml['A4'] = "Tâche détectée"
            ws_ml['B4'] = ml_prep_results.get("task_type", "N/A")
            ws_ml['A5'] = "Variable cible"
            ws_ml['B5'] = ml_prep_results.get("target_col", "N/A")
            ws_ml['A6'] = "Mise à l'échelle numérique"
            ws_ml['B6'] = ml_prep_results.get("numeric_scaler", "N/A")
            ws_ml['A7'] = "Encodage catégoriel"
            ws_ml['B7'] = ml_prep_results.get("categorical_encoder", "N/A")
            row = 8
            for line in self._ml_validation_lines(ml_prep_results):
                label, _, value = line.partition(" : ")
                ws_ml[f'A{row}'] = label
                ws_ml[f'B{row}'] = value
                row += 1

            if ml_prep_results.get("leakage_warnings"):
                row += 1
                ws_ml[f'A{row}'] = "⚠️ Avertissements de fuite de données"
                ws_ml[f'A{row}'].font = Font(bold=True, color="FF0000")
                row += 1
                for warning in ml_prep_results["leakage_warnings"]:
                    ws_ml[f'A{row}'] = f"• {warning['column']}"
                    ws_ml[f'B{row}'] = warning['reason']
                    row += 1
        
        # Save
        report_path = self.output_dir / filename
        wb.save(str(report_path))
        return str(report_path.resolve())
