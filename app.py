from pathlib import Path
import pandas as pd
from dash import Dash, dcc, html, Input, Output
import plotly.express as px

# -----------------------------
# Config
# -----------------------------
PROJECT_DIR = Path(__file__).resolve().parent
OUT_DIR = PROJECT_DIR / "outputs"

FILES = {
    "supplier_scorecard": OUT_DIR / "supplier_scorecard.csv",
    "inventory_onhand": OUT_DIR / "inventory_onhand.csv",
    "demand_baseline": OUT_DIR / "demand_baseline.csv",
    "component_supply_gap": OUT_DIR / "component_supply_gap.csv",
    "constrained_component_supplier_risk": OUT_DIR / "constrained_component_supplier_risk.csv",
    "wo_readiness": OUT_DIR / "wo_readiness.csv",
    "bom_change_impact": OUT_DIR / "bom_change_impact.csv",
}

def safe_read_csv(path: Path) -> pd.DataFrame:
    if path.exists():
        return pd.read_csv(path)
    return pd.DataFrame()

def load_all():
    data = {k: safe_read_csv(v) for k, v in FILES.items()}

    # Normalize expected columns if present
    if not data["supplier_scorecard"].empty:
        for c in ["otd_pct", "avg_days_late", "late_line_pct", "avg_fill_rate", "partial_rate",
                  "open_lines", "past_due_open_lines"]:
            if c in data["supplier_scorecard"].columns:
                data["supplier_scorecard"][c] = pd.to_numeric(data["supplier_scorecard"][c], errors="coerce")

    if not data["component_supply_gap"].empty:
        for c in ["total_component_demand", "onhand_qty", "open_po_qty", "total_supply_qty", "supply_gap_qty",
                  "sku_count", "program_count"]:
            if c in data["component_supply_gap"].columns:
                data["component_supply_gap"][c] = pd.to_numeric(data["component_supply_gap"][c], errors="coerce")

        if "is_constrained" in data["component_supply_gap"].columns:
            col = data["component_supply_gap"]["is_constrained"]
            if col.dtype == object:
                data["component_supply_gap"]["is_constrained"] = col.astype(str).str.lower().isin(["true", "1", "yes"])

    return data

def kpi_card(title: str, value: str, subtitle: str = ""):
    return html.Div(
        style={
            "border": "1px solid #ddd",
            "borderRadius": "10px",
            "padding": "12px 14px",
            "minWidth": "220px",
            "background": "white"
        },
        children=[
            html.Div(title, style={"fontSize": "12px", "color": "#444"}),
            html.Div(value, style={"fontSize": "28px", "fontWeight": "700", "marginTop": "6px"}),
            html.Div(
                subtitle,
                style={"fontSize": "12px", "color": "#666", "marginTop": "4px"}
            ) if subtitle else None
        ]
    )


def back_button():
    return html.A(
        "← Back to site",
        href="/",
        style={
            "display": "inline-block",
            "marginBottom": "12px",
            "fontSize": "14px",
            "fontWeight": "600",
            "color": "#2563eb",
            "textDecoration": "none",
        }
    )

# -----------------------------
# App
# -----------------------------
APP_PREFIX = "/mock_planning_analyst_dashboard/"

app = Dash(
    __name__,
    suppress_callback_exceptions=True,
    requests_pathname_prefix=APP_PREFIX,
    routes_pathname_prefix=APP_PREFIX,
)
app.title = "Planning Analyst III Dashboard (Practice)"

