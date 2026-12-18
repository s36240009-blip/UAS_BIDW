from pathlib import Path

APP_TITLE = "Supply Chain Performance & Bullwhip Effect Monitoring"
APP_SUBTITLE = (
    "An interactive dashboard for monitoring sales performance, "
    "ordering patterns, inventory levels, and supply chain variability."
)
ACADEMIC_DISCLAIMER = (
    "Catatan: Dataset yang digunakan pada dashboard ini merupakan "
    "dummy/synthetic data untuk keperluan proyek akademik Data Warehouse & Business Intelligence."
)

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "dataset"

# Opsional: ubah menjadi "Rp " atau "$ " sesuai satuan Sales_Amount pada dataset Anda.
CURRENCY_PREFIX = ""

# Palet warna korporat yang konsisten
COLORS = {
    "navy": "#1B365D",
    "primary": "#2E86AB",
    "teal": "#00A896",
    "amber": "#F39C12",
    "danger": "#D64550",
    "slate": "#64748B",
    "muted": "#94A3B8",
    "bg_card": "#FFFFFF",
    "border": "#E2E8F0",
}

REQUIRED_FILES = {
    "dim_product": "dim_product.csv",
    "dim_date": "dim_date.csv",
    "dim_store": "dim_store.csv",
    "dim_supplier": "dim_supplier.csv",
    "dim_warehouse": "dim_warehouse.csv",
    "dim_location": "dim_location.csv",
    "fact_sales": "fact_sales.csv",
    "fact_orders": "fact_orders.csv",
    "fact_inventory": "fact_inventory.csv",
}

# =============================================================================
# SCHEMA_OVERRIDE
# Jika salah satu nama kolom CSV Anda tidak terdeteksi otomatis,
# isi nama kolom persis sesuai CSV Anda di sini (tanpa mengubah file CSV asli).
# Contoh:
# SCHEMA_OVERRIDE = {
#     "fact_inventory": {"stock_quantity": "Ending_Inventory_Qty"},
# }
# =============================================================================
SCHEMA_OVERRIDE: dict[str, dict[str, str]] = {}

# Kandidat nama kolom umum untuk pencocokan otomatis (case-insensitive)
COLUMN_CANDIDATES: dict[str, dict[str, list[str]]] = {
    "dim_product": {
        "pk": ["Product_Key", "Product_ID", "ID_Product", "product_key", "product_id"],
        "name": ["Product_Name", "Product", "Nama_Produk", "product_name", "name"],
        "category": ["Product_Category", "Category", "Kategori", "product_category", "category"],
    },
    "dim_date": {
        "pk": ["Date_ID", "Date_Key", "ID_Date", "date_id", "date_key"],
        "full_date": ["Full_Date", "Date", "Calendar_Date", "Tanggal", "full_date", "date"],
        "year": ["Year", "Tahun", "year"],
        "month": ["Month", "Month_Number", "Bulan", "month"],
        "day": ["Day", "Day_of_Month", "Hari", "day"],
    },
    "dim_store": {
        "pk":  ["Store_Key", "Store_ID", "ID_Store", "store_key", "store_id"],
        "name": ["Store_Name", "Store", "Nama_Toko", "store_name", "name"],
        "location_fk": ["Location_ID", "Location_Key", "ID_Location", "location_id", "location_key"],
    },
    "dim_warehouse": {
        "pk": ["Warehouse_Key", "Warehouse_ID", "ID_Warehouse", "warehouse_key", "warehouse_id"],
        "name": ["Warehouse_Name", "Warehouse", "Nama_Gudang", "warehouse_name", "name"],
        "location_fk": ["Location_ID", "Location_Key", "ID_Location", "location_id", "location_key"],
    },
    "dim_supplier": {
        "pk": ["Supplier_Key", "Supplier_ID", "ID_Supplier", "supplier_key", "supplier_id"],
        "name": ["Supplier_Name", "Supplier", "Nama_Supplier", "Nama_Pemasok", "supplier_name", "name"],
        "location_fk": ["Location_ID", "Location_Key", "ID_Location", "location_id", "location_key"],
    },
    "dim_location": {
        "pk": ["Location_Key", "Location_ID", "ID_Location", "location_key", "location_id"],
        "city": ["City", "Location_Name", "Kota", "city", "location_name"],
        "region": ["Region", "Province", "State", "Provinsi", "region", "province"],
    },
    "fact_sales": {
        "product_fk": ["Product_ID", "Product_Key", "product_id", "product_key"],
        "date_fk": ["Date_ID", "Date_Key", "date_id", "date_key"],
        "store_fk": ["Store_ID", "Store_Key", "store_id", "store_key"],
        "quantity_sold": ["Quantity_Sold", "Qty_Sold", "Units_Sold", "quantity_sold"],
        "sales_amount": ["Sales_Amount", "Total_Sales", "Revenue", "sales_amount"],
    },
    "fact_orders": {
        "product_fk": ["Product_ID", "Product_Key", "product_id", "product_key"],
        "date_fk": ["Date_ID", "Date_Key", "date_id", "date_key"],
        "store_fk": ["Store_ID", "Store_Key", "store_id", "store_key"],
        "warehouse_fk": ["Warehouse_ID", "Warehouse_Key", "warehouse_id", "warehouse_key"],
        "supplier_fk": ["Supplier_ID", "Supplier_Key", "supplier_id", "supplier_key"],
        "order_quantity": ["Order_Quantity", "Quantity_Ordered", "Qty_Ordered", "order_quantity"],
        "order_type": ["Order_Type", "Order_Flow", "Flow_Type", "Transaction_Type", "order_type"],
    },
    "fact_inventory": {
        "product_fk": ["Product_ID", "Product_Key", "product_id", "product_key"],
        "date_fk": ["Date_ID", "Date_Key", "date_id", "date_key"],
        "store_fk": ["Store_ID", "Store_Key", "store_id", "store_key"],
        "warehouse_fk": ["Warehouse_ID", "Warehouse_Key", "warehouse_id", "warehouse_key"],
        "stock_quantity": [
            "Stock_Quantity",
            "Closing_Stock",
            "Ending_Stock",
            "Inventory_Quantity",
            "Quantity_On_Hand",
            "Stock_On_Hand",
            "Stock_Level",
            "Stock_Qty",
            "stock_quantity",
            "closing_stock",
        ],
        "location_type": ["Location_Type", "Storage_Type", "Entity_Type", "location_type"],
    },
}