from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from utils.analytics import (
    apply_global_filters,
    compute_bullwhip_analysis,
    compute_closing_inventory,
    compute_monthly_inventory_trend,
    generate_bullwhip_interpretation,
)
from utils.charts import (
    chart_bullwhip_flow_comparison,
    chart_bullwhip_product_trend,
    chart_bullwhip_ratio_by_product,
    chart_horizontal_bar,
    chart_inventory_by_product_stacked,
    chart_monthly_inventory_trend,
    chart_monthly_line,
    chart_orders_by_parties,
    chart_sales_vs_orders_monthly,
    chart_store_vs_warehouse_donut,
    chart_variance_comparison,
)
from utils.config import (
    ACADEMIC_DISCLAIMER,
    APP_SUBTITLE,
    APP_TITLE,
    COLORS,
    CURRENCY_PREFIX,
    DATA_DIR,
)
from utils.data_loader import SchemaValidationError, load_and_prepare_data

# =============================================================================
# Konfigurasi Halaman & Gaya Korporat
# =============================================================================
st.set_page_config(
    page_title=APP_TITLE,
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    f"""
    <style>
        .main .block-container {{
            padding-top: 1.4rem;
            padding-bottom: 2.2rem;
        }}
        .dashboard-header {{
            background: linear-gradient(135deg, {COLORS['navy']} 0%, {COLORS['primary']} 100%);
            padding: 1.4rem 1.8rem;
            border-radius: 12px;
            color: #FFFFFF;
            margin-bottom: 1.2rem;
        }}
        .dashboard-header h1 {{
            margin: 0;
            font-size: 1.75rem;
            font-weight: 700;
            color: #FFFFFF;
        }}
        .dashboard-header p {{
            margin: 0.35rem 0 0 0;
            font-size: 0.96rem;
            color: #E2E8F0;
        }}
        .kpi-card {{
            background-color: {COLORS['bg_card']};
            border: 1px solid {COLORS['border']};
            border-left: 4px solid {COLORS['primary']};
            border-radius: 10px;
            padding: 1rem 1.15rem;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
            height: 100%;
        }}
        .kpi-label {{
            font-size: 0.80rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: {COLORS['slate']};
            margin-bottom: 0.35rem;
        }}
        .kpi-value {{
            font-size: 1.65rem;
            font-weight: 700;
            color: {COLORS['navy']};
            line-height: 1.2;
        }}
        .kpi-sub {{
            font-size: 0.78rem;
            color: {COLORS['slate']};
            margin-top: 0.3rem;
        }}
        .insight-box {{
            background-color: #F8FAFC;
            border: 1px solid #CBD5E1;
            border-left: 4px solid {COLORS['navy']};
            border-radius: 8px;
            padding: 1rem 1.2rem;
            margin-top: 0.5rem;
        }}
        .disclaimer-badge {{
            font-size: 0.78rem;
            color: {COLORS['slate']};
            background-color: #F1F5F9;
            border-radius: 6px;
            padding: 0.6rem 0.75rem;
            border: 1px solid #E2E8F0;
        }}
    </style>
    """,
    unsafe_allow_html=True,
)


