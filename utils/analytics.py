from __future__ import annotations

from datetime import date
from typing import Any

import numpy as np
import pandas as pd


def apply_global_filters(
    data: dict[str, Any],
    start_date: date,
    end_date: date,
    selected_categories: list[str],
    selected_products: list[str],
    selected_stores: list[str],
    selected_warehouses: list[str],
    selected_suppliers: list[str],
) -> dict[str, Any]:
    """
    Menerapkan filter global secara sadar-skema (Galaxy Schema aware):
    - Date, Category, Product diterapkan ke ketiga Fact Tables.
    - Store diterapkan ke Fact Sales, transaksi Store di Fact Orders, dan stok Store di Fact Inventory.
    - Warehouse diterapkan ke transaksi Warehouse di Fact Orders dan stok Warehouse di Fact Inventory.
    - Supplier diterapkan ke transaksi Supplier di Fact Orders.
    """
    opts = data["filter_options"]
    store_filtered = bool(selected_stores) and set(selected_stores) != set(opts["stores"])
    warehouse_filtered = bool(selected_warehouses) and set(selected_warehouses) != set(opts["warehouses"])
    supplier_filtered = bool(selected_suppliers) and set(selected_suppliers) != set(opts["suppliers"])

    start_ts = pd.Timestamp(start_date)
    end_ts = pd.Timestamp(end_date)

    def _base_filter(df: pd.DataFrame) -> pd.DataFrame:
        mask = (df["_date"] >= start_ts) & (df["_date"] <= end_ts)
        if selected_categories:
            mask &= df["_product_category"].isin(selected_categories)
        if selected_products:
            mask &= df["_product_name"].isin(selected_products)
        return df.loc[mask].copy()

    # 1. Fact Sales (Date, Product, Store)
    sales_f = _base_filter(data["sales"])
    if store_filtered:
        sales_f = sales_f[sales_f["_store_name"].isin(selected_stores)]

    # 2. Fact Orders (Date, Product, Store [nullable], Warehouse [nullable], Supplier [nullable])
    orders_f = _base_filter(data["orders"])
    if store_filtered:
        # Baris bertipe Store → Warehouse difilter sesuai toko terpilih;
        # Baris Warehouse → Supplier (Store_ID NULL) dipertahankan agar analisis upstream tetap tersedia
        orders_f = orders_f[
            orders_f["_key_store"].isna() | orders_f["_store_name"].isin(selected_stores)
        ]
    if warehouse_filtered:
        orders_f = orders_f[
            orders_f["_key_warehouse"].isna() | orders_f["_warehouse_name"].isin(selected_warehouses)
        ]
    if supplier_filtered:
        orders_f = orders_f[
            orders_f["_key_supplier"].isna() | orders_f["_supplier_name"].isin(selected_suppliers)
        ]

    # 3. Fact Inventory (Date, Product, Store [nullable], Warehouse [nullable])
    inv_f = _base_filter(data["inventory"])
    if store_filtered:
        inv_f = inv_f[
            (inv_f["_storage_type"] != "Store") | inv_f["_store_name"].isin(selected_stores)
        ]
    if warehouse_filtered:
        inv_f = inv_f[
            (inv_f["_storage_type"] != "Warehouse") | inv_f["_warehouse_name"].isin(selected_warehouses)
        ]

    return {
        "sales": sales_f,
        "orders": orders_f,
        "inventory": inv_f,
        "flags": {
            "store_filtered": store_filtered,
            "warehouse_filtered": warehouse_filtered,
            "supplier_filtered": supplier_filtered,
        },
    }


def compute_closing_inventory(inv_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Timestamp | None]:
    """
    Menghitung Closing Stock (persediaan periode terakhir) secara benar secara metodologis:
    mengambil snapshot tanggal terakhir untuk setiap kombinasi unik (Produk, Tipe Lokasi, Entitas Lokasi)
    sehingga persediaan harian tidak terjumlahkan berulang dan stok toko/gudang tidak terhitung ganda.
    """
    if inv_df.empty:
        return inv_df.copy(), None

    valid = inv_df.dropna(subset=["_date"]).sort_values("_date")
    if valid.empty:
        return valid, None

    closing = valid.drop_duplicates(
        subset=["_key_product", "_storage_type", "_storage_entity_key"],
        keep="last",
    ).copy()
    latest_date = closing["_date"].max()
    return closing, latest_date