app.layout = html.Div(
    style={"fontFamily": "Arial", "background": "#f6f7f9", "minHeight": "100vh", "padding": "18px"},
    children=[
        back_button(),

        html.Div(
            children=[
                html.H2("Q1–Q2 Build Readiness & Supply Risk Overview", style={"margin": "0 0 6px 0"}),
                html.Div(
                    "Planning Analyst III practice dashboard: demand → BOM explosion → supply gap → supplier exposure",
                    style={"color": "#555", "marginBottom": "12px"}
                )
            ]
        ),

        dcc.Store(id="store-data"),

        html.Div(
            style={"display": "flex", "gap": "10px", "alignItems": "center", "marginBottom": "12px"},
            children=[
                html.Button("Reload CSVs", id="btn-reload", n_clicks=0, style={"padding": "8px 12px"}),
                html.Div(id="load-status", style={"color": "#555"})
            ]
        ),

        # IMPORTANT: explicit values so tab callback gets stable ids
        dcc.Tabs(
            id="tabs",
            value="tab-exec",
            children=[
                dcc.Tab(label="Executive Overview", value="tab-exec"),
                dcc.Tab(label="Component Drilldown", value="tab-comp"),
                dcc.Tab(label="Supplier Drilldown", value="tab-supp"),
                dcc.Tab(label="WO Readiness", value="tab-wo"),
                dcc.Tab(label="BOM Change Impact", value="tab-bom"),
            ]
        ),

        html.Div(id="tab-content", style={"marginTop": "12px"})
    ]
)

# -----------------------------
# Data load callback
# -----------------------------
@app.callback(
    Output("store-data", "data"),
    Output("load-status", "children"),
    Input("btn-reload", "n_clicks"),
)
def reload_data(n):
    data = load_all()

    present = [k for k, df in data.items() if not df.empty]
    missing = [k for k, df in data.items() if df.empty]
    msg = f"Loaded: {', '.join(present) if present else 'none'} | Missing/empty: {', '.join(missing) if missing else 'none'}"

    serializable = {k: df.to_dict("records") for k, df in data.items()}
    return serializable, msg

