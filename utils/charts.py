from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from utils.config import COLORS, CURRENCY_PREFIX


def _style_figure(
    fig: go.Figure,
    title: str,
    subtitle: str = "",
    x_title: str = "",
    y_title: str = "",
    height: int = 390,
) -> go.Figure:
    full_title = f"<b>{title}</b>"
    if subtitle:
        full_title += f"<br><span style='font-size:12px;color:{COLORS['slate']}'>{subtitle}</span>"

    fig.update_layout(
        title=dict(text=full_title, x=0.01, xanchor="left", font=dict(size=15, color=COLORS["navy"])),
        xaxis_title=x_title,
        yaxis_title=y_title,
        height=height,
        template="plotly_white",
        # Legend ditempatkan di sisi kanan agar tidak bertabrakan dengan judul,
        # subtitle, maupun label legenda lain yang panjang.
        margin=dict(l=45, r=235, t=88, b=60),
        legend=dict(
            orientation="v",
            yanchor="top",
            y=1.0,
            xanchor="left",
            x=1.02,
            title=None,
            font=dict(size=10),
            tracegroupgap=6,
        ),
        hovermode="x unified",
        font=dict(family="Inter, Segoe UI, sans-serif", size=12, color="#1E293B"),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
    )
    fig.update_xaxes(showgrid=False, linecolor="#CBD5E1")
    fig.update_yaxes(gridcolor="#EEF2F6", zerolinecolor="#CBD5E1")
    return fig


def chart_monthly_line(
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    title: str,
    subtitle: str,
    y_title: str,
    color: str,
    prefix: str = "",
) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df[x_col],
            y=df[y_col],
            mode="lines+markers+text",
            text=[f"{prefix}{v:,.0f}" for v in df[y_col]],
            textposition="top center",
            textfont=dict(size=10, color=COLORS["slate"]),
            line=dict(color=color, width=3),
            marker=dict(size=7, color=color, line=dict(width=1.5, color="#FFFFFF")),
            hovertemplate=f"<b>%{{x}}</b><br>{y_title}: {prefix}%{{y:,.0f}}<extra></extra>",
        )
    )
    return _style_figure(fig, title, subtitle, x_title="Month", y_title=y_title)


def chart_sales_vs_orders_monthly(merged_df: pd.DataFrame, title: str = "Sales vs Orders (Monthly Units)") -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=merged_df["_year_month"],
            y=merged_df["Quantity_Sold"],
            name="Quantity Sold",
            marker_color=COLORS["primary"],
            text=merged_df["Quantity_Sold"].map(lambda v: f"{v:,.0f}"),
            textposition="outside",
            hovertemplate="<b>%{x}</b><br>Quantity Sold: %{y:,.0f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            x=merged_df["_year_month"],
            y=merged_df["Order_Quantity"],
            name="Order Quantity",
            marker_color=COLORS["amber"],
            text=merged_df["Order_Quantity"].map(lambda v: f"{v:,.0f}"),
            textposition="outside",
            hovertemplate="<b>%{x}</b><br>Order Quantity: %{y:,.0f}<extra></extra>",
        )
    )
    fig.update_layout(barmode="group")
    return _style_figure(
        fig,
        title,
        subtitle="Comparison of monthly aggregated units sold and units ordered",
        x_title="Month",
        y_title="Units",
    )


def chart_horizontal_bar(
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    title: str,
    subtitle: str,
    x_title: str,
    color: str,
    prefix: str = "",
    height: int = 400,
) -> go.Figure:
    df_sorted = df.sort_values(x_col, ascending=True)
    fig = go.Figure(
        go.Bar(
            x=df_sorted[x_col],
            y=df_sorted[y_col],
            orientation="h",
            marker_color=color,
            text=[f"{prefix}{v:,.0f}" for v in df_sorted[x_col]],
            textposition="outside",
            hovertemplate=f"<b>%{{y}}</b><br>{x_title}: {prefix}%{{x:,.0f}}<extra></extra>",
        )
    )
    fig = _style_figure(fig, title, subtitle, x_title=x_title, y_title="", height=height)
    fig.update_layout(hovermode="y unified")
    return fig


def chart_orders_by_parties(orders_df: pd.DataFrame) -> go.Figure:
    grouped = (
        orders_df.groupby(["_ordering_party", "_receiving_party", "_order_flow"], as_index=False)["_order_qty"]
        .sum()
        .sort_values("_order_qty", ascending=False)
    )
    fig = px.bar(
        grouped,
        x="_ordering_party",
        y="_order_qty",
        color="_receiving_party",
        barmode="stack",
        text_auto=",.0f",
        custom_data=["_order_flow"],
        color_discrete_sequence=[
            COLORS["navy"],
            COLORS["primary"],
            COLORS["teal"],
            COLORS["amber"],
            "#6C5CE7",
            "#E17055",
        ],
    )
    fig.update_traces(
        hovertemplate=(
            "<b>Ordering Party:</b> %{x}<br>"
            "<b>Receiving Party:</b> %{fullData.name}<br>"
            "<b>Flow:</b> %{customdata[0]}<br>"
            "<b>Order Quantity:</b> %{y:,.0f}<extra></extra>"
        )
    )
    fig = _style_figure(
        fig,
        "Orders by Ordering & Receiving Party",
        subtitle="Stacked volume showing who placed the order and who fulfilled it",
        x_title="Ordering Party",
        y_title="Order Quantity (Units)",
        height=420,
    )
    fig.update_layout(hovermode="closest")
    return fig


