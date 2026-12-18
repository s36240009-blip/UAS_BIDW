from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import streamlit as st

from utils.config import COLUMN_CANDIDATES, REQUIRED_FILES, SCHEMA_OVERRIDE


class SchemaValidationError(Exception):
    """Error khusus jika file CSV atau kolom wajib tidak ditemukan."""


def normalize_key(series: pd.Series) -> pd.Series:
    """
    Menormalkan Primary Key dan Foreign Key agar join tidak gagal akibat
    perbedaan tipe int vs float (yang umum terjadi saat FK memiliki nilai NULL).
    Nilai NULL dipertahankan sebagai pd.NA.
    """
    if series is None:
        return pd.Series(dtype="string")

    if pd.api.types.is_numeric_dtype(series):
        non_null = series.dropna()
        if not non_null.empty and np.all(np.isclose(non_null % 1, 0)):
            return series.astype("Int64").astype("string")
        return series.astype("string")

    cleaned = series.astype("string").str.strip()
    cleaned = cleaned.replace({"": pd.NA, "nan": pd.NA, "NaN": pd.NA, "None": pd.NA, "NULL": pd.NA, "null": pd.NA})
    # Jika string merupakan angka desimal .0 hasil konversi float
    cleaned = cleaned.str.replace(r"^(\d+)\.0$", r"\1", regex=True)
    return cleaned


def resolve_column(df: pd.DataFrame, table_name: str, role: str, required: bool = True) -> str | None:
    """Mencocokkan peran logis kolom ke nama kolom asli pada DataFrame."""
    override_col = SCHEMA_OVERRIDE.get(table_name, {}).get(role)
    if override_col:
        if override_col in df.columns:
            return override_col
        raise SchemaValidationError(
            f"Kolom override '{override_col}' untuk {table_name}.{role} tidak ditemukan. "
            f"Kolom tersedia: {list(df.columns)}"
        )

    lower_map = {c.strip().lower(): c for c in df.columns}
    candidates = COLUMN_CANDIDATES.get(table_name, {}).get(role, [])
    for cand in candidates:
        if cand.lower() in lower_map:
            return lower_map[cand.lower()]

    if required:
        raise SchemaValidationError(
            f"Kolom '{role}' pada tabel '{table_name}' tidak ditemukan otomatis.\n"
            f"Kandidat dicari: {candidates}\n"
            f"Kolom aktual pada CSV: {list(df.columns)}\n"
            f"Solusi: Tambahkan mapping pada SCHEMA_OVERRIDE di utils/config.py."
        )
    return None


def _build_calendar_columns(dim_date: pd.DataFrame, schema_date: dict[str, str | None]) -> pd.DataFrame:
    """Membuat kolom internal _date dan _year_month dari dim_date tanpa mengubah kolom asli."""
    df = dim_date.copy()
    full_date_col = schema_date.get("full_date")
    year_col = schema_date.get("year")
    month_col = schema_date.get("month")
    day_col = schema_date.get("day")
    pk_col = schema_date["pk"]

    if full_date_col is not None:
        df["_date"] = pd.to_datetime(df[full_date_col], errors="coerce")
    elif year_col and month_col and day_col:
        df["_date"] = pd.to_datetime(
            {
                "year": pd.to_numeric(df[year_col], errors="coerce"),
                "month": pd.to_numeric(df[month_col], errors="coerce"),
                "day": pd.to_numeric(df[day_col], errors="coerce"),
            },
            errors="coerce",
        )
    else:
        # Fallback jika Date_ID berformat YYYYMMDD (misalnya 20250131)
        df["_date"] = pd.to_datetime(normalize_key(df[pk_col]), format="%Y%m%d", errors="coerce")

    if df["_date"].isna().all():
        raise SchemaValidationError(
            f"Gagal mem-parsing tanggal pada dim_date.csv. "
            f"Kolom tersedia: {list(dim_date.columns)}. "
            f"Pastikan kolom tanggal terpetakan pada SCHEMA_OVERRIDE['dim_date']['full_date']."
        )

    df["_year_month"] = df["_date"].dt.to_period("M").astype(str)
    df["_key_date"] = normalize_key(df[pk_col])
    return df


