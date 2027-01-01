"""Composants natifs de Grafana, sans plugin ni script côté navigateur."""

SOURCE = {"type": "prometheus", "uid": "prometheus"}


def _variable(name, label, multi):
    result = {"name": name, "label": label, "multi": multi, "includeAll": multi}
    if multi:
        result.update(allValue=".*", current={"text": ["All"], "value": ["$__all"]})
    return result


def var(name, label, query, multi=True):
    return dict(_variable(name, label, multi), type="query", datasource=SOURCE, sort=1,
                query={"query": query, "refId": "PrometheusVariableQueryEditor-VariableQuery"},
                definition=query, refresh=1)


def choice(name, label, values, multi=True):
    result = dict(_variable(name, label, multi), type="custom", query=",".join(values))
    if not multi:
        result.update(current={"text": values[0], "value": values[0]})
    return result


def row(title):
    return {"type": "row", "title": title, "collapsed": False, "panels": [],
            "gridPos": {"w": 24, "h": 1}}


def _panel(kind, title, expr, unit, w, h, legend, desc):
    queries = [(expr, legend)] if isinstance(expr, str) else expr
    targets = [
        {"expr": query, "legendFormat": series, "refId": chr(65 + i),
         "instant": kind != "timeseries", "range": kind == "timeseries",
         "format": "table" if kind == "table" else "time_series", "editorMode": "code"}
        for i, (query, series) in enumerate(queries)
    ]
    panel = {"type": kind, "title": title, "gridPos": {"w": w, "h": h},
             "datasource": SOURCE, "targets": targets,
             "fieldConfig": {"defaults": {"unit": unit, "noValue": "—"}, "overrides": []}}
    if desc:
        panel["description"] = desc
    return panel


def stat(title, expr, unit="short", *, w=6, h=4, legend="", desc="", color="green",
         mapping=None, thresholds=()):
    panel = _panel("stat", title, expr, unit, w, h, legend, desc)
    defaults = panel["fieldConfig"]["defaults"]
    steps = [{"value": None, "color": color}]
    steps.extend({"value": value, "color": shade} for value, shade in thresholds)
    defaults.update(color={"mode": "thresholds"}, thresholds={"mode": "absolute", "steps": steps})
    if mapping:
        values = {str(key): {"text": value, "index": i} for i, (key, value) in enumerate(mapping.items())}
        defaults["mappings"] = [{"type": "value", "options": values}]
    panel["options"] = {"colorMode": "value", "graphMode": "none", "textMode": "auto",
                        "orientation": "auto", "reduceOptions": {"calcs": ["lastNotNull"], "values": False}}
    return panel


def graph(title, expr, unit="short", *, w=12, h=8, legend="", desc="", stack=False,
          minval=None, maxval=None, max_points=480, min_step=None):
    panel = _panel("timeseries", title, expr, unit, w, h, legend, desc)
    defaults = panel["fieldConfig"]["defaults"]
    defaults["color"] = {"mode": "palette-classic"}
    defaults["custom"] = {"drawStyle": "line", "lineWidth": 2, "showPoints": "never",
                          "fillOpacity": 35 if stack else 8, "spanNulls": False,
                          "stacking": {"mode": "normal" if stack else "none", "group": "A"}}
    if minval is not None:
        defaults["min"] = minval
    if maxval is not None:
        defaults["max"] = maxval
    panel["options"] = {
        "legend": {"displayMode": "list", "placement": "bottom", "showLegend": True},
        "tooltip": {"mode": "multi", "sort": "desc"},
    }
    # Borne le coût des séries sur les longues plages, y compris sur mobile.
    panel["maxDataPoints"] = max_points
    if min_step:
        for target in panel["targets"]:
            target["interval"] = min_step
    return panel


def table(title, expr, unit="short", *, w=24, h=8, columns=None, desc="", legend=""):
    panel = _panel("table", title, expr, unit, w, h, legend, desc)
    panel["options"] = {"showHeader": True, "cellHeight": "sm"}
    panel["fieldConfig"]["defaults"]["custom"] = {"wrapText": True, "wrapHeaderText": True}
    if columns:
        panel["transformations"] = [
            {"id": "filterFieldsByName", "options": {"include": {"names": list(columns)}}},
            {"id": "organize", "options": {"indexByName": {name: i for i, name in enumerate(columns)},
                                           "renameByName": columns}},
        ]
    return panel


def board(uid, title, description, panels, *, variables=None, tags=()):
    x = y = height = 0
    for i, panel in enumerate(panels, 1):
        panel["id"] = i
        pos = panel["gridPos"]
        if x + pos["w"] > 24:
            x, y, height = 0, y + height, 0
        pos.update(x=x, y=y)
        height = max(height, pos["h"])
        x += pos["w"]
    return {
        "uid": uid, "title": title, "description": description,
        "tags": ["comweb", *tags], "schemaVersion": 41, "editable": False,
        "timezone": "browser", "time": {"from": "now-6h", "to": "now"},
        "refresh": "1m", "graphTooltip": 1,
        "timepicker": {"refresh_intervals": ["1m", "2m", "5m", "15m", "30m", "1h"]},
        "links": [
            {"type": "link", "title": "Vue d’ensemble", "url": "/d/comweb-home/",
             "icon": "dashboard", "keepTime": True},
            {"type": "dashboards", "asDropdown": True, "title": "Tous les tableaux",
             "tags": ["comweb"], "includeVars": False, "keepTime": True},
        ],
        "templating": {"list": variables or []}, "panels": panels,
    }