# -----------------------------
# Render tabs
# -----------------------------
@app.callback(
    Output("tab-content", "children"),
    Input("tabs", "value"),
    Input("store-data", "data"),
)
def render_tab(tab, data):
    if not data:
        return html.Div("Click 'Reload CSVs' to load outputs.", style={"color": "#555"})

    # Defensive: some Dash versions / misconfigs can return label strings.
    TAB_WO  = {"tab-wo", "WO Readiness"}
    TAB_BOM = {"tab-bom", "BOM Change Impact"}

    df_score = pd.DataFrame(data.get("supplier_scorecard", []))
    df_gap = pd.DataFrame(data.get("component_supply_gap", []))
    df_expo = pd.DataFrame(data.get("constrained_component_supplier_risk", []))
    df_wo = pd.DataFrame(data.get("wo_readiness", []))
    df_bomchg = pd.DataFrame(data.get("bom_change_impact", []))

    # Normalize numeric columns if present
    for df, cols in [
        (df_gap, ["total_component_demand", "onhand_qty", "open_po_qty", "total_supply_qty", "supply_gap_qty", "sku_count", "program_count"]),
        (df_expo, ["remaining_open_qty", "total_ordered_qty", "total_received_qty", "po_lines", "otd_pct", "past_due_open_lines"]),
        (df_score, ["otd_pct", "avg_days_late", "late_line_pct", "avg_fill_rate", "partial_rate", "open_lines", "past_due_open_lines"]),
    ]:
        if not df.empty:
            for c in cols:
                if c in df.columns:
                    df[c] = pd.to_numeric(df[c], errors="coerce")

    if not df_gap.empty and "is_constrained" in df_gap.columns and df_gap["is_constrained"].dtype == object:
        df_gap["is_constrained"] = df_gap["is_constrained"].astype(str).str.lower().isin(["true", "1", "yes"])

    # ---------- EXEC ----------
    if tab == "tab-exec":
        constrained = df_gap[df_gap["is_constrained"] == True] if (not df_gap.empty and "is_constrained" in df_gap.columns) else pd.DataFrame()

        n_constrained_components = constrained["component"].nunique() if ("component" in constrained.columns and not constrained.empty) else 0
        programs_impacted = int(constrained["program_count"].sum()) if ("program_count" in constrained.columns and not constrained.empty) else 0
        suppliers_driving_risk = df_expo["supplier"].nunique() if ("supplier" in df_expo.columns and not df_expo.empty) else 0
        avg_otd_constrained = pd.to_numeric(df_expo["otd_pct"], errors="coerce").mean() if ("otd_pct" in df_expo.columns and not df_expo.empty) else float("nan")

        kpis = html.Div(
            style={"display": "flex", "gap": "12px", "flexWrap": "wrap", "marginBottom": "12px"},
            children=[
                kpi_card("# Constrained Components", f"{n_constrained_components}", "Demand exceeds supply"),
                kpi_card("Programs Impacted (sum)", f"{programs_impacted}", "Uses program_count proxy"),
                kpi_card("Suppliers Driving Risk", f"{suppliers_driving_risk}", "Suppliers tied to constrained parts"),
                kpi_card("Avg OTD% (Constrained)", f"{avg_otd_constrained:.1f}%" if avg_otd_constrained == avg_otd_constrained else "—",
                         "Execution health where it matters"),
            ]
        )

        top_tbl = html.Div("component_supply_gap.csv missing.", style={"color": "#a00"})
        if not constrained.empty:
            cols = [c for c in ["component", "demand_month", "total_component_demand", "total_supply_qty", "supply_gap_qty", "sku_count", "program_count"]
                    if c in constrained.columns]
            top = constrained.sort_values("supply_gap_qty").head(15)[cols]

            top_tbl = html.Div(
                style={"background": "white", "padding": "12px", "borderRadius": "10px", "border": "1px solid #ddd"},
                children=[
                    html.H4("Top Constrained Components (most negative supply gap)", style={"marginTop": 0}),
                    html.Div(style={"overflowX": "auto"}, children=[
                        html.Table(
                            [html.Thead(html.Tr([html.Th(c) for c in top.columns]))] +
                            [html.Tbody([html.Tr([html.Td(row[c]) for c in top.columns]) for _, row in top.iterrows()])],
                            style={"width": "100%", "borderCollapse": "collapse"}
                        )
                    ])
                ]
            )

        if not df_expo.empty and all(c in df_expo.columns for c in ["supplier", "remaining_open_qty"]):
            agg = (
                df_expo.groupby("supplier", as_index=False)["remaining_open_qty"].sum()
                      .sort_values("remaining_open_qty", ascending=False)
                      .head(15)
            )
            fig = px.bar(agg, x="supplier", y="remaining_open_qty", title="Top Suppliers by Open Constrained Supply (Top 15)")
            supp_graph = html.Div(
                style={"background": "white", "padding": "12px", "borderRadius": "10px", "border": "1px solid #ddd", "marginTop": "12px"},
                children=[dcc.Graph(figure=fig)]
            )
        else:
            supp_graph = html.Div("constrained_component_supplier_risk.csv missing or empty.", style={"color": "#a00", "marginTop": "12px"})

        return html.Div(children=[kpis, top_tbl, supp_graph])

    # ---------- COMPONENT ----------
    if tab == "tab-comp":
        if df_gap.empty or "component" not in df_gap.columns:
            return html.Div("component_supply_gap.csv missing required columns.", style={"color": "#a00"})

        constrained = df_gap[df_gap["is_constrained"] == True] if "is_constrained" in df_gap.columns else df_gap.copy()
        comp_options = sorted(constrained["component"].dropna().unique().tolist())
        default_comp = comp_options[0] if comp_options else None

        return html.Div(
            style={"display": "grid", "gridTemplateColumns": "1fr", "gap": "12px"},
            children=[
                html.Div(
                    style={"background": "white", "padding": "12px", "borderRadius": "10px", "border": "1px solid #ddd"},
                    children=[
                        html.H4("Component Drilldown", style={"marginTop": 0}),
                        html.Div("Select a constrained component to view time-phased demand vs supply gap and top suppliers.",
                                 style={"color": "#555", "marginBottom": "10px"}),
                        dcc.Dropdown(
                            id="dd-component",
                            options=[{"label": c, "value": c} for c in comp_options],
                            value=default_comp,
                            clearable=False,
                            placeholder="Select component..."
                        )
                    ]
                ),
                html.Div(
                    style={"background": "white", "padding": "12px", "borderRadius": "10px", "border": "1px solid #ddd"},
                    children=[dcc.Graph(id="fig-component-timeseries")]
                ),
                html.Div(
                    style={"background": "white", "padding": "12px", "borderRadius": "10px", "border": "1px solid #ddd"},
                    children=[
                        html.H4("Top Suppliers for Selected Component", style={"marginTop": 0}),
                        html.Div(id="tbl-component-suppliers")
                    ]
                )
            ]
        )

    # ---------- SUPPLIER ----------
    if tab == "tab-supp":
        if df_score.empty or "supplier" not in df_score.columns:
            return html.Div("supplier_scorecard.csv missing required columns.", style={"color": "#a00"})

        supp_options = sorted(df_score["supplier"].dropna().unique().tolist())
        default_supp = supp_options[0] if supp_options else None

        return html.Div(
            style={"display": "grid", "gridTemplateColumns": "1fr", "gap": "12px"},
            children=[
                html.Div(
                    style={"background": "white", "padding": "12px", "borderRadius": "10px", "border": "1px solid #ddd"},
                    children=[
                        html.H4("Supplier Drilldown", style={"marginTop": 0}),
                        html.Div("Select a supplier to view scorecard performance and constrained component exposure.",
                                 style={"color": "#555", "marginBottom": "10px"}),
                        dcc.Dropdown(
                            id="dd-supplier",
                            options=[{"label": s, "value": s} for s in supp_options],
                            value=default_supp,
                            clearable=False,
                            placeholder="Select supplier..."
                        )
                    ]
                ),
                html.Div(
                    style={"background": "white", "padding": "12px", "borderRadius": "10px", "border": "1px solid #ddd"},
                    children=[
                        html.H4("Supplier Scorecard", style={"marginTop": 0}),
                        html.Div(id="tbl-supplier-scorecard")
                    ]
                ),
                html.Div(
                    style={"background": "white", "padding": "12px", "borderRadius": "10px", "border": "1px solid #ddd"},
                    children=[
                        html.H4("Constrained Component Exposure", style={"marginTop": 0}),
                        html.Div(id="tbl-supplier-exposure")
                    ]
                )
            ]
        )

    # ---------- WO ----------
    if tab in TAB_WO:
        if df_wo.empty:
            return html.Div("wo_readiness.csv not found. Run your ETL and click Reload CSVs.", style={"color": "#a00"})

        if "buildable" in df_wo.columns and df_wo["buildable"].dtype == object:
            df_wo["buildable"] = df_wo["buildable"].astype(str).str.lower().isin(["true", "1", "yes"])

        n_total = len(df_wo)
        n_blocked = int((~df_wo["buildable"]).sum()) if "buildable" in df_wo.columns else 0
        buildable_rate = (df_wo["buildable"].mean() * 100) if "buildable" in df_wo.columns else float("nan")

        blocked = df_wo[df_wo["buildable"] == False].copy() if "buildable" in df_wo.columns else pd.DataFrame()
        if not blocked.empty and "due_date" in blocked.columns:
            blocked = blocked.sort_values("due_date")
        blocked = blocked.head(25)

        return html.Div(
            style={"display": "grid", "gridTemplateColumns": "1fr", "gap": "12px"},
            children=[
                html.Div(
                    style={"background": "white", "padding": "12px", "borderRadius": "10px", "border": "1px solid #ddd"},
                    children=[
                        html.H4("WO Readiness", style={"marginTop": 0}),
                        html.Div(
                            f"Total WOs: {n_total} | Blocked: {n_blocked} | Buildable rate: {buildable_rate:.1f}%",
                            style={"color": "#555"}
                        )
                    ]
                ),
                html.Div(
                    style={"background": "white", "padding": "12px", "borderRadius": "10px", "border": "1px solid #ddd"},
                    children=[
                        html.H4("Top Blocked Work Orders (with gating components)", style={"marginTop": 0}),
                        html.Div(style={"overflowX": "auto"}, children=[
                            html.Table(
                                [html.Thead(html.Tr([html.Th(c) for c in blocked.columns]))] +
                                [html.Tbody([html.Tr([html.Td(row[c]) for c in blocked.columns]) for _, row in blocked.iterrows()])],
                                style={"width": "100%", "borderCollapse": "collapse"}
                            ) if not blocked.empty else html.Div(
                                "No blocked WOs found (or buildable column missing).",
                                style={"color": "#555"}
                            )
                        ])
                    ]
                ),
            ]
        )

    # ---------- BOM ----------
    if tab in TAB_BOM:
        if df_bomchg.empty:
            return html.Div("bom_change_impact.csv not found. Run your ETL and click Reload CSVs.", style={"color": "#a00"})

        show_cols = [c for c in [
            "sku", "component", "change_type",
            "qty_per_prev", "qty_per_latest",
            "onhand_qty", "open_po_qty", "exposure_qty",
            "unit_price", "exposure_cost"
        ] if c in df_bomchg.columns]

        sort_col = "exposure_qty" if "exposure_qty" in df_bomchg.columns else (show_cols[-1] if show_cols else None)
        top = df_bomchg.sort_values(sort_col, ascending=False).head(30)[show_cols] if sort_col else df_bomchg.head(30)

        n_rows = len(df_bomchg)
        total_exposure_qty = pd.to_numeric(df_bomchg["exposure_qty"], errors="coerce").sum() if "exposure_qty" in df_bomchg.columns else float("nan")
        total_exposure_cost = pd.to_numeric(df_bomchg["exposure_cost"], errors="coerce").sum() if "exposure_cost" in df_bomchg.columns else float("nan")

        return html.Div(
            style={"display": "grid", "gridTemplateColumns": "1fr", "gap": "12px"},
            children=[
                html.Div(
                    style={"background": "white", "padding": "12px", "borderRadius": "10px", "border": "1px solid #ddd"},
                    children=[
                        html.H4("BOM Change Impact", style={"marginTop": 0}),
                        html.Div(
                            f"Rows: {n_rows} | Total exposure qty: {total_exposure_qty:.0f} | Total exposure cost: {total_exposure_cost:.0f}"
                            if total_exposure_qty == total_exposure_qty else f"Rows: {n_rows}",
                            style={"color": "#555"}
                        ),
                        html.Div(
                            "Exposure = on-hand + open PO on removed/changed components between latest and prior BOM effectivity.",
                            style={"color": "#666", "fontSize": "12px", "marginTop": "6px"}
                        )
                    ]
                ),
                html.Div(
                    style={"background": "white", "padding": "12px", "borderRadius": "10px", "border": "1px solid #ddd"},
                    children=[
                        html.H4("Top Exposure Items", style={"marginTop": 0}),
                        html.Div(style={"overflowX": "auto"}, children=[
                            html.Table(
                                [html.Thead(html.Tr([html.Th(c) for c in top.columns]))] +
                                [html.Tbody([html.Tr([html.Td(row[c]) for c in top.columns]) for _, row in top.iterrows()])],
                                style={"width": "100%", "borderCollapse": "collapse"}
                            )
                        ])
                    ]
                ),
            ]
        )

    return html.Div(f"Unknown tab value: {tab}", style={"color": "#a00"})


