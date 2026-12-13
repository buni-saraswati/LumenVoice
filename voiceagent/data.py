"""Read-only queries. Parameterised SQL only; the model never writes SQL."""
import sqlite3
from contextlib import closing
from . import config

GROUPS = {"ad": "d.ad_id", "platform": "s.platform", "region": "s.region", "channel": "s.channel"}
# Newest report per delivery and key, but a signed snapshot beats a later operational export.
LATEST = """(SELECT *, ROW_NUMBER() OVER (PARTITION BY delivery_id, {key} ORDER BY
  {signed} reported_on DESC) AS n FROM {table})"""

def _query(sql, args=()):
    with closing(sqlite3.connect(":memory:", uri=True)) as con:
        for i, path in enumerate(sorted(config.DATA_DIR.glob("*.sqlite"))):
            con.execute(f"ATTACH DATABASE ? AS db{i}", (path.as_uri() + "?mode=ro",))
        con.row_factory = sqlite3.Row
        return [dict(r) for r in con.execute(sql, args)]

def find_campaigns(search: str = "") -> dict:
    rows = _query("""SELECT a.campaign_id, a.brand, COUNT(DISTINCT a.ad_id) ads,
        MIN(d.delivery_date) first_date, MAX(d.delivery_date) last_date
        FROM ads a LEFT JOIN delivery_report d USING (ad_id)
        WHERE a.ad_source != 'peer' AND a.brand LIKE ? GROUP BY a.campaign_id, a.brand ORDER BY a.brand LIMIT 40""",
        (f"%{search.strip()}%",))
    return {"campaigns": rows}

def get_performance(campaign_id: str, group_by: str = "ad", region: str = "", platform: str = "",
                    date_from: str = "", date_to: str = "") -> dict:
    if group_by not in GROUPS:
        raise ValueError(f"group_by must be one of {sorted(GROUPS)}")
    where, args = ["a.campaign_id = ?"], [campaign_id]
    for clause, value in (("s.region LIKE ?", region), ("s.platform LIKE ?", platform),
                          ("d.delivery_date >= ?", date_from), ("d.delivery_date <= ?", date_to)):
        if value:
            where.append(clause)
            args.append(value)
    latest = LATEST.format(key="event", table="outcome_reports",
                           signed="(measurement_definition LIKE 'Signed%') DESC,")
    rows = _query(f"""SELECT {GROUPS[group_by]} AS grp, o.event, COUNT(*) deliveries,
        ROUND(SUM(CASE WHEN o.count IS NOT NULL THEN d.spend_usd ELSE 0 END), 2) settled_spend_usd,
        SUM(o.count) outcomes, SUM(o.count IS NULL) pending_deliveries,
        ROUND(SUM(CASE WHEN o.count IS NOT NULL THEN d.spend_usd END) / NULLIF(SUM(o.count), 0), 2) cost_per_outcome_usd,
        MAX(o.reported_on) reported_up_to
        FROM delivery_report d JOIN ads a USING (ad_id) JOIN case_scopes s USING (scope_id)
        JOIN {latest} o ON o.delivery_id = d.delivery_id AND o.n = 1 AND o.stage = 'outcome'
        WHERE {' AND '.join(where)} GROUP BY grp, o.event ORDER BY o.event, cost_per_outcome_usd LIMIT 60""", args)
    return {"campaign_id": campaign_id, "group_by": group_by, "rows": rows}

def get_quality(campaign_id: str) -> dict:
    """Guardrail metrics such as return or rejection rate, per ad."""
    latest = LATEST.format(key="metric", table="secondary_reports", signed="")
    rows = _query(f"""SELECT d.ad_id, r.metric, SUM(r.numerator) numerator,
        SUM(CASE WHEN r.numerator IS NOT NULL THEN r.denominator END) denominator,
        ROUND(100.0 * SUM(r.numerator) / NULLIF(SUM(CASE WHEN r.numerator IS NOT NULL THEN r.denominator END), 0), 2) rate_pct,
        SUM(r.numerator IS NULL) pending_deliveries, MAX(r.reported_on) reported_up_to
        FROM delivery_report d JOIN ads a USING (ad_id)
        JOIN {latest} r ON r.delivery_id = d.delivery_id AND r.n = 1
        WHERE a.campaign_id = ? GROUP BY d.ad_id, r.metric ORDER BY r.metric, rate_pct LIMIT 60""", (campaign_id,))
    return {"campaign_id": campaign_id, "rows": rows}

def get_ad(ad_id: str) -> dict:
    rows = _query("SELECT ad_id, campaign_id, brand, ad_copy, cta, media_path FROM ads WHERE ad_id = ?", (ad_id,))
    return rows[0] if rows else {"error": "unknown ad_id"}

def get_brief(campaign_id: str) -> dict:
    for path in sorted((config.DATA_DIR / "campaign_briefs").glob("*.md")):
        text = path.read_text(encoding="utf-8")
        if f"`{campaign_id}`" in text:
            return {"brief": text[:4000], "truncated": len(text) > 4000}
    return {"error": "no brief for this campaign_id"}

TOOLS = (find_campaigns, get_performance, get_quality, get_ad, get_brief)