def chart_bullwhip_ratio_by_product(summary_df: pd.DataFrame) -> go.Figure:
    plot_df = summary_df.dropna(subset=["BE_Ratio"]).sort_values("BE_Ratio", ascending=True)
    bar_colors = [COLORS["danger"] if v > 1.0 else COLORS["teal"] for v in plot_df["BE_Ratio"]]

    fig = go.Figure(
        go.Bar(
            x=plot_df["BE_Ratio"],
            y=plot_df["Product_Name"],
            orientation="h",
            marker_color=bar_colors,
            text=[f"{v:.2f}" for v in plot_df["BE_Ratio"]],
            textposition="outside",
            customdata=plot_df[["Variance_Orders", "Variance_Sales", "Status"]],
            hovertemplate=(
                "<b>%{y}</b><br>"
                "Bullwhip Effect Ratio: <b>%{x:.2f}</b><br>"
                "Variance of Orders: %{customdata[0]:,.2f}<br>"
                "Variance of Sales: %{customdata[1]:,.2f}<br>"
                "Status: %{customdata[2]}<extra></extra>"
            ),
        )
    )
    fig.add_vline(
        x=1.0,
        line_dash="dash",
        line_color=COLORS["navy"],
        line_width=2,
        annotation_text="Threshold = 1.0",
        annotation_position="top right",
    )
    fig = _style_figure(
        fig,
        "Bullwhip Effect Ratio by Product",
        subtitle="Red indicates amplified order variability (BE > 1); Teal indicates BE <= 1",
        x_title="Bullwhip Effect Ratio (Var Orders / Var Sales)",
        y_title="",
        height=max(380, len(plot_df) * 34 + 120),
    )
    fig.update_layout(hovermode="y unified")
    return fig


def chart_variance_comparison(summary_df: pd.DataFrame, use_log_scale: bool = False) -> go.Figure:
    plot_df = summary_df.sort_values("Variance_Orders", ascending=False)
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=plot_df["Product_Name"],
            y=plot_df["Variance_Sales"],
            name="Variance of Sales",
            marker_color=COLORS["primary"],
            text=[f"{v:,.1f}" for v in plot_df["Variance_Sales"]],
            textposition="outside",
            hovertemplate="<b>%{x}</b><br>Variance of Sales: %{y:,.2f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            x=plot_df["Product_Name"],
            y=plot_df["Variance_Orders"],
            name="Variance of Orders",
            marker_color=COLORS["danger"],
            text=[f"{v:,.1f}" for v in plot_df["Variance_Orders"]],
            textposition="outside",
            hovertemplate="<b>%{x}</b><br>Variance of Orders: %{y:,.2f}<extra></extra>",
        )
    )
    fig.update_layout(barmode="group")
    if use_log_scale:
        fig.update_yaxes(type="log")
    return _style_figure(
        fig,
        "Variance of Sales vs Variance of Orders",
        subtitle="Monthly demand variability compared to monthly ordering variability per product",
        x_title="Product",
        y_title="Variance (Log Scale)" if use_log_scale else "Variance",
        height=420,
    )


def chart_bullwhip_product_trend(monthly_grid: pd.DataFrame, product_name: str, flow_label: str) -> go.Figure:
    # Mendukung kedua nama kolom produk agar kompatibel dengan hasil analytics.
    if "Product_Name" not in monthly_grid.columns and "_product_name" in monthly_grid.columns:
        monthly_grid = monthly_grid.rename(columns={"_product_name": "Product_Name"})

    required_columns = {"Product_Name", "_year_month", "Quantity_Sold", "Order_Quantity"}
    missing_columns = required_columns.difference(monthly_grid.columns)
    if missing_columns:
        raise KeyError(f"Kolom monthly_grid tidak lengkap: {sorted(missing_columns)}")

    sub = monthly_grid[monthly_grid["Product_Name"] == product_name].sort_values("_year_month")
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=sub["_year_month"],
            y=sub["Quantity_Sold"],
            name="Quantity Sold (Downstream)",
            mode="lines+markers",
            line=dict(color=COLORS["primary"], width=3),
            marker=dict(size=7),
            hovertemplate="<b>%{x}</b><br>Quantity Sold: %{y:,.0f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=sub["_year_month"],
            y=sub["Order_Quantity"],
            name=f"Order Quantity ({flow_label})",
            mode="lines+markers",
            line=dict(color=COLORS["danger"], width=3, dash="solid"),
            marker=dict(size=7, symbol="diamond"),
            hovertemplate="<b>%{x}</b><br>Order Quantity: %{y:,.0f}<extra></extra>",
        )
    )
    fig = _style_figure(
        fig,
        f"Monthly Sales vs Orders Trend — {product_name}",
        subtitle=f"Comparing monthly downstream demand against {flow_label} ordering volume",
        x_title="Month",
        y_title="Units",
        height=420,
    )
    # Gunakan posisi legenda konsisten di sisi kanan; jangan ditumpuk di atas grafik.
    fig.update_layout(
        legend=dict(
            orientation="v",
            yanchor="top",
            y=1.0,
            xanchor="left",
            x=1.02,
            title=None,
            font=dict(size=10),
            tracegroupgap=6,
        ),
        margin=dict(l=55, r=250, t=95, b=65),
        hovermode="x unified",
    )
    return fig