# -----------------------------
# Component drilldown callbacks
# -----------------------------
@app.callback(
    Output("fig-component-timeseries", "figure"),
    Output("tbl-component-suppliers", "children"),
    Input("dd-component", "value"),
    Input("store-data", "data"),
)
def update_component_view(component, data):
    df_gap = pd.DataFrame((data or {}).get("component_supply_gap", []))
    df_expo = pd.DataFrame((data or {}).get("constrained_component_supplier_risk", []))

    if df_gap.empty or component is None:
        return px.line(title="No data"), html.Div("No component selected.", style={"color": "#555"})

    cdf = df_gap[df_gap["component"] == component].copy()

    if "demand_month" in cdf.columns:
        cdf["demand_month"] = cdf["demand_month"].astype(str)
        y_cols = [c for c in ["total_component_demand", "total_supply_qty", "supply_gap_qty"] if c in cdf.columns]
        if not y_cols:
            fig = px.line(title="Missing required numeric columns in component_supply_gap.csv")
        else:
            fig = px.line(
                cdf.sort_values("demand_month"),
                x="demand_month",
                y=y_cols,
                title=f"Component {component}: Demand vs Supply (and Gap) by Month"
            )
    else:
        fig = px.bar(cdf, x="component", y="supply_gap_qty", title=f"Component {component}: Supply Gap")

    if df_expo.empty or "component" not in df_expo.columns:
        tbl = html.Div("constrained_component_supplier_risk.csv not found / missing.", style={"color": "#555"})
    else:
        edf = df_expo[df_expo["component"] == component].copy()
        if edf.empty:
            tbl = html.Div("No supplier exposure rows found for this component.", style={"color": "#555"})
        else:
            cols = [c for c in ["supplier", "remaining_open_qty", "otd_pct", "past_due_open_lines", "po_lines"] if c in edf.columns]
            edf = edf.sort_values("remaining_open_qty", ascending=False).head(10)
            tbl = html.Div(style={"overflowX": "auto"}, children=[
                html.Table(
                    [html.Thead(html.Tr([html.Th(c) for c in cols]))] +
                    [html.Tbody([html.Tr([html.Td(row[c]) for c in cols]) for _, row in edf.iterrows()])],
                    style={"width": "100%", "borderCollapse": "collapse"}
                )
            ])

    return fig, tbl


