"""Decide whether a categorical column has a meaningful order (for Ordinal Encoding).

Two engines: a built-in rule-based detector (lexicons of ordered levels + numeric ranges) and an
optional LLM (any OpenAI-compatible chat completions API, e.g. OpenAI, Groq, Mistral, OpenRouter or a
local Ollama server). The LLM answer is validated against the real categories and falls back to the
rules when the LLM is unavailable or fails.
"""
import json
import os
import re
import unicodedata
from typing import Any, Dict, List, Optional

import pandas as pd
import requests

MAX_CATEGORIES = 40

LLM_PRESETS = {
    "openai": {"base_url": "https://api.openai.com/v1", "model": "gpt-4o-mini"},
    "groq": {"base_url": "https://api.groq.com/openai/v1", "model": "llama-3.1-8b-instant"},
    "mistral": {"base_url": "https://api.mistral.ai/v1", "model": "mistral-small-latest"},
    "openrouter": {"base_url": "https://openrouter.ai/api/v1", "model": "openai/gpt-4o-mini"},
    "ollama": {"base_url": "http://localhost:11434/v1", "model": "llama3.1"},
}

# Ordered scales (lowest -> highest). Entries are normalized (lowercase, no accents).
LEXICONS = [
    ("intensité", ["tres faible", "faible", "bas", "moyen", "modere", "eleve", "haut", "fort", "tres eleve", "tres fort"]),
    ("intensity", ["very low", "low", "medium", "moderate", "mid", "high", "very high"]),
    ("taille", ["xxs", "xs", "s", "m", "l", "xl", "xxl", "xxxl"]),
    ("taille", ["tres petit", "petit", "moyen", "grand", "tres grand"]),
    ("size", ["extra small", "small", "medium", "large", "extra large"]),
    ("satisfaction", ["tres insatisfait", "insatisfait", "neutre", "satisfait", "tres satisfait"]),
    ("satisfaction", ["very dissatisfied", "dissatisfied", "neutral", "satisfied", "very satisfied"]),
    ("accord", ["pas du tout d'accord", "pas d'accord", "neutre", "d'accord", "tout a fait d'accord"]),
    ("agreement", ["strongly disagree", "disagree", "neutral", "agree", "strongly agree"]),
    ("qualité", ["tres mauvais", "mauvais", "mediocre", "passable", "moyen", "assez bien", "bien", "bon", "tres bien", "tres bon", "excellent"]),
    ("quality", ["very poor", "poor", "bad", "fair", "average", "good", "very good", "excellent"]),
    ("fréquence", ["jamais", "rarement", "parfois", "souvent", "tres souvent", "toujours"]),
    ("frequency", ["never", "rarely", "sometimes", "often", "very often", "always"]),
    ("éducation", ["aucun", "primaire", "college", "lycee", "bac", "bac+2", "licence", "bac+3", "master", "bac+5", "doctorat"]),
    ("education", ["none", "primary", "elementary", "middle school", "high school", "associate", "bachelor", "bachelors", "master", "masters", "phd", "doctorate"]),
    ("séniorité", ["stagiaire", "intern", "junior", "intermediaire", "mid", "confirme", "senior", "lead", "principal", "expert", "manager", "director", "directeur"]),
    ("niveau", ["debutant", "beginner", "novice", "intermediaire", "intermediate", "avance", "advanced", "expert"]),
    ("risque", ["tres faible", "faible", "modere", "moyen", "eleve", "critique"]),
    ("severity", ["info", "minor", "low", "medium", "major", "high", "critical", "blocker"]),
    ("priorité", ["basse", "normale", "haute", "urgente"]),
    ("priority", ["low", "normal", "medium", "high", "urgent", "critical"]),
    ("fidélité", ["bronze", "silver", "argent", "gold", "or", "platinum", "platine", "diamond", "diamant"]),
    ("température", ["glacial", "froid", "frais", "tiede", "chaud", "tres chaud", "brulant"]),
    ("temperature", ["freezing", "cold", "cool", "mild", "warm", "hot", "very hot"]),
    ("âge", ["bebe", "enfant", "child", "adolescent", "teen", "jeune", "young", "adulte", "adult", "senior", "elderly", "age"]),
    ("mois", ["janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet", "aout", "septembre", "octobre", "novembre", "decembre"]),
    ("month", ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]),
    ("month", ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]),
    ("jour", ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]),
    ("weekday", ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]),
    ("classe", ["first", "1st", "premiere", "second", "2nd", "deuxieme", "third", "3rd", "troisieme"]),
    ("alphabet", ["a", "b", "c", "d", "e", "f"]),
]