def compute_monthly_inventory_trend(inv_df: pd.DataFrame) -> pd.DataFrame:
    """
    Menghitung tren persediaan bulanan menggunakan Closing Stock per akhir bulan
    untuk setiap (Bulan, Produk, Lokasi Penyimpanan) lalu dijumlahkan per bulan & tipe lokasi.
    """
    if inv_df.empty:
        return pd.DataFrame(columns=["_year_month", "_storage_type", "_stock_qty"])

    valid = inv_df.dropna(subset=["_date", "_year_month"]).sort_values("_date")
    if valid.empty:
        return pd.DataFrame(columns=["_year_month", "_storage_type", "_stock_qty"])

    eom_snapshots = valid.drop_duplicates(
        subset=["_year_month", "_key_product", "_storage_type", "_storage_entity_key"],
        keep="last",
    )
    monthly = (
        eom_snapshots.groupby(["_year_month", "_storage_type"], as_index=False)["_stock_qty"]
        .sum()
        .sort_values("_year_month")
    )
    return monthly


def compute_bullwhip_analysis(
    sales_df: pd.DataFrame,
    orders_df: pd.DataFrame,
    dim_date: pd.DataFrame,
    order_flow: str = "Warehouse → Supplier",
) -> dict[str, Any]:
    """
    Menghitung Bullwhip Effect Ratio secara ketat sesuai metodologi:
        Bullwhip Effect Ratio = Variance of Orders / Variance of Sales
    1. Agregasi Quantity_Sold per bulan & produk.
    2. Agregasi Order_Quantity per bulan & produk berdasarkan alur pemesanan konsisten.
    3. Penyelarasan ke periode bulan yang sama (overlapping span pada dim_date).
    4. Perhitungan varians sampel (ddof=1) per produk dan tingkat keseluruhan.
    5. Penanganan Var(Sales) == 0 agar bebas pembagian dengan nol.
    """
    if order_flow != "All Orders Combined":
        orders_scoped = orders_df[orders_df["_order_flow"] == order_flow].copy()
    else:
        orders_scoped = orders_df.copy()

    if sales_df.empty or orders_scoped.empty:
        return {
            "status": "empty",
            "message": (
                f"Data penjualan atau pemesanan untuk alur '{order_flow}' kosong pada kombinasi filter saat ini."
            ),
            "overall": {},
            "product_summary": pd.DataFrame(),
            "monthly_grid": pd.DataFrame(),
            "shared_months": [],
        }

    # 1. Agregasi bulanan per produk
    sales_m = (
        sales_df.groupby(["_year_month", "_key_product", "_product_name"], as_index=False)["_qty_sold"]
        .sum()
        .rename(columns={"_qty_sold": "Quantity_Sold"})
    )
    orders_m = (
        orders_scoped.groupby(["_year_month", "_key_product", "_product_name"], as_index=False)["_order_qty"]
        .sum()
        .rename(columns={"_order_qty": "Order_Quantity"})
    )

    # 2. Tentukan rentang periode bulan yang sama (overlapping window)
    sales_months = sorted(sales_m["_year_month"].dropna().unique())
    orders_months = sorted(orders_m["_year_month"].dropna().unique())
    start_ym = max(min(sales_months), min(orders_months))
    end_ym = min(max(sales_months), max(orders_months))

    all_cal_months = sorted(dim_date["_year_month"].dropna().unique())
    shared_months = [m for m in all_cal_months if start_ym <= m <= end_ym]

    if len(shared_months) < 2:
        return {
            "status": "insufficient_months",
            "message": (
                f"Periode bulan yang beririsan hanya {len(shared_months)} bulan ({shared_months}). "
                "Minimal dibutuhkan 2 bulan pada periode yang sama untuk menghitung varians dan Bullwhip Effect Ratio."
            ),
            "overall": {},
            "product_summary": pd.DataFrame(),
            "monthly_grid": pd.DataFrame(),
            "shared_months": shared_months,
        }

    sales_m = sales_m[sales_m["_year_month"].isin(shared_months)]
    orders_m = orders_m[orders_m["_year_month"].isin(shared_months)]

    # Daftar unik produk pada periode bersama
    products = (
        pd.concat(
            [
                sales_m[["_key_product", "_product_name"]],
                orders_m[["_key_product", "_product_name"]],
            ],
            ignore_index=True,
        )
        .drop_duplicates("_key_product")
        .sort_values("_product_name")
    )

    # 3. Bangun grid lengkap (shared_months x products) agar bulan tanpa pesanan/penjualan bernilai 0
    month_df = pd.DataFrame({"_year_month": shared_months})
    grid = month_df.assign(_tmp=1).merge(products.assign(_tmp=1), on="_tmp").drop(columns="_tmp")
    grid = (
        grid.merge(sales_m[["_year_month", "_key_product", "Quantity_Sold"]], on=["_year_month", "_key_product"], how="left")
        .merge(orders_m[["_year_month", "_key_product", "Order_Quantity"]], on=["_year_month", "_key_product"], how="left")
    )
    grid["Quantity_Sold"] = grid["Quantity_Sold"].fillna(0.0)
    grid["Order_Quantity"] = grid["Order_Quantity"].fillna(0.0)

    # 4. Hitung varians & BE Ratio per produk
    rows = []
    for (pid, pname), grp in grid.groupby(["_key_product", "_product_name"], sort=True):
        var_sales = float(grp["Quantity_Sold"].var(ddof=1))
        var_orders = float(grp["Order_Quantity"].var(ddof=1))
        mean_sales = float(grp["Quantity_Sold"].mean())
        mean_orders = float(grp["Order_Quantity"].mean())
        total_sales = float(grp["Quantity_Sold"].sum())
        total_orders = float(grp["Order_Quantity"].sum())

        if np.isnan(var_sales) or var_sales == 0.0:
            be_ratio = np.nan
            status = "Undefined (Var Sales = 0)"
        else:
            be_ratio = var_orders / var_sales
            if np.isclose(be_ratio, 1.0, atol=0.05):
                status = "Balanced (BE ≈ 1)"
            elif be_ratio > 1.0:
                status = "Amplified (BE > 1)"
            else:
                status = "Smoothed (BE < 1)"

        rows.append(
            {
                "Product_Key": pid,
                "Product_Name": pname,
                "Months_Evaluated": len(shared_months),
                "Total_Qty_Sold": total_sales,
                "Total_Order_Qty": total_orders,
                "Mean_Monthly_Sales": mean_sales,
                "Mean_Monthly_Orders": mean_orders,
                "Variance_Sales": var_sales,
                "Variance_Orders": var_orders,
                "BE_Ratio": be_ratio,
                "Status": status,
            }
        )

    product_summary = pd.DataFrame(rows).sort_values("BE_Ratio", ascending=False, na_position="last")

    # 5. Hitung Bullwhip Effect keseluruhan (dari agregasi bulanan total semua produk terfilter)
    overall_monthly = (
        grid.groupby("_year_month", as_index=False)[["Quantity_Sold", "Order_Quantity"]].sum().sort_values("_year_month")
    )
    overall_var_sales = float(overall_monthly["Quantity_Sold"].var(ddof=1))
    overall_var_orders = float(overall_monthly["Order_Quantity"].var(ddof=1))
    overall_be = (overall_var_orders / overall_var_sales) if overall_var_sales > 0 else np.nan

    valid_ratios = product_summary["BE_Ratio"].dropna()
    highest_row = product_summary.dropna(subset=["BE_Ratio"]).head(1)
    highest_product = highest_row.iloc[0]["Product_Name"] if not highest_row.empty else "N/A"
    highest_ratio = float(highest_row.iloc[0]["BE_Ratio"]) if not highest_row.empty else np.nan

    overall = {
        "overall_be_ratio": overall_be,
        "overall_var_sales": overall_var_sales,
        "overall_var_orders": overall_var_orders,
        "avg_product_be_ratio": float(valid_ratios.mean()) if not valid_ratios.empty else np.nan,
        "products_above_1": int((valid_ratios > 1.0).sum()),
        "products_evaluated": int(len(product_summary)),
        "products_zero_var": int(product_summary["BE_Ratio"].isna().sum()),
        "highest_product": highest_product,
        "highest_ratio": highest_ratio,
        "months_count": len(shared_months),
        "period_label": f"{shared_months[0]} s.d. {shared_months[-1]}",
        "overall_monthly": overall_monthly,
    }

    return {
        "status": "ok",
        "message": "",
        "overall": overall,
        "product_summary": product_summary,
        "monthly_grid": grid,
        "shared_months": shared_months,
    }