# -----------------------------
# Supplier drilldown callbacks
# -----------------------------
@app.callback(
    Output("tbl-supplier-scorecard", "children"),
    Output("tbl-supplier-exposure", "children"),
    Input("dd-supplier", "value"),
    Input("store-data", "data"),
)
def update_supplier_view(supplier, data):
    df_score = pd.DataFrame((data or {}).get("supplier_scorecard", []))
    df_expo = pd.DataFrame((data or {}).get("constrained_component_supplier_risk", []))

    if supplier is None or df_score.empty:
        return html.Div("No supplier selected.", style={"color": "#555"}), html.Div("—", style={"color": "#555"})

    row = df_score[df_score["supplier"] == supplier].copy()
    if row.empty:
        score_tbl = html.Div("Supplier not found in scorecard.", style={"color": "#555"})
    else:
        row = row.iloc[0].to_dict()
        show = ["otd_pct", "avg_days_late", "late_line_pct", "avg_fill_rate", "partial_rate", "past_due_open_lines", "open_lines"]
        show = [c for c in show if c in row]
        score_tbl = html.Ul([html.Li(f"{c}: {row[c]}") for c in show])

    if df_expo.empty or "supplier" not in df_expo.columns:
        expo_tbl = html.Div("constrained_component_supplier_risk.csv missing.", style={"color": "#555"})
    else:
        edf = df_expo[df_expo["supplier"] == supplier].copy()
        if edf.empty:
            expo_tbl = html.Div("No constrained exposure for this supplier.", style={"color": "#555"})
        else:
            cols = [c for c in ["component", "remaining_open_qty", "otd_pct", "past_due_open_lines", "po_lines"] if c in edf.columns]
            edf = edf.sort_values("remaining_open_qty", ascending=False).head(15)
            expo_tbl = html.Div(style={"overflowX": "auto"}, children=[
                html.Table(
                    [html.Thead(html.Tr([html.Th(c) for c in cols]))] +
                    [html.Tbody([html.Tr([html.Td(row[c]) for c in cols]) for _, row in edf.iterrows()])],
                    style={"width": "100%", "borderCollapse": "collapse"}
                )
            ])

    return score_tbl, expo_tbl


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8056, debug=False)