def _norm(v: Any) -> str:
    s = unicodedata.normalize("NFKD", str(v)).encode("ascii", "ignore").decode().lower().strip()
    return re.sub(r"[\s_]+", " ", s.replace("-", " ").replace("’", "'"))


def _range_key(v: str) -> Optional[float]:
    """Sort key for numeric-looking categories: '18-25', '<10k', '50+', 'Q3', 'niveau 2', '3 étoiles'."""
    s = unicodedata.normalize("NFKD", str(v)).encode("ascii", "ignore").decode().lower().replace(",", ".").replace(" ", "")
    m = re.search(r"(-?\d+(?:\.\d+)?)\s*(k|m)?", s)
    if not m:
        return None
    x = float(m.group(1)) * {"k": 1e3, "m": 1e6}.get(m.group(2) or "", 1)
    if s.startswith(("<", "moinsde", "lessthan", "under", "upto")):
        x -= 0.5
    if s.endswith("+") or s.startswith((">", "plusde", "morethan", "over")):
        x += 0.5
    return x


def rule_based(values: List[str]) -> Dict[str, Any]:
    distinct = [str(v) for v in values]
    if len(distinct) < 3:
        return {"ordinal": False, "order": distinct, "confidence": 0.6,
                "reason": "Moins de 3 catégories : un ordre n'apporte pas d'information (encodage nominal conseillé)."}
    normed = {v: _norm(v) for v in distinct}

    best = None
    for name, scale in LEXICONS:
        idx = {w: i for i, w in enumerate(scale)}
        hits = [v for v in distinct if normed[v] in idx]
        cover = len(hits) / len(distinct)
        if cover >= 0.8 and len(hits) >= 3 and (best is None or cover > best[2]):
            best = (name, idx, cover)
    if best:
        name, idx, cover = best
        order = sorted(distinct, key=lambda v: (normed[v] not in idx, idx.get(normed[v], 0), v))
        return {"ordinal": True, "order": order, "confidence": round(0.75 + 0.2 * cover, 2),
                "reason": f"Valeurs reconnues sur une échelle ordonnée ({name})."}

    keys = {v: _range_key(v) for v in distinct}
    with_num = [v for v in distinct if keys[v] is not None]
    letters = sum(bool(re.search(r"[a-z]{3,}", normed[v].replace("k", ""))) for v in with_num)
    if len(with_num) == len(distinct) and letters <= len(distinct) // 2:
        order = sorted(distinct, key=lambda v: keys[v])
        return {"ordinal": True, "order": order, "confidence": 0.8,
                "reason": "Catégories numériques ou tranches (ex. 18-25, <10k, 50+) : ordre croissant."}

    return {"ordinal": False, "order": sorted(distinct), "confidence": 0.55,
            "reason": "Aucune échelle ordonnée reconnue : catégories nominales (One-Hot / Target conseillé)."}