def generate_bullwhip_interpretation(be_result: dict[str, Any], flow_label: str) -> str:
    """Menghasilkan interpretasi otomatis berbasis angka aktual hasil perhitungan."""
    if be_result["status"] != "ok":
        return be_result["message"]

    ov = be_result["overall"]
    be_val = ov["overall_be_ratio"]
    lines = [
        f"**Cakupan Analisis ({flow_label}):** Evaluasi dilakukan pada **{ov['months_count']} bulan** "
        f"({ov['period_label']}) mencakup **{ov['products_evaluated']} produk**."
    ]

    if np.isnan(be_val):
        lines.append(
            "- **Rasio Keseluruhan:** Tidak dapat dihitung karena varians penjualan bulanan agregat bernilai **0**."
        )
    elif be_val > 1.0:
        lines.append(
            f"- **Indikasi Bullwhip Effect (Keseluruhan):** Bullwhip Effect Ratio agregat sebesar **{be_val:.2f}** (> 1), "
            f"yang menunjukkan variabilitas pemesanan bulanan (**Var = {ov['overall_var_orders']:,.2f}**) "
            f"lebih besar dibandingkan variabilitas permintaan/penjualan (**Var = {ov['overall_var_sales']:,.2f}**)."
        )
    elif np.isclose(be_val, 1.0, atol=0.05):
        lines.append(
            f"- **Kondisi Seimbang (Keseluruhan):** Bullwhip Effect Ratio agregat sebesar **{be_val:.2f}** (≈ 1), "
            "menunjukkan fluktuasi pemesanan dan penjualan bulanan relatif sebanding."
        )
    else:
        lines.append(
            f"- **Pemesanan Lebih Stabil (Keseluruhan):** Bullwhip Effect Ratio agregat sebesar **{be_val:.2f}** (< 1), "
            f"menunjukkan variabilitas pemesanan (**Var = {ov['overall_var_orders']:,.2f}**) "
            f"lebih rendah dibandingkan variabilitas penjualan (**Var = {ov['overall_var_sales']:,.2f}**)."
        )

    lines.append(
        f"- **Sebaran Produk:** Sebanyak **{ov['products_above_1']} dari {ov['products_evaluated']} produk** "
        "memiliki Bullwhip Effect Ratio > 1."
    )

    if not np.isnan(ov["highest_ratio"]):
        lines.append(
            f"- **Produk Paling Fluktuatif:** **{ov['highest_product']}** mencatat Bullwhip Effect Ratio tertinggi "
            f"sebesar **{ov['highest_ratio']:.2f}**."
        )

    if ov["products_zero_var"] > 0:
        lines.append(
            f"- **Catatan Varians Nol:** Terdapat **{ov['products_zero_var']} produk** dengan varians penjualan = 0 "
            "sehingga rasionya ditandai *Undefined* untuk menghindari pembagian dengan nol."
        )

    return "\n".join(lines)