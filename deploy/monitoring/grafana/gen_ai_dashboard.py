# Generates grafana/dashboards/pyxis-ai.json (the "Pyxis · AI" dashboard): edit here, then run
#   python3 deploy/monitoring/grafana/gen_ai_dashboard.py deploy/monitoring/grafana/dashboards/pyxis-ai.json
# and restart Grafana. Panel settings mirror pyxis.json (Grafana 13 needs mappings, legend and tooltip
# spelled out, or panels render blank). CC BY-SA 4.0.

import json, sys
DS = {"type": "prometheus", "uid": "prometheus"}
panels, pid, y = [], [1], [0]

def nid():
    pid[0] += 1
    return pid[0]

def row(title):
    panels.append({"type": "row", "title": title, "id": nid(), "collapsed": False, "gridPos": {"h": 1, "w": 24, "x": 0, "y": y[0]}, "panels": []})
    y[0] += 1

def tgt(exprs):
    return [{"refId": chr(65 + i), "datasource": DS, "expr": e, "legendFormat": l} for i, (e, l) in enumerate(exprs)]

def stat(title, expr, x, w, unit="none", desc="", thresholds=None, decimals=None):
    fc = {"unit": unit, "mappings": [], "thresholds": {"mode": "absolute", "steps": thresholds or [{"color": "green", "value": None}]}}
    if decimals is not None:
        fc["decimals"] = decimals
    panels.append({"type": "stat", "title": title, "id": nid(), "description": desc, "datasource": DS,
        "gridPos": {"h": 4, "w": w, "x": x, "y": y[0]},
        "targets": [{"refId": "A", "datasource": DS, "expr": expr, "instant": True}],
        "options": {"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False}, "colorMode": "value", "graphMode": "none", "textMode": "value", "justifyMode": "center"},
        "fieldConfig": {"defaults": fc, "overrides": []}})

def ts(title, exprs, x, w, h=8, unit="none", desc="", stack=False):
    panels.append({"type": "timeseries", "title": title, "id": nid(), "description": desc, "datasource": DS,
        "gridPos": {"h": h, "w": w, "x": x, "y": y[0]}, "targets": tgt(exprs),
        "options": {"legend": {"displayMode": "list", "placement": "bottom", "showLegend": True}, "tooltip": {"mode": "multi", "sort": "desc"}},
        "fieldConfig": {"defaults": {"unit": unit, "min": 0, "custom": {"drawStyle": "line", "lineWidth": 2, "fillOpacity": 10, "stacking": {"mode": "normal" if stack else "none", "group": "A"}, "showPoints": "never", "spanNulls": True}}, "overrides": []}})

def bars(title, expr, legend, x, w, h=8, unit="none", desc="", maxv=None):
    fc = {"unit": unit, "mappings": [], "thresholds": {"mode": "absolute", "steps": [{"color": "green", "value": None}]}}
    if maxv is not None:
        fc.update({"min": 0, "max": maxv})
    panels.append({"type": "bargauge", "title": title, "id": nid(), "description": desc, "datasource": DS,
        "gridPos": {"h": h, "w": w, "x": x, "y": y[0]},
        "targets": [{"refId": "A", "datasource": DS, "expr": expr, "instant": True, "legendFormat": legend}],
        "options": {"orientation": "horizontal", "displayMode": "basic", "showUnfilled": True, "valueMode": "color", "namePlacement": "auto", "sizing": "auto", "minVizWidth": 8, "minVizHeight": 16, "maxVizHeight": 300, "legend": {"showLegend": False, "displayMode": "list", "placement": "bottom"}, "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False}},
        "fieldConfig": {"defaults": fc, "overrides": []}})

R = "$__range"
row("Asking Pyxis: questions and answers")
q = 'sum(increase(pyxis_ai_requests_total[%s]))' % R
stat("Questions", 'round(%s)' % q, 0, 4, desc="Questions asked in the selected time range.", decimals=0)
stat("Answered", 'sum(increase(pyxis_ai_requests_total{outcome="answered"}[%s])) / clamp_min(%s, 1)' % (R, q), 4, 4, "percentunit", "Share of questions that got a real answer (not 'I can't do that yet', not an error).",
     [{"color": "red", "value": None}, {"color": "orange", "value": 0.7}, {"color": "green", "value": 0.9}], 1)
stat("Understood", '1 - sum(increase(pyxis_ai_requests_total{outcome="not_understood"}[%s])) / clamp_min(%s, 1)' % (R, q), 8, 4, "percentunit", "Share of questions Pyxis understood. The rest show suggestion chips instead.",
     [{"color": "red", "value": None}, {"color": "orange", "value": 0.7}, {"color": "green", "value": 0.85}], 1)
stat("Model fell back to rules", 'sum(increase(pyxis_ai_requests_total{engine="llm",outcome="fallback"}[%s])) / clamp_min(sum(increase(pyxis_ai_requests_total{engine="llm"}[%s])), 1)' % (R, R), 12, 4, "percentunit",
     "When a language model is on (ASSISTANT_ENGINE=llm, any provider): share of questions where it failed or timed out and the rules engine answered. 0 with the rules engine.",
     [{"color": "green", "value": None}, {"color": "orange", "value": 0.1}, {"color": "red", "value": 0.25}], 1)
stat("Answer time p95", 'histogram_quantile(0.95, sum by (le) (rate(pyxis_ai_response_seconds_bucket[%s])))' % R, 16, 4, "s", "95% of answers arrived faster than this.",
     [{"color": "green", "value": None}, {"color": "orange", "value": 3}, {"color": "red", "value": 6}], 2)
stat("Model tokens", 'round(sum(increase(pyxis_llm_tokens_total[%s]))) or vector(0)' % R, 20, 4, "short", "Model tokens used (input + output + cache) in the range. 0 with the rules engine.", decimals=0)
y[0] += 4
ts("Questions per minute by engine and outcome", [('sum by (engine, outcome) (rate(pyxis_ai_requests_total[5m])) * 60', "{{engine}} · {{outcome}}")], 0, 12, unit="short", stack=True,
   desc="answered, not_understood (chips shown), fallback (the model failed, rules answered), error.")
ts("Answer time p50 / p95 by engine (s)", [('histogram_quantile(0.5, sum by (le, engine) (rate(pyxis_ai_response_seconds_bucket[5m])))', "p50 {{engine}}"),
   ('histogram_quantile(0.95, sum by (le, engine) (rate(pyxis_ai_response_seconds_bucket[5m])))', "p95 {{engine}}")], 12, 12, unit="s")
y[0] += 8
bars("What people ask (top 12 intents)", 'round(topk(12, sum by (engine, intent) (increase(pyxis_ai_intents_total[%s]))))' % R, "{{intent}} ({{engine}})", 0, 12, h=9,
     desc="The rules engine's intent, or the first tool the model used. 'unknown' = not understood.")
ts("Language and workspace", [('sum by (lang) (rate(pyxis_ai_requests_total[5m])) * 60', "{{lang}}"), ('sum by (workspace) (rate(pyxis_ai_requests_total[5m])) * 60', "{{workspace}}")], 12, 12, h=9, unit="short",
   desc="Questions per minute in English vs Greek, and from the business vs personal side.")
y[0] += 9

row("Language model: calls, tokens and tools by provider (when ASSISTANT_ENGINE=llm)")
ts("Model calls per minute by provider and stop reason", [('sum by (provider, stop_reason) (rate(pyxis_llm_calls_total[5m])) * 60', "{{provider}} · {{stop_reason}}")], 0, 8, unit="short", stack=True,
   desc="tool_use = the model asked for data; end_turn = final answer; max_tokens = cut off; refusal / error = it fell back to rules.")
ts("Model call time p50 / p95 by provider (s)", [('histogram_quantile(0.5, sum by (le, provider) (rate(pyxis_llm_call_seconds_bucket[5m])))', "p50 {{provider}}"), ('histogram_quantile(0.95, sum by (le, provider) (rate(pyxis_llm_call_seconds_bucket[5m])))', "p95 {{provider}}")], 8, 8, unit="s",
   desc="One request to the model API (hosted or local). An answer can need several (tool rounds). Local models are usually slower: raise LLM_TIMEOUT_S.")
ts("Tokens per minute by provider and kind", [('sum by (provider, kind) (rate(pyxis_llm_tokens_total[5m])) * 60', "{{provider}} · {{kind}}")], 16, 8, unit="short", stack=True,
   desc="input, output, cache_read (cheap, reused prompt), cache_write. From each response's usage (Anthropic and OpenAI-compatible servers alike).")
y[0] += 8
bars("Tools the model used", 'round(sum by (tool, outcome) (increase(pyxis_ai_tool_calls_total[%s])))' % R, "{{tool}} · {{outcome}}", 0, 12, h=8, desc="invalid_input = the model sent arguments the tool refused.")
ts("Tokens per answer", [('sum(rate(pyxis_llm_tokens_total{kind=~"input|output"}[15m])) / clamp_min(sum(rate(pyxis_ai_requests_total{engine="llm",outcome=~"answered|not_understood"}[15m])), 1e-9)', "tokens / answer")], 12, 12, h=8, unit="short",
   desc="Average input + output tokens behind one model answer: the cost driver (local models: no bill, but time).")
y[0] += 8

row("How people respond to Pyxis's suggestions")
D = "24h"
bars("Agent proposals approved (% of created, 24 h)", 'sum by (agent) (increase(pyxis_proposals_total{event="approved"}[%s])) / clamp_min(sum by (agent) (increase(pyxis_proposals_total{event="created"}[%s])), 1)' % (D, D), "{{agent}}", 0, 8, h=8, unit="percentunit", maxv=1,
     desc="Of the decisions each helper proposed, how many the owner said yes to.")
ts("Proposals: created, approved, dismissed", [('sum by (event) (increase(pyxis_proposals_total{event=~"created|approved|dismissed"}[15m]))', "{{event}}")], 8, 8, unit="short",
   desc="Every agent action is a proposal that waits for a yes (audit log).")
bars("Personal suggestions and tips (24 h)", 'round(sum by (source, response) (increase(pyxis_suggestion_responses_total[%s])))' % D, "{{source}} · {{response}}", 16, 8, h=8,
     desc="Savings suggestions and spending tips on the personal side: approved vs not now.")
y[0] += 8

dash = {"uid": "pyxis-ai", "title": "Pyxis · AI", "tags": ["pyxis", "ai"], "timezone": "browser", "editable": False, "schemaVersion": 41, "version": 1,
        "refresh": "30s", "time": {"from": "now-6h", "to": "now"},
        "description": "Questions to Pyxis, answer rates and times, model calls and tokens, and how people respond to suggestions (docs/monitoring.md).",
        "annotations": {"list": []}, "templating": {"list": []},
        "links": [{"title": "Pyxis (main)", "type": "link", "url": "/d/pyxis", "targetBlank": False}],
        "panels": panels}
json.dump(dash, open(sys.argv[1], "w"), indent=1)
print(len(panels), "panels")