def llm_config(override: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    override = {k: v for k, v in (override or {}).items() if v}
    provider = override.get("provider") or os.getenv("LLM_PROVIDER") or ("openai" if os.getenv("OPENAI_API_KEY") else "")
    preset = LLM_PRESETS.get(provider, {})
    key = override.get("api_key") or os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY") or ""
    base = override.get("base_url") or os.getenv("LLM_BASE_URL") or preset.get("base_url", "")
    model = override.get("model") or os.getenv("LLM_MODEL") or preset.get("model", "")
    return {"provider": provider or ("custom" if base else ""), "base_url": base.rstrip("/"), "model": model, "api_key": key,
            "configured": bool(base and model and (key or provider == "ollama" or "localhost" in base or "127.0.0.1" in base))}


def _extract_json(text: str) -> Any:
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    try:
        return json.loads(text)
    except ValueError:
        m = re.search(r"[\[{].*[\]}]", text, re.S)
        if not m:
            raise
        return json.loads(m.group(0))


def ask_llm(columns: Dict[str, List[str]], cfg: Dict[str, Any], timeout: float = 45) -> Dict[str, Dict[str, Any]]:
    payload = [{"column": c, "categories": v} for c, v in columns.items()]
    prompt = (
        "You are a data scientist preparing features for machine learning. For each categorical column below, "
        "decide whether its categories have a natural, meaningful order (ordinal: e.g. low < medium < high, "
        "sizes, education levels, age ranges, ratings) or not (nominal: e.g. cities, colours, product names). "
        "If ordinal, give ALL categories exactly as written, sorted from lowest to highest. "
        "Answer ONLY with JSON: {\"columns\": [{\"column\": str, \"ordinal\": bool, \"order\": [str], "
        "\"confidence\": number between 0 and 1, \"reason\": short explanation in French}]}.\n\n"
        + json.dumps(payload, ensure_ascii=False)
    )
    headers = {"Content-Type": "application/json"}
    if cfg.get("api_key"):
        headers["Authorization"] = f"Bearer {cfg['api_key']}"
    resp = requests.post(
        f"{cfg['base_url']}/chat/completions", headers=headers, timeout=timeout,
        json={"model": cfg["model"], "temperature": 0, "messages": [
            {"role": "system", "content": "You answer with strict JSON only."},
            {"role": "user", "content": prompt}]},
    )
    if resp.status_code >= 400:
        raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:200]}")
    content = resp.json()["choices"][0]["message"]["content"]
    data = _extract_json(content)
    items = data.get("columns", data) if isinstance(data, dict) else data
    return {str(it.get("column")): it for it in items if isinstance(it, dict)}


def _validate_order(order: Any, categories: List[str]) -> List[str]:
    """Keep only real categories, in the LLM order, and append any category the LLM forgot."""
    lookup = {_norm(c): c for c in categories}
    out = []
    for v in order if isinstance(order, list) else []:
        c = lookup.get(_norm(v))
        if c is not None and c not in out:
            out.append(c)
    return out + [c for c in categories if c not in out]


def candidate_columns(df: pd.DataFrame, exclude: Optional[List[str]] = None) -> List[str]:
    cols = []
    for c in df.columns:
        if c in (exclude or []):
            continue
        s = df[c]
        if pd.api.types.is_numeric_dtype(s) or pd.api.types.is_datetime64_any_dtype(s):
            continue
        n = s.nunique(dropna=True)
        if 2 <= n <= MAX_CATEGORIES:
            cols.append(c)
    return cols


def suggest_orders(
    df: pd.DataFrame,
    columns: Optional[List[str]] = None,
    use_llm: bool = True,
    llm: Optional[Dict[str, Any]] = None,
    exclude: Optional[List[str]] = None,
) -> Dict[str, Any]:
    columns = [c for c in (columns or candidate_columns(df, exclude)) if c in df.columns]
    cats = {}
    counts = {}
    for c in columns:
        vc = df[c].dropna().astype(str).value_counts()
        cats[c] = list(vc.index[:MAX_CATEGORIES])
        counts[c] = {k: int(v) for k, v in vc.head(MAX_CATEGORIES).items()}

    cfg = llm_config(llm)
    llm_answers, llm_error, engine = {}, None, "rules"
    if use_llm and cfg["configured"] and cats:
        try:
            llm_answers = ask_llm(cats, cfg)
            engine = "llm"
        except Exception as exc:  # network, auth, bad JSON... -> rule-based fallback
            llm_error = str(exc)[:300]

    results = []
    for c in columns:
        rules = rule_based(cats[c])
        ans = llm_answers.get(c)
        if ans is not None:
            order = _validate_order(ans.get("order"), cats[c])
            try:
                conf = max(0.0, min(1.0, float(ans.get("confidence", 0.7))))
            except (TypeError, ValueError):
                conf = 0.7
            final = {"ordinal": bool(ans.get("ordinal")), "order": order, "confidence": round(conf, 2),
                     "reason": str(ans.get("reason") or "")[:300], "source": "llm"}
        else:
            final = {**rules, "source": "rules"}
        results.append({
            "column": c,
            "n_categories": int(df[c].nunique(dropna=True)),
            "counts": counts[c],
            **final,
            "rules": rules,
            "agrees_with_rules": final["source"] == "rules" or final["ordinal"] == rules["ordinal"],
        })
    return {
        "engine": engine,
        "llm": {"provider": cfg["provider"], "model": cfg["model"], "configured": cfg["configured"], "error": llm_error},
        "columns": results,
    }