def chart_bullwhip_flow_comparison(comp_df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=comp_df["Product_Name"],
            y=comp_df["BE_Store_to_Warehouse"],
            name="Store → Warehouse",
            marker_color=COLORS["amber"],
            text=[f"{v:.2f}" if pd.notna(v) else "N/A" for v in comp_df["BE_Store_to_Warehouse"]],
            textposition="outside",
        )
    )
    fig.add_trace(
        go.Bar(
            x=comp_df["Product_Name"],
            y=comp_df["BE_Warehouse_to_Supplier"],
            name="Warehouse → Supplier",
            marker_color=COLORS["danger"],
            text=[f"{v:.2f}" if pd.notna(v) else "N/A" for v in comp_df["BE_Warehouse_to_Supplier"]],
            textposition="outside",
        )
    )
    fig.add_hline(y=1.0, line_dash="dash", line_color=COLORS["navy"], annotation_text="Threshold = 1.0")
    fig.update_layout(barmode="group")
    return _style_figure(
        fig,
        "Bullwhip Effect Comparison: Midstream vs Upstream",
        subtitle="Comparing BE Ratio of Store → Warehouse vs Warehouse → Supplier orders against Sales",
        x_title="Product",
        y_title="Bullwhip Effect Ratio",
        height=420,
    )


def chart_inventory_by_product_stacked(closing_df: pd.DataFrame) -> go.Figure:
    grouped = (
        closing_df.groupby(["_product_name", "_storage_type"], as_index=False)["_stock_qty"]
        .sum()
    )
    totals = grouped.groupby("_product_name")["_stock_qty"].sum().sort_values(ascending=False).index.tolist()
    fig = px.bar(
        grouped,
        x="_product_name",
        y="_stock_qty",
        color="_storage_type",
        barmode="stack",
        text_auto=",.0f",
        category_orders={"_product_name": totals},
        color_discrete_map={"Store": COLORS["primary"], "Warehouse": COLORS["teal"], "Unspecified": COLORS["muted"]},
    )
    fig = _style_figure(
        fig,
        "Closing Inventory by Product",
        subtitle="Split by Store and Warehouse storage without double counting",
        x_title="Product",
        y_title="Stock Quantity (Units)",
        height=410,
    )
    fig.update_layout(hovermode="x unified")
    return fig


def chart_monthly_inventory_trend(monthly_inv: pd.DataFrame) -> go.Figure:
    pivot = monthly_inv.pivot(index="_year_month", columns="_storage_type", values="_stock_qty").fillna(0.0)
    pivot["Total"] = pivot.sum(axis=1)
    pivot = pivot.reset_index().sort_values("_year_month")

    fig = go.Figure()
    color_map = {"Store": COLORS["primary"], "Warehouse": COLORS["teal"], "Total": COLORS["navy"]}
    for col in [c for c in ["Store", "Warehouse", "Total"] if c in pivot.columns]:
        fig.add_trace(
            go.Scatter(
                x=pivot["_year_month"],
                y=pivot[col],
                name=f"{col} Stock",
                mode="lines+markers",
                line=dict(color=color_map[col], width=3 if col == "Total" else 2.2),
                marker=dict(size=6),
                hovertemplate=f"<b>%{{x}}</b><br>{col} Stock: %{{y:,.0f}}<extra></extra>",
            )
        )
    return _style_figure(
        fig,
        "Monthly Inventory Trend (End-of-Month Closing Stock)",
        subtitle="End-of-month closing stock snapshots across Store, Warehouse, and Total",
        x_title="Month",
        y_title="Stock Quantity (Units)",
        height=400,
    )


def chart_store_vs_warehouse_donut(closing_df: pd.DataFrame) -> go.Figure:
    grouped = closing_df.groupby("_storage_type", as_index=False)["_stock_qty"].sum()
    fig = go.Figure(
        go.Pie(
            labels=grouped["_storage_type"],
            values=grouped["_stock_qty"],
            hole=0.55,
            marker_colors=[
                COLORS["primary"] if lbl == "Store" else COLORS["teal"] for lbl in grouped["_storage_type"]
            ],
            textinfo="label+percent+value",
            texttemplate="<b>%{label}</b><br>%{value:,.0f} (%{percent})",
            hovertemplate="<b>%{label}</b><br>Stock Quantity: %{value:,.0f} (%{percent})<extra></extra>",
        )
    )
    fig = _style_figure(
        fig,
        "Store vs Warehouse Inventory Share",
        subtitle="Proportional closing stock distribution by storage tier",
        height=400,
    )
    fig.update_layout(hovermode="closest")
    return fig