def render_kpi_card(label: str, value: str, subtitle: str = "", accent: str = COLORS["primary"]) -> None:
    st.markdown(
        f"""
        <div class="kpi-card" style="border-left-color: {accent};">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            <div class="kpi-sub">{subtitle}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def init_filter_state(opts: dict) -> None:
    defaults = {
        "filter_date_range": (opts["min_date"], opts["max_date"]),
        "filter_categories": opts["categories"],
        "filter_products": opts["products"],
        "filter_stores": opts["stores"],
        "filter_warehouses": opts["warehouses"],
        "filter_suppliers": opts["suppliers"],
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def reset_filters_callback(opts: dict) -> None:
    st.session_state["filter_date_range"] = (opts["min_date"], opts["max_date"])
    st.session_state["filter_categories"] = opts["categories"]
    st.session_state["filter_products"] = opts["products"]
    st.session_state["filter_stores"] = opts["stores"]
    st.session_state["filter_warehouses"] = opts["warehouses"]
    st.session_state["filter_suppliers"] = opts["suppliers"]


# =============================================================================
# Halaman A: Overview
# =============================================================================
def page_overview(filtered: dict) -> None:
    sales_df = filtered["sales"]
    orders_df = filtered["orders"]
    inv_df = filtered["inventory"]
    closing_df, latest_inv_date = compute_closing_inventory(inv_df)

    total_sales = float(sales_df["_sales_amount"].sum()) if not sales_df.empty else 0.0
    total_units_sold = float(sales_df["_qty_sold"].sum()) if not sales_df.empty else 0.0
    total_units_ordered = float(orders_df["_order_qty"].sum()) if not orders_df.empty else 0.0
    total_closing_stock = float(closing_df["_stock_qty"].sum()) if not closing_df.empty else 0.0
    inv_date_txt = latest_inv_date.strftime("%Y-%m-%d") if latest_inv_date is not None else "N/A"

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Total Sales", f"{CURRENCY_PREFIX}{total_sales:,.0f}", "Akumulasi Sales_Amount", COLORS["navy"])
    with c2:
        render_kpi_card("Total Units Sold", f"{total_units_sold:,.0f}", "Akumulasi Quantity_Sold", COLORS["primary"])
    with c3:
        render_kpi_card("Total Units Ordered", f"{total_units_ordered:,.0f}", "Akumulasi Order_Quantity", COLORS["amber"])
    with c4:
        render_kpi_card(
            "Total Closing Stock",
            f"{total_closing_stock:,.0f}",
            f"Snapshot periode terakhir ({inv_date_txt})",
            COLORS["teal"],
        )

    st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)

    # Baris Grafik 1: Monthly Sales Trend & Monthly Orders Trend
    col_l, col_r = st.columns(2)
    with col_l:
        if not sales_df.empty:
            monthly_sales = sales_df.groupby("_year_month", as_index=False)["_sales_amount"].sum().sort_values("_year_month")
            st.plotly_chart(
                chart_monthly_line(
                    monthly_sales,
                    "_year_month",
                    "_sales_amount",
                    "Monthly Sales Trend",
                    "Total Sales_Amount aggregated by month",
                    "Sales Amount",
                    COLORS["primary"],
                    prefix=CURRENCY_PREFIX,
                ),
                use_container_width=True,
            )
        else:
            st.info("Tidak ada data penjualan pada kombinasi filter yang dipilih.")

    with col_r:
        if not orders_df.empty:
            monthly_orders = orders_df.groupby("_year_month", as_index=False)["_order_qty"].sum().sort_values("_year_month")
            st.plotly_chart(
                chart_monthly_line(
                    monthly_orders,
                    "_year_month",
                    "_order_qty",
                    "Monthly Orders Trend",
                    "Total Order_Quantity aggregated by month",
                    "Units Ordered",
                    COLORS["amber"],
                ),
                use_container_width=True,
            )
        else:
            st.info("Tidak ada data pemesanan pada kombinasi filter yang dipilih.")

    # Baris Grafik 2: Sales vs Orders & Sales by Product
    col_l2, col_r2 = st.columns(2)
    with col_l2:
        if not sales_df.empty or not orders_df.empty:
            s_m = sales_df.groupby("_year_month", as_index=False)["_qty_sold"].sum().rename(columns={"_qty_sold": "Quantity_Sold"})
            o_m = orders_df.groupby("_year_month", as_index=False)["_order_qty"].sum().rename(columns={"_order_qty": "Order_Quantity"})
            merged = pd.merge(s_m, o_m, on="_year_month", how="outer").fillna(0.0).sort_values("_year_month")
            st.plotly_chart(chart_sales_vs_orders_monthly(merged, "Sales vs Orders"), use_container_width=True)
        else:
            st.info("Data penjualan dan pemesanan kosong pada filter saat ini.")

    with col_r2:
        if not sales_df.empty:
            by_prod = sales_df.groupby("_product_name", as_index=False)["_sales_amount"].sum()
            st.plotly_chart(
                chart_horizontal_bar(
                    by_prod,
                    "_sales_amount",
                    "_product_name",
                    "Sales by Product",
                    "Distribution of total Sales_Amount across products",
                    "Sales Amount",
                    COLORS["navy"],
                    prefix=CURRENCY_PREFIX,
                ),
                use_container_width=True,
            )
        else:
            st.info("Tidak ada data distribusi produk pada filter saat ini.")


# =============================================================================
# Halaman B: Sales & Orders Analysis
# =============================================================================
def page_sales_orders(filtered: dict) -> None:
    sales_df = filtered["sales"]
    orders_df = filtered["orders"]

    st.caption(
        "Halaman ini membandingkan pola penjualan (downstream) dan aktivitas pemesanan (midstream & upstream) "
        "berdasarkan produk, toko, serta pihak pemesan dan penerima."
    )

    # Baris 1: Tren Penjualan & Tren Pemesanan Bulanan
    c1, c2 = st.columns(2)
    with c1:
        if not sales_df.empty:
            ms = sales_df.groupby("_year_month", as_index=False)["_qty_sold"].sum().sort_values("_year_month")
            st.plotly_chart(
                chart_monthly_line(
                    ms,
                    "_year_month",
                    "_qty_sold",
                    "Monthly Sales Volume Trend",
                    "Monthly aggregated Quantity_Sold",
                    "Quantity Sold (Units)",
                    COLORS["primary"],
                ),
                use_container_width=True,
            )
        else:
            st.info("Data penjualan kosong untuk filter yang dipilih.")

    with c2:
        if not orders_df.empty:
            mo = orders_df.groupby("_year_month", as_index=False)["_order_qty"].sum().sort_values("_year_month")
            st.plotly_chart(
                chart_monthly_line(
                    mo,
                    "_year_month",
                    "_order_qty",
                    "Monthly Orders Volume Trend",
                    "Monthly aggregated Order_Quantity",
                    "Order Quantity (Units)",
                    COLORS["amber"],
                ),
                use_container_width=True,
            )
        else:
            st.info("Data pemesanan kosong untuk filter yang dipilih.")

    # Baris 2: Perbandingan Quantity Sold vs Order Quantity
    if not sales_df.empty or not orders_df.empty:
        s_m = sales_df.groupby("_year_month", as_index=False)["_qty_sold"].sum().rename(columns={"_qty_sold": "Quantity_Sold"})
        o_m = orders_df.groupby("_year_month", as_index=False)["_order_qty"].sum().rename(columns={"_order_qty": "Order_Quantity"})
        merged = pd.merge(s_m, o_m, on="_year_month", how="outer").fillna(0.0).sort_values("_year_month")
        st.plotly_chart(
            chart_sales_vs_orders_monthly(merged, "Quantity Sold vs Order Quantity Comparison"),
            use_container_width=True,
        )

    # Baris 3: Sales by Product & Orders by Product
    c3, c4 = st.columns(2)
    with c3:
        if not sales_df.empty:
            sp = sales_df.groupby("_product_name", as_index=False)["_qty_sold"].sum()
            st.plotly_chart(
                chart_horizontal_bar(
                    sp,
                    "_qty_sold",
                    "_product_name",
                    "Sales by Product (Units)",
                    "Total Quantity_Sold per product",
                    "Units Sold",
                    COLORS["primary"],
                ),
                use_container_width=True,
            )
        else:
            st.info("Data penjualan per produk tidak tersedia.")

    with c4:
        if not orders_df.empty:
            op = orders_df.groupby("_product_name", as_index=False)["_order_qty"].sum()
            st.plotly_chart(
                chart_horizontal_bar(
                    op,
                    "_order_qty",
                    "_product_name",
                    "Orders by Product (Units)",
                    "Total Order_Quantity per product",
                    "Units Ordered",
                    COLORS["amber"],
                ),
                use_container_width=True,
            )
        else:
            st.info("Data pemesanan per produk tidak tersedia.")

    # Baris 4: Sales by Store & Orders by Ordering/Receiving Party
    c5, c6 = st.columns(2)
    with c5:
        if not sales_df.empty:
            ss = sales_df.groupby("_store_name", as_index=False)["_sales_amount"].sum()
            st.plotly_chart(
                chart_horizontal_bar(
                    ss,
                    "_sales_amount",
                    "_store_name",
                    "Sales by Store",
                    "Total Sales_Amount generated by each store",
                    "Sales Amount",
                    COLORS["teal"],
                    prefix=CURRENCY_PREFIX,
                    height=420,
                ),
                use_container_width=True,
            )
        else:
            st.info("Data penjualan per toko tidak tersedia.")

    with c6:
        if not orders_df.empty:
            st.plotly_chart(chart_orders_by_parties(orders_df), use_container_width=True)
        else:
            st.info("Data pemesanan per pihak pemesan dan penerima tidak tersedia.")


# =============================================================================
# Halaman C: Bullwhip Effect Analysis
# =============================================================================
def page_bullwhip(data: dict, filtered: dict) -> None:
    sales_df = filtered["sales"]
    orders_df = filtered["orders"]
    dim_date = data["dim_date"]

    available_flows = sorted(orders_df["_order_flow"].dropna().unique().tolist()) if not orders_df.empty else []
    flow_options = []
    if "Warehouse → Supplier" in available_flows:
        flow_options.append("Warehouse → Supplier")
    if "Store → Warehouse" in available_flows:
        flow_options.append("Store → Warehouse")
    for f in available_flows:
        if f not in flow_options:
            flow_options.append(f)
    if len(available_flows) > 1:
        flow_options.append("All Orders Combined")

    if not flow_options:
        st.warning("Tidak ada data pemesanan pada filter saat ini untuk analisis Bullwhip Effect.")
        return

    ctrl1, ctrl2 = st.columns([2, 1])
    with ctrl1:
        selected_flow = st.selectbox(
            "Pilih Alur Pemesanan (Order Flow Definition):",
            options=flow_options,
            index=0,
            help=(
                "Secara metodologis, analisis Bullwhip Effect tingkat rantai pasok menggunakan "
                "Warehouse → Supplier (upstream) dibandingkan terhadap Quantity_Sold (downstream)."
            ),
        )
    with ctrl2:
        use_log_var = st.checkbox("Gunakan Skala Logaritmik pada Grafik Varians", value=False)

    be_res = compute_bullwhip_analysis(sales_df, orders_df, dim_date, order_flow=selected_flow)

    if be_res["status"] != "ok":
        st.warning(be_res["message"])
        return

    ov = be_res["overall"]
    summary_df = be_res["product_summary"].copy()
    monthly_grid = be_res["monthly_grid"].copy()

    # Samakan nama kolom produk untuk kebutuhan grafik.
    # Data hasil analisis menggunakan _product_name, sedangkan grafik
    # membaca Product_Name.
    if "Product_Name" not in monthly_grid.columns and "_product_name" in monthly_grid.columns:
        monthly_grid = monthly_grid.rename(columns={"_product_name": "Product_Name"})

    # KPI Cards
    overall_be_str = f"{ov['overall_be_ratio']:.2f}" if not np.isnan(ov["overall_be_ratio"]) else "Undefined"
    overall_accent = COLORS["danger"] if (not np.isnan(ov["overall_be_ratio"]) and ov["overall_be_ratio"] > 1.0) else COLORS["teal"]
    avg_be_str = f"{ov['avg_product_be_ratio']:.2f}" if not np.isnan(ov["avg_product_be_ratio"]) else "N/A"
    high_be_str = f"{ov['highest_ratio']:.2f}" if not np.isnan(ov["highest_ratio"]) else "N/A"

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card(
            "Overall Bullwhip Ratio",
            overall_be_str,
            f"Var(Orders) / Var(Sales) • {ov['period_label']}",
            overall_accent,
        )
    with k2:
        render_kpi_card(
            "Average Product BE Ratio",
            avg_be_str,
            f"Rata-rata dari {ov['products_evaluated'] - ov['products_zero_var']} produk valid",
            COLORS["primary"],
        )
    with k3:
        render_kpi_card(
            "Products with BE > 1",
            f"{ov['products_above_1']} / {ov['products_evaluated']}",
            "Produk mengalami amplifikasi pemesanan",
            COLORS["amber"],
        )
    with k4:
        render_kpi_card(
            "Highest BE Ratio Product",
            high_be_str,
            f"Produk: {ov['highest_product']}",
            COLORS["danger"],
        )

    # Kotak Interpretasi Otomatis (Bahasa Indonesia)
    st.markdown("### Bullwhip Effect Interpretation")
    with st.container(border=True):
        interpretation = generate_bullwhip_interpretation(be_res, selected_flow)
        st.markdown(interpretation, unsafe_allow_html=True)

    st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)

    # Grafik 1 & 2: BE Ratio by Product + Variance Comparison
    c1, c2 = st.columns(2)
    with c1:
        if not summary_df.dropna(subset=["BE_Ratio"]).empty:
            st.plotly_chart(chart_bullwhip_ratio_by_product(summary_df), use_container_width=True)
        else:
            st.info("Seluruh produk memiliki varians penjualan = 0 sehingga BE Ratio tidak terdefinisi.")
    with c2:
        st.plotly_chart(chart_variance_comparison(summary_df, use_log_scale=use_log_var), use_container_width=True)

    # Grafik 3: Line Chart per Produk Terpilih
    st.markdown("---")
    product_list = summary_df["Product_Name"].tolist()
    default_idx = 0  # Otomatis memilih produk dengan BE Ratio tertinggi
    selected_prod = st.selectbox(
        "Pilih Produk untuk Melihat Perbandingan Tren Bulanan Penjualan vs Pemesanan:",
        options=product_list,
        index=default_idx,
    )
    st.plotly_chart(chart_bullwhip_product_trend(monthly_grid, selected_prod, selected_flow), use_container_width=True)

    # Opsional: Perbandingan Kedua Alur (Store → Warehouse vs Warehouse → Supplier)
    if {"Store → Warehouse", "Warehouse → Supplier"}.issubset(set(available_flows)):
        st.markdown("---")
        with st.expander("Perbandingan Alur Pemesanan: Store → Warehouse vs Warehouse → Supplier", expanded=True):
            res_mid = compute_bullwhip_analysis(sales_df, orders_df, dim_date, order_flow="Store → Warehouse")
            res_up = compute_bullwhip_analysis(sales_df, orders_df, dim_date, order_flow="Warehouse → Supplier")
            if res_mid["status"] == "ok" and res_up["status"] == "ok":
                comp = pd.merge(
                    res_mid["product_summary"][["Product_Name", "BE_Ratio"]].rename(
                        columns={"BE_Ratio": "BE_Store_to_Warehouse"}
                    ),
                    res_up["product_summary"][["Product_Name", "BE_Ratio"]].rename(
                        columns={"BE_Ratio": "BE_Warehouse_to_Supplier"}
                    ),
                    on="Product_Name",
                    how="outer",
                ).sort_values("BE_Warehouse_to_Supplier", ascending=False, na_position="last")
                st.plotly_chart(chart_bullwhip_flow_comparison(comp), use_container_width=True)
            else:
                st.info("Salah satu alur belum memiliki minimal 2 bulan periode yang beririsan untuk dibandingkan.")

    # Tabel Detail Perhitungan Statistik
    with st.expander("Lihat Tabel Rincian Varians & Bullwhip Effect Ratio per Produk"):
        display_df = summary_df[
            [
                "Product_Name",
                "Months_Evaluated",
                "Total_Qty_Sold",
                "Total_Order_Qty",
                "Variance_Sales",
                "Variance_Orders",
                "BE_Ratio",
                "Status",
            ]
        ].copy()
        st.dataframe(
            display_df.style.format(
                {
                    "Total_Qty_Sold": "{:,.0f}",
                    "Total_Order_Qty": "{:,.0f}",
                    "Variance_Sales": "{:,.2f}",
                    "Variance_Orders": "{:,.2f}",
                    "BE_Ratio": lambda v: f"{v:.2f}" if pd.notna(v) else "Undefined",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )


# =============================================================================
# Halaman D: Inventory Monitoring
# =============================================================================
def page_inventory(filtered: dict) -> None:
    inv_df = filtered["inventory"]
    if inv_df.empty:
        st.warning("Tidak ada data persediaan pada kombinasi filter saat ini.")
        return

    closing_df, latest_date = compute_closing_inventory(inv_df)
    monthly_inv = compute_monthly_inventory_trend(inv_df)

    total_stock = float(closing_df["_stock_qty"].sum())
    store_stock = float(closing_df.loc[closing_df["_storage_type"] == "Store", "_stock_qty"].sum())
    wh_stock = float(closing_df.loc[closing_df["_storage_type"] == "Warehouse", "_stock_qty"].sum())

    prod_stock = (
        closing_df.groupby("_product_name", as_index=False)["_stock_qty"]
        .sum()
        .sort_values("_stock_qty", ascending=False)
    )
    highest_prod = prod_stock.iloc[0]["_product_name"] if not prod_stock.empty else "N/A"
    highest_qty = float(prod_stock.iloc[0]["_stock_qty"]) if not prod_stock.empty else 0.0
    lowest_prod = prod_stock.iloc[-1]["_product_name"] if not prod_stock.empty else "N/A"
    lowest_qty = float(prod_stock.iloc[-1]["_stock_qty"]) if not prod_stock.empty else 0.0

    snap_label = latest_date.strftime("%Y-%m-%d") if latest_date is not None else "N/A"

    # Peringatan jika ditemukan baris dengan kedua FK Store & Warehouse terisi bersamaan
    if (closing_df["_storage_type"] == "Both (Check FK)").any():
        st.warning(
            "Terdeteksi baris pada fact_inventory dengan Store_ID dan Warehouse_ID terisi bersamaan. "
            "Harap periksa kembali integritas Foreign Key pada data sumber."
        )

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Total Stock Quantity", f"{total_stock:,.0f}", f"Closing stock per {snap_label}", COLORS["navy"])
    with k2:
        render_kpi_card("Store Inventory", f"{store_stock:,.0f}", "Total stok pada seluruh toko terfilter", COLORS["primary"])
    with k3:
        render_kpi_card("Warehouse Inventory", f"{wh_stock:,.0f}", "Total stok pada seluruh gudang terfilter", COLORS["teal"])
    with k4:
        render_kpi_card(
            "Highest / Lowest Stock",
            f"{highest_qty:,.0f} / {lowest_qty:,.0f}",
            f"Tertinggi: {highest_prod} | Terendah: {lowest_prod}",
            COLORS["amber"],
        )

    st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)

    # Baris 1: Inventory by Product & Store vs Warehouse Comparison
    c1, c2 = st.columns([3, 2])
    with c1:
        st.plotly_chart(chart_inventory_by_product_stacked(closing_df), use_container_width=True)
    with c2:
        st.plotly_chart(chart_store_vs_warehouse_donut(closing_df), use_container_width=True)

    # Baris 2: Monthly Inventory Trend
    if not monthly_inv.empty:
        st.plotly_chart(chart_monthly_inventory_trend(monthly_inv), use_container_width=True)

    # Baris 3: Inventory by Store & Inventory by Warehouse
    c3, c4 = st.columns(2)
    with c3:
        store_only = closing_df[closing_df["_storage_type"] == "Store"]
        if not store_only.empty:
            by_store = store_only.groupby("_store_name", as_index=False)["_stock_qty"].sum()
            st.plotly_chart(
                chart_horizontal_bar(
                    by_store,
                    "_stock_qty",
                    "_store_name",
                    "Inventory by Store",
                    f"Closing stock distribution across stores ({snap_label})",
                    "Stock Quantity (Units)",
                    COLORS["primary"],
                ),
                use_container_width=True,
            )
        else:
            st.info("Tidak ada data persediaan toko pada filter saat ini.")

    with c4:
        wh_only = closing_df[closing_df["_storage_type"] == "Warehouse"]
        if not wh_only.empty:
            by_wh = wh_only.groupby("_warehouse_name", as_index=False)["_stock_qty"].sum()
            st.plotly_chart(
                chart_horizontal_bar(
                    by_wh,
                    "_stock_qty",
                    "_warehouse_name",
                    "Inventory by Warehouse",
                    f"Closing stock distribution across warehouses ({snap_label})",
                    "Stock Quantity (Units)",
                    COLORS["teal"],
                ),
                use_container_width=True,
            )
        else:
            st.info("Tidak ada data persediaan gudang pada filter saat ini.")

    # Ringkasan Produk Persediaan Tertinggi & Terendah
    st.markdown("---")
    top_col, low_col = st.columns(2)
    with top_col:
        st.markdown("**Top 5 Highest Stock Products**")
        st.dataframe(
            prod_stock.head(5).rename(columns={"_product_name": "Product", "_stock_qty": "Closing Stock"}),
            use_container_width=True,
            hide_index=True,
        )
    with low_col:
        st.markdown("**Top 5 Lowest Stock Products**")
        st.dataframe(
            prod_stock.tail(5)
            .sort_values("_stock_qty", ascending=True)
            .rename(columns={"_product_name": "Product", "_stock_qty": "Closing Stock"}),
            use_container_width=True,
            hide_index=True,
        )


# =============================================================================
# Main Application Entry Point
# =============================================================================
def main() -> None:
    st.markdown(
        f"""
        <div class="dashboard-header">
            <h1>{APP_TITLE}</h1>
            <p>{APP_SUBTITLE}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Muat data
    try:
        data = load_and_prepare_data(str(DATA_DIR))
    except FileNotFoundError as exc:
        st.error(f"Dataset belum lengkap.\n\n{exc}")
        st.info(
            "Pastikan seluruh 9 file CSV dari folder dataset telah disalin ke dalam folder `data/` "
            "di dalam direktori `supply_chain_dashboard/`."
        )
        st.stop()
    except SchemaValidationError as exc:
        st.error(f"Perbedaan Nama Kolom Terdeteksi:\n\n{exc}")
        st.stop()
    except Exception as exc:
        st.error(f"Terjadi kesalahan saat membaca dataset: {exc}")
        st.stop()

    opts = data["filter_options"]
    init_filter_state(opts)

    # Sidebar: Navigasi & Filter Global
    with st.sidebar:
        st.markdown("### Navigation")
        page = st.radio(
            "Pilih Halaman Dashboard",
            options=[
                "Overview",
                "Sales & Orders Analysis",
                "Bullwhip Effect Analysis",
                "Inventory Monitoring",
            ],
            label_visibility="collapsed",
        )

        st.markdown("---")
        h_col, btn_col = st.columns([3, 2])
        with h_col:
            st.markdown("### Global Filters")
        with btn_col:
            st.button(
                "Reset",
                use_container_width=True,
                on_click=reset_filters_callback,
                args=(opts,),
            )

        date_input = st.date_input(
            "Date Range",
            min_value=opts["min_date"],
            max_value=opts["max_date"],
            key="filter_date_range",
        )
        if isinstance(date_input, tuple) and len(date_input) == 2:
            start_date, end_date = date_input
        elif isinstance(date_input, tuple) and len(date_input) == 1:
            start_date = end_date = date_input[0]
        else:
            start_date = end_date = date_input

        selected_categories = st.multiselect(
            "Product Category",
            options=opts["categories"],
            key="filter_categories",
        )

        # Batasi pilihan produk agar sinkron dengan kategori terpilih
        prod_df = data["dim_product"]
        if selected_categories:
            valid_products = sorted(
                prod_df.loc[prod_df["_product_category"].isin(selected_categories), "_product_name"].unique().tolist()
            )
        else:
            valid_products = opts["products"]

        selected_products = st.multiselect(
            "Product",
            options=valid_products,
            default=[p for p in st.session_state["filter_products"] if p in valid_products],
        )

        selected_stores = st.multiselect(
            "Store",
            options=opts["stores"],
            key="filter_stores",
        )

        selected_warehouses = st.multiselect(
            "Warehouse",
            options=opts["warehouses"],
            key="filter_warehouses",
        )

        selected_suppliers = st.multiselect(
            "Supplier (Orders)",
            options=opts["suppliers"],
            key="filter_suppliers",
        )

        st.markdown("---")
        with st.expander("Schema & Dataset Info"):
            st.caption(
                f"Fact Sales: **{len(data['sales']):,}** baris | "
                f"Fact Orders: **{len(data['orders']):,}** baris | "
                f"Fact Inventory: **{len(data['inventory']):,}** baris"
            )
            st.json(data["schema"])

        st.markdown(f"<div class='disclaimer-badge'>{ACADEMIC_DISCLAIMER}</div>", unsafe_allow_html=True)

    # Terapkan Filter Global
    filtered = apply_global_filters(
        data=data,
        start_date=start_date,
        end_date=end_date,
        selected_categories=selected_categories,
        selected_products=selected_products,
        selected_stores=selected_stores,
        selected_warehouses=selected_warehouses,
        selected_suppliers=selected_suppliers,
    )

    # Catatan kontekstual jika filter entitas spesifik aktif pada Galaxy Schema
    active_notes = []
    if filtered["flags"]["store_filtered"]:
        active_notes.append("Filter **Store** berlaku pada penjualan toko, pesanan Store → Warehouse, dan stok toko.")
    if filtered["flags"]["warehouse_filtered"]:
        active_notes.append("Filter **Warehouse** berlaku pada pesanan terkait gudang dan stok gudang.")
    if filtered["flags"]["supplier_filtered"]:
        active_notes.append("Filter **Supplier** berlaku pada pesanan terkait pemasok (Fact Orders).")
    if active_notes:
        st.caption("ℹ️ " + " ".join(active_notes))

    # Routing Halaman
    if page == "Overview":
        page_overview(filtered)
    elif page == "Sales & Orders Analysis":
        page_sales_orders(filtered)
    elif page == "Bullwhip Effect Analysis":
        page_bullwhip(data, filtered)
    elif page == "Inventory Monitoring":
        page_inventory(filtered)


if __name__ == "__main__":
    main()