def _classify_order_flow(orders_df: pd.DataFrame, order_type_col: str | None) -> pd.DataFrame:
    """
    Mengklasifikasikan alur pemesanan secara konsisten:
    - Store → Warehouse (Store_ID tidak NULL, Supplier_ID NULL)
    - Warehouse → Supplier (Supplier_ID tidak NULL, Store_ID NULL)
    Mendukung kolom Order_Type eksplisit maupun inferensi dari Foreign Key Galaxy Schema.
    """
    df = orders_df.copy()
    has_store = df["_key_store"].notna()
    has_wh = df["_key_warehouse"].notna()
    has_sup = df["_key_supplier"].notna()

    # Klasifikasi berbasis Foreign Key (paling akurat secara struktural pada Galaxy Schema)
    flow = np.select(
        [
            has_store & (~has_sup),
            has_sup & (~has_store),
            has_store & has_sup,
        ],
        [
            "Store → Warehouse",
            "Warehouse → Supplier",
            "Store → Supplier",
        ],
        default="Other / Unspecified",
    )

    # Jika semua fallback ke Unspecified tetapi ada kolom order_type eksplisit, gunakan normalisasi teks
    if order_type_col and (flow == "Other / Unspecified").all():
        raw_type = df[order_type_col].astype("string").str.lower().fillna("")
        flow = np.select(
            [
                raw_type.str.contains("store") & raw_type.str.contains("warehouse"),
                raw_type.str.contains("warehouse") & raw_type.str.contains("supplier"),
            ],
            ["Store → Warehouse", "Warehouse → Supplier"],
            default=df[order_type_col].astype("string").fillna("Other / Unspecified"),
        )

    df["_order_flow"] = flow

    # Identifikasi pihak pemesan (Ordering Party) & pihak penerima (Receiving Party)
    df["_ordering_party"] = np.where(
        df["_order_flow"] == "Store → Warehouse",
        df["_store_name"].fillna("Unknown Store"),
        np.where(
            df["_order_flow"] == "Warehouse → Supplier",
            df["_warehouse_name"].fillna("Unknown Warehouse"),
            df["_store_name"].fillna(df["_warehouse_name"]).fillna("Unknown"),
        ),
    )
    df["_receiving_party"] = np.where(
        df["_order_flow"] == "Store → Warehouse",
        df["_warehouse_name"].fillna("Unknown Warehouse"),
        np.where(
            df["_order_flow"] == "Warehouse → Supplier",
            df["_supplier_name"].fillna("Unknown Supplier"),
            df["_supplier_name"].fillna(df["_warehouse_name"]).fillna("Unknown"),
        ),
    )
    return df


def _classify_inventory_storage(inv_df: pd.DataFrame, loc_type_col: str | None) -> pd.DataFrame:
    """
    Memisahkan persediaan Store dan Warehouse berdasarkan Foreign Key yang tidak NULL
    agar tidak pernah terjadi penghitungan ganda.
    """
    df = inv_df.copy()
    has_store = df["_key_store"].notna()
    has_wh = df["_key_warehouse"].notna()

    storage_type = np.select(
        [
            has_store & (~has_wh),
            has_wh & (~has_store),
            has_store & has_wh,
        ],
        [
            "Store",
            "Warehouse",
            "Both (Check FK)",
        ],
        default="Unspecified",
    )

    if loc_type_col and (storage_type == "Unspecified").all():
        raw_loc = df[loc_type_col].astype("string").str.strip().str.title().fillna("Unspecified")
        storage_type = raw_loc

    df["_storage_type"] = storage_type
    df["_storage_name"] = np.where(
        df["_storage_type"] == "Store",
        df["_store_name"].fillna("Unknown Store"),
        np.where(
            df["_storage_type"] == "Warehouse",
            df["_warehouse_name"].fillna("Unknown Warehouse"),
            df["_store_name"].fillna(df["_warehouse_name"]).fillna("Unknown Location"),
        ),
    )
    # Kunci unik lokasi penyimpanan agar snapshot penutupan per produk-lokasi selalu akurat
    df["_storage_entity_key"] = (
        df["_storage_type"].astype(str)
        + "::"
        + np.where(
            df["_storage_type"] == "Store",
            df["_key_store"].fillna("NA").astype(str),
            df["_key_warehouse"].fillna("NA").astype(str),
        )
    )
    return df


@st.cache_data(show_spinner="Memuat 9 file CSV dan memvalidasi relasi Galaxy Schema...")
def load_and_prepare_data(data_dir_str: str) -> dict[str, Any]:
    """
    Membaca seluruh 9 CSV dari folder data/, memvalidasi skema,
    dan membentuk tabel ter-enrichment per Fact Table secara terpisah
    (tanpa cross-fact join) untuk mencegah duplikasi data.
    """
    data_dir = Path(data_dir_str)
    missing_files = [fname for fname in REQUIRED_FILES.values() if not (data_dir / fname).exists()]
    if missing_files:
        raise FileNotFoundError(
            f"File CSV berikut tidak ditemukan di folder '{data_dir}':\n- "
            + "\n- ".join(missing_files)
        )

    raw: dict[str, pd.DataFrame] = {}
    for key, fname in REQUIRED_FILES.items():
        df = pd.read_csv(data_dir / fname)
        df.columns = [c.strip() for c in df.columns]
        raw[key] = df

    # 1. Resolusi Skema Seluruh Tabel
    schema: dict[str, dict[str, str | None]] = {
        "dim_product": {
            "pk": resolve_column(raw["dim_product"], "dim_product", "pk"),
            "name": resolve_column(raw["dim_product"], "dim_product", "name"),
            "category": resolve_column(raw["dim_product"], "dim_product", "category", required=False),
        },
        "dim_date": {
            "pk": resolve_column(raw["dim_date"], "dim_date", "pk"),
            "full_date": resolve_column(raw["dim_date"], "dim_date", "full_date", required=False),
            "year": resolve_column(raw["dim_date"], "dim_date", "year", required=False),
            "month": resolve_column(raw["dim_date"], "dim_date", "month", required=False),
            "day": resolve_column(raw["dim_date"], "dim_date", "day", required=False),
        },
        "dim_store": {
            "pk": resolve_column(raw["dim_store"], "dim_store", "pk"),
            "name": resolve_column(raw["dim_store"], "dim_store", "name"),
            "location_fk": resolve_column(raw["dim_store"], "dim_store", "location_fk", required=False),
        },
        "dim_warehouse": {
            "pk": resolve_column(raw["dim_warehouse"], "dim_warehouse", "pk"),
            "name": resolve_column(raw["dim_warehouse"], "dim_warehouse", "name"),
            "location_fk": resolve_column(raw["dim_warehouse"], "dim_warehouse", "location_fk", required=False),
        },
        "dim_supplier": {
            "pk": resolve_column(raw["dim_supplier"], "dim_supplier", "pk"),
            "name": resolve_column(raw["dim_supplier"], "dim_supplier", "name"),
            "location_fk": resolve_column(raw["dim_supplier"], "dim_supplier", "location_fk", required=False),
        },
        "dim_location": {
            "pk": resolve_column(raw["dim_location"], "dim_location", "pk"),
            "city": resolve_column(raw["dim_location"], "dim_location", "city", required=False),
            "region": resolve_column(raw["dim_location"], "dim_location", "region", required=False),
        },
        "fact_sales": {
            "product_fk": resolve_column(raw["fact_sales"], "fact_sales", "product_fk"),
            "date_fk": resolve_column(raw["fact_sales"], "fact_sales", "date_fk"),
            "store_fk": resolve_column(raw["fact_sales"], "fact_sales", "store_fk"),
            "quantity_sold": resolve_column(raw["fact_sales"], "fact_sales", "quantity_sold"),
            "sales_amount": resolve_column(raw["fact_sales"], "fact_sales", "sales_amount"),
        },
        "fact_orders": {
            "product_fk": resolve_column(raw["fact_orders"], "fact_orders", "product_fk"),
            "date_fk": resolve_column(raw["fact_orders"], "fact_orders", "date_fk"),
            "store_fk": resolve_column(raw["fact_orders"], "fact_orders", "store_fk", required=False),
            "warehouse_fk": resolve_column(raw["fact_orders"], "fact_orders", "warehouse_fk", required=False),
            "supplier_fk": resolve_column(raw["fact_orders"], "fact_orders", "supplier_fk", required=False),
            "order_quantity": resolve_column(raw["fact_orders"], "fact_orders", "order_quantity"),
            "order_type": resolve_column(raw["fact_orders"], "fact_orders", "order_type", required=False),
        },
        "fact_inventory": {
            "product_fk": resolve_column(raw["fact_inventory"], "fact_inventory", "product_fk"),
            "date_fk": resolve_column(raw["fact_inventory"], "fact_inventory", "date_fk"),
            "store_fk": resolve_column(raw["fact_inventory"], "fact_inventory", "store_fk", required=False),
            "warehouse_fk": resolve_column(raw["fact_inventory"], "fact_inventory", "warehouse_fk", required=False),
            "stock_quantity": resolve_column(raw["fact_inventory"], "fact_inventory", "stock_quantity"),
            "location_type": resolve_column(raw["fact_inventory"], "fact_inventory", "location_type", required=False),
        },
    }

    # 2. Persiapan Dimension Tables (menambahkan kolom internal berawalan '_' tanpa menghapus kolom asli)
    dim_date = _build_calendar_columns(raw["dim_date"], schema["dim_date"])

    dim_location = raw["dim_location"].copy()
    dim_location["_key_location"] = normalize_key(dim_location[schema["dim_location"]["pk"]])
    city_col = schema["dim_location"]["city"]
    region_col = schema["dim_location"]["region"]
    dim_location["_loc_city"] = dim_location[city_col].astype(str) if city_col else "N/A"
    dim_location["_loc_region"] = dim_location[region_col].astype(str) if region_col else "N/A"
    loc_lookup = dim_location[["_key_location", "_loc_city", "_loc_region"]].drop_duplicates("_key_location")

    dim_product = raw["dim_product"].copy()
    dim_product["_key_product"] = normalize_key(dim_product[schema["dim_product"]["pk"]])
    dim_product["_product_name"] = dim_product[schema["dim_product"]["name"]].astype(str)
    cat_col = schema["dim_product"]["category"]
    dim_product["_product_category"] = (
        dim_product[cat_col].fillna("Uncategorized").astype(str) if cat_col else "All Categories"
    )
    prod_lookup = dim_product[["_key_product", "_product_name", "_product_category"]].drop_duplicates("_key_product")

    def _enrich_entity_with_location(
        df_dim: pd.DataFrame,
        dim_schema: dict[str, str | None],
        key_name: str,
        name_col_out: str,
        city_col_out: str,
    ) -> pd.DataFrame:
        out = df_dim.copy()
        out[key_name] = normalize_key(out[dim_schema["pk"]])
        out[name_col_out] = out[dim_schema["name"]].astype(str)
        loc_fk = dim_schema.get("location_fk")
        if loc_fk:
            out["_key_location"] = normalize_key(out[loc_fk])
            out = out.merge(loc_lookup, on="_key_location", how="left")
            out[city_col_out] = out["_loc_city"].fillna("N/A")
        else:
            out[city_col_out] = "N/A"
        return out[[key_name, name_col_out, city_col_out]].drop_duplicates(key_name)

    store_lookup = _enrich_entity_with_location(
        raw["dim_store"], schema["dim_store"], "_key_store", "_store_name", "_store_city"
    )
    warehouse_lookup = _enrich_entity_with_location(
        raw["dim_warehouse"], schema["dim_warehouse"], "_key_warehouse", "_warehouse_name", "_warehouse_city"
    )
    supplier_lookup = _enrich_entity_with_location(
        raw["dim_supplier"], schema["dim_supplier"], "_key_supplier", "_supplier_name", "_supplier_city"
    )
    date_lookup = dim_date[["_key_date", "_date", "_year_month"]].drop_duplicates("_key_date")

    # 3. Enrichment Fact Sales (Grain: Transaksi Penjualan)
    sales = raw["fact_sales"].copy()
    sales["_key_product"] = normalize_key(sales[schema["fact_sales"]["product_fk"]])
    sales["_key_date"] = normalize_key(sales[schema["fact_sales"]["date_fk"]])
    sales["_key_store"] = normalize_key(sales[schema["fact_sales"]["store_fk"]])
    sales["_qty_sold"] = pd.to_numeric(sales[schema["fact_sales"]["quantity_sold"]], errors="coerce").fillna(0.0)
    sales["_sales_amount"] = pd.to_numeric(sales[schema["fact_sales"]["sales_amount"]], errors="coerce").fillna(0.0)
    sales = (
        sales.merge(date_lookup, on="_key_date", how="left")
        .merge(prod_lookup, on="_key_product", how="left")
        .merge(store_lookup, on="_key_store", how="left")
    )

    # 4. Enrichment Fact Orders (Grain: Produk per Transaksi Pemesanan; FK Store/Warehouse/Supplier dapat NULL)
    orders = raw["fact_orders"].copy()
    orders["_key_product"] = normalize_key(orders[schema["fact_orders"]["product_fk"]])
    orders["_key_date"] = normalize_key(orders[schema["fact_orders"]["date_fk"]])
    orders["_key_store"] = (
        normalize_key(orders[schema["fact_orders"]["store_fk"]])
        if schema["fact_orders"]["store_fk"]
        else pd.Series(pd.NA, index=orders.index, dtype="string")
    )
    orders["_key_warehouse"] = (
        normalize_key(orders[schema["fact_orders"]["warehouse_fk"]])
        if schema["fact_orders"]["warehouse_fk"]
        else pd.Series(pd.NA, index=orders.index, dtype="string")
    )
    orders["_key_supplier"] = (
        normalize_key(orders[schema["fact_orders"]["supplier_fk"]])
        if schema["fact_orders"]["supplier_fk"]
        else pd.Series(pd.NA, index=orders.index, dtype="string")
    )
    orders["_order_qty"] = pd.to_numeric(orders[schema["fact_orders"]["order_quantity"]], errors="coerce").fillna(0.0)
    orders = (
        orders.merge(date_lookup, on="_key_date", how="left")
        .merge(prod_lookup, on="_key_product", how="left")
        .merge(store_lookup, on="_key_store", how="left")
        .merge(warehouse_lookup, on="_key_warehouse", how="left")
        .merge(supplier_lookup, on="_key_supplier", how="left")
    )
    orders = _classify_order_flow(orders, schema["fact_orders"]["order_type"])

    # 5. Enrichment Fact Inventory (Grain: Produk per Lokasi Penyimpanan per Tanggal Pencatatan)
    inventory = raw["fact_inventory"].copy()
    inventory["_key_product"] = normalize_key(inventory[schema["fact_inventory"]["product_fk"]])
    inventory["_key_date"] = normalize_key(inventory[schema["fact_inventory"]["date_fk"]])
    inventory["_key_store"] = (
        normalize_key(inventory[schema["fact_inventory"]["store_fk"]])
        if schema["fact_inventory"]["store_fk"]
        else pd.Series(pd.NA, index=inventory.index, dtype="string")
    )
    inventory["_key_warehouse"] = (
        normalize_key(inventory[schema["fact_inventory"]["warehouse_fk"]])
        if schema["fact_inventory"]["warehouse_fk"]
        else pd.Series(pd.NA, index=inventory.index, dtype="string")
    )
    inventory["_stock_qty"] = pd.to_numeric(
        inventory[schema["fact_inventory"]["stock_quantity"]], errors="coerce"
    ).fillna(0.0)
    inventory = (
        inventory.merge(date_lookup, on="_key_date", how="left")
        .merge(prod_lookup, on="_key_product", how="left")
        .merge(store_lookup, on="_key_store", how="left")
        .merge(warehouse_lookup, on="_key_warehouse", how="left")
    )
    inventory = _classify_inventory_storage(inventory, schema["fact_inventory"]["location_type"])

    # Rentang tanggal global berdasarkan seluruh fakta yang valid
    all_dates = pd.concat([sales["_date"], orders["_date"], inventory["_date"]]).dropna()
    min_date = all_dates.min().date() if not all_dates.empty else dim_date["_date"].min().date()
    max_date = all_dates.max().date() if not all_dates.empty else dim_date["_date"].max().date()

    filter_options = {
        "min_date": min_date,
        "max_date": max_date,
        "categories": sorted(prod_lookup["_product_category"].dropna().unique().tolist()),
        "products": sorted(prod_lookup["_product_name"].dropna().unique().tolist()),
        "stores": sorted(store_lookup["_store_name"].dropna().unique().tolist()),
        "warehouses": sorted(warehouse_lookup["_warehouse_name"].dropna().unique().tolist()),
        "suppliers": sorted(supplier_lookup["_supplier_name"].dropna().unique().tolist()),
        "order_flows": sorted(orders["_order_flow"].dropna().unique().tolist()),
    }

    return {
        "raw": raw,
        "schema": schema,
        "sales": sales,
        "orders": orders,
        "inventory": inventory,
        "dim_date": dim_date,
        "dim_product": prod_lookup,
        "dim_store": store_lookup,
        "dim_warehouse": warehouse_lookup,
        "dim_supplier": supplier_lookup,
        "filter_options": filter_options,
    }