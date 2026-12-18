# Dokumentasi Dataset Sintetis — Supply Chain Performance & Bullwhip Effect Monitoring

> **Catatan penting:** seluruh data pada paket ini adalah **data sintetis (dummy)** yang dibuat untuk **keperluan akademik** (proyek Data Warehouse & Business Intelligence). Nama toko, pemasok, gudang, alamat, dan angka transaksi bersifat fiktif dan **bukan data operasional perusahaan nyata**.

## 1. Ringkasan Umum

- Konteks: perusahaan ritel dengan 4 toko, 2 gudang distribusi, dan 3 pemasok di Pulau Jawa.
- Periode: 1 Januari – 31 Desember 2025. Mata uang: Rupiah (IDR). Satuan kuantitas: unit produk.
- Skema: **Galaxy Schema** (3 fact table — Sales, Orders, Inventory — berbagi dimension Product, Date, Store, Warehouse; Supplier dan Location dipakai bersama).
- Format: CSV, UTF-8, pemisah koma, header di baris pertama, tanggal `YYYY-MM-DD`. Nilai NULL ditulis sebagai sel kosong.
- `Date_Key` berformat integer `YYYYMMDD` (mis. 20250315).

## 2. Jumlah Baris per File

| File | Jenis | Jumlah Baris | Kolom |
|---|---|---:|---|
| `dim_product.csv` | Dimension | 5 | Product_Key, Product_ID, Product_Name, Product_Category, Product_Size |
| `dim_date.csv` | Dimension | 365 | Date_Key, Full_Date, Day, Month, Quarter, Year |
| `dim_store.csv` | Dimension | 4 | Store_Key, Store_ID, Store_Name, Store_Address, Location_Key |
| `dim_supplier.csv` | Dimension | 3 | Supplier_Key, Supplier_ID, Supplier_Name, Supplier_Address, Location_Key |
| `dim_warehouse.csv` | Dimension | 2 | Warehouse_Key, Warehouse_ID, Warehouse_Name, Warehouse_Address, Location_Key |
| `dim_location.csv` | Dimension | 9 | Location_Key, City, Regency, Province, Region |
| `fact_sales.csv` | Fact | 500 | Sales_Key, Product_Key, Date_Key, Store_Key, Quantity_Sold, Sales_Amount, M |
| `fact_orders.csv` | Fact | 200 | Order_Key, Product_Key, Date_Key, Ordering_Store_Key, Ordering_Warehouse_Key, Receiving_Warehouse_Key, Receiving_Supplier_Key, Order_Quantity, M |
| `fact_inventory.csv` | Fact | 360 | Inventory_Key, Product_Key, Date_Key, Store_Key, Warehouse_Key, Stock_Quantity, M |

Total: 1448 baris data (di luar header).

## 3. Struktur Tabel

**`dim_product.csv`** — 5 produk: Beras Premium 5 kg (Rp72.000), Minyak Goreng 2 L (Rp38.000), Susu UHT Full Cream 1 L (Rp19.500), Mi Instan Goreng Isi 5 (Rp16.500), Deterjen Cair 800 ml (Rp29.000). Harga satuan tidak disimpan di dimensi (sesuai rancangan), tetapi tetap konsisten per `Product_Key` di `fact_sales`.

**`dim_date.csv`** — Kalender harian 365 baris. `Month` berupa angka 1–12, `Quarter` berformat Q1–Q4.

**`dim_store.csv`** — 4 toko: Jakarta Selatan, Bandung, Surabaya, Malang. Setiap toko memiliki `Location_Key` berbeda.

**`dim_supplier.csv`** — 3 pemasok: Tangerang, Semarang, Gresik.

**`dim_warehouse.csv`** — 2 gudang: Cikarang (melayani toko Jakarta Selatan & Bandung) dan Sidoarjo (melayani toko Surabaya & Malang).

**`dim_location.csv`** — 9 lokasi (4 toko + 3 pemasok + 2 gudang), masing-masing dipakai tepat satu entitas.

**`fact_sales.csv`** — Grain: satu produk pada satu transaksi di satu toko pada satu tanggal. `Sales_Amount = Quantity_Sold × harga produk`. Setiap kombinasi produk–bulan memiliki 8–9 transaksi (total 500).

**`fact_orders.csv`** — Grain: satu produk pada satu transaksi pemesanan. 120 baris alur **Store → Warehouse** dan 80 baris alur **Warehouse → Supplier**.

**`fact_inventory.csv`** — Grain: satu produk pada satu lokasi (toko atau gudang) pada satu tanggal. Snapshot **akhir bulan** (Date_Key = hari terakhir tiap bulan): 5 produk × (4 toko + 2 gudang) × 12 bulan = 360 baris.

## 4. Hubungan Primary Key dan Foreign Key

| Tabel | Primary Key | Foreign Key → Tabel Referensi |
|---|---|---|
| dim_product | Product_Key | — |
| dim_date | Date_Key | — |
| dim_location | Location_Key | — |
| dim_store | Store_Key | Location_Key → dim_location |
| dim_supplier | Supplier_Key | Location_Key → dim_location |
| dim_warehouse | Warehouse_Key | Location_Key → dim_location |
| fact_sales | Sales_Key | Product_Key → dim_product; Date_Key → dim_date; Store_Key → dim_store |
| fact_orders | Order_Key | Product_Key → dim_product; Date_Key → dim_date; Ordering_Store_Key → dim_store (nullable); Ordering_Warehouse_Key → dim_warehouse (nullable); Receiving_Warehouse_Key → dim_warehouse (nullable); Receiving_Supplier_Key → dim_supplier (nullable) |
| fact_inventory | Inventory_Key | Product_Key → dim_product; Date_Key → dim_date; Store_Key → dim_store (nullable); Warehouse_Key → dim_warehouse (nullable) |

Aturan NULL:
- **fact_orders, alur Store → Warehouse:** `Ordering_Store_Key` dan `Receiving_Warehouse_Key` terisi; `Ordering_Warehouse_Key` dan `Receiving_Supplier_Key` NULL.
- **fact_orders, alur Warehouse → Supplier:** `Ordering_Warehouse_Key` dan `Receiving_Supplier_Key` terisi; `Ordering_Store_Key` dan `Receiving_Warehouse_Key` NULL.
- **fact_inventory:** persis salah satu dari `Store_Key` atau `Warehouse_Key` terisi.

## 5. Hasil Validasi Konsistensi

Validasi dijalankan langsung pada file CSV yang dihasilkan.

| # | Pemeriksaan | Hasil | Keterangan |
|---:|---|---|---|
| 1 | Primary Key unik & tidak null (9 tabel) | **LULUS** |  |
| 2 | FK dim_store.Location_Key -> dim_location | **LULUS** |  |
| 3 | FK dim_supplier.Location_Key -> dim_location | **LULUS** |  |
| 4 | FK dim_warehouse.Location_Key -> dim_location | **LULUS** |  |
| 5 | FK fact_sales.Product_Key -> dim_product | **LULUS** |  |
| 6 | FK fact_sales.Date_Key -> dim_date | **LULUS** |  |
| 7 | FK fact_orders.Product_Key -> dim_product | **LULUS** |  |
| 8 | FK fact_orders.Date_Key -> dim_date | **LULUS** |  |
| 9 | FK fact_inventory.Product_Key -> dim_product | **LULUS** |  |
| 10 | FK fact_inventory.Date_Key -> dim_date | **LULUS** |  |
| 11 | FK fact_sales.Store_Key -> dim_store | **LULUS** |  |
| 12 | FK fact_orders.Ordering_Store_Key -> dim_store | **LULUS** |  |
| 13 | FK fact_orders.Ordering_Warehouse_Key -> dim_warehouse | **LULUS** |  |
| 14 | FK fact_orders.Receiving_Warehouse_Key -> dim_warehouse | **LULUS** |  |
| 15 | FK fact_orders.Receiving_Supplier_Key -> dim_supplier | **LULUS** |  |
| 16 | FK fact_inventory.Store_Key -> dim_store | **LULUS** |  |
| 17 | FK fact_inventory.Warehouse_Key -> dim_warehouse | **LULUS** |  |
| 18 | Fact Orders: tiap baris tepat satu alur (Store->WH atau WH->Supplier), NULL sesuai aturan | **LULUS** | Store→WH=120, WH→Supplier=80 |
| 19 | Fact Inventory: hanya Store_Key ATAU Warehouse_Key terisi | **LULUS** | baris toko=240, baris gudang=120 |
| 20 | Kuantitas penjualan > 0 | **LULUS** |  |
| 21 | Order_Quantity > 0 | **LULUS** |  |
| 22 | Stock_Quantity >= 0 | **LULUS** |  |
| 23 | Sales_Amount = Quantity_Sold x harga konsisten per produk | **LULUS** | harga satuan: P1=72,000, P2=38,000, P3=19,500, P4=16,500, P5=29,000 |
| 24 | Format tanggal YYYY-MM-DD & rentang 2025-01-01..2025-12-31 (365 hari) | **LULUS** |  |
| 25 | Setiap Location_Key dipakai tepat satu entitas (toko/pemasok/gudang) | **LULUS** |  |
| 26 | Tidak ada nilai kosong tak terduga di tabel dimensi | **LULUS** |  |
| 27 | Rekonsiliasi stok toko (agregat per produk): stok_t = stok_t-1 + order Store->WH - penjualan | **LULUS** |  |
| 28 | Rekonsiliasi stok gudang (agregat per produk): stok_t = stok_t-1 + order WH->Supplier - order Store->WH | **LULUS** |  |
| 29 | Seluruh produk memiliki penjualan & pemesanan di setiap bulan (12 bulan) | **LULUS** |  |
| 30 | Snapshot inventory: 5 produk x 6 lokasi x 12 bulan = 360 baris | **LULUS** |  |
| 31 | Bullwhip ratio berbeda antarproduk & >1 untuk semua produk | **LULUS** | tertinggi: 4 (Mi Instan Goreng Isi 5) |

**Ringkasan: 31 dari 31 pemeriksaan lulus.**

### Logika Konsistensi Antar-Fact Table

Untuk setiap produk dan bulan, ketiga fact table saling cocok pada tingkat agregat:

- Stok toko akhir bulan = stok toko bulan sebelumnya + order Store→Warehouse − Quantity_Sold
- Stok gudang akhir bulan = stok gudang bulan sebelumnya + order Warehouse→Supplier − order Store→Warehouse

Asumsi: pesanan diterima pada bulan yang sama (tanpa lead time antarbulan). Persediaan awal (Desember 2024) tidak disertakan, sehingga rekonsiliasi berlaku mulai Februari 2025 dan Januari menjadi titik awal. Total stok toko/gudang per produk dialokasikan ke masing-masing lokasi secara proporsional (dengan variasi acak), sehingga rekonsiliasi eksak berlaku pada level agregat produk, bukan per toko/gudang individual.

## 6. Panduan Perhitungan Bullwhip Effect

**Rumus:** Bullwhip Effect Ratio = Var(Order_Quantity bulanan) / Var(Quantity_Sold bulanan), dihitung per produk dari 12 nilai bulanan (varians sampel, n−1). Nilai > 1 berarti pemesanan lebih berfluktuasi daripada penjualan.

Karena `fact_orders` memuat dua tahap rantai pasok, tersedia beberapa cara perhitungan:

1. **Utama (disarankan untuk dashboard): Store → Warehouse vs Penjualan.** Filter `Ordering_Store_Key IS NOT NULL`. Ini membandingkan permintaan toko ke gudang dengan penjualan ritel pada level volume yang sebanding.
2. **Tahap hulu: Warehouse → Supplier vs order Store → Warehouse.** Filter `Ordering_Warehouse_Key IS NOT NULL` terhadap order tahap 1. Menunjukkan amplifikasi tambahan di hulu.
3. **Total order vs penjualan.** Memakai seluruh `Order_Quantity`. Karena kedua alur dijumlahkan, volume order ±2× penjualan sehingga rasio varians membesar secara mekanis. Untuk perbandingan yang adil gunakan versi berbasis CV² (Var/Mean² order dibagi Var/Mean² penjualan).

### Hasil BWE per Produk (nilai acuan hasil perhitungan dataset)

| Product_Key | Produk | Var Penjualan | Var Order Store→WH | **BWE Store→WH** | Var Order WH→Supplier | BWE WH→Supplier (vs Store→WH) | BWE Total | BWE Total (CV²) |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | Beras Premium 5 kg | 10,243 | 17,373 | **1.70** | 27,036 | 1.56 | 8.50 | 1.94 |
| 2 | Minyak Goreng 2 L | 9,670 | 27,364 | **2.83** | 76,315 | 2.79 | 20.10 | 4.71 |
| 3 | Susu UHT Full Cream 1 L | 2,802 | 4,190 | **1.50** | 8,282 | 1.98 | 8.58 | 2.14 |
| 4 | Mi Instan Goreng Isi 5 | 4,982 | 24,852 | **4.99** | 81,353 | 3.27 | 39.07 | 9.76 |
| 5 | Deterjen Cair 800 ml | 3,330 | 6,133 | **1.84** | 12,258 | 2.00 | 10.69 | 2.64 |

Produk dengan amplifikasi tertinggi: **Mi Instan Goreng Isi 5** (BWE 4.99); terendah: **Susu UHT Full Cream 1 L** (BWE 1.50).

## 7. Ringkasan KPI (acuan untuk memeriksa dashboard)

| KPI | Nilai |
|---|---:|
| Total Sales | Rp 1.335.371.500 |
| Total Units Sold | 38.429 unit |
| Total Units Ordered (semua alur) | 78.219 unit |
| — dari alur Store → Warehouse | 38.851 unit |
| — dari alur Warehouse → Supplier | 39.368 unit |
| Total Closing Stock (31 Des 2025) | 8.086 unit |
| — di toko | 3.401 unit |
| — di gudang | 4.685 unit |

Closing stock per produk (31 Des 2025): Product_Key 1 = 1.820, Product_Key 2 = 1.752, Product_Key 3 = 1.406, Product_Key 4 = 2.180, Product_Key 5 = 928.

## 8. Tips Penggunaan di Tableau / Streamlit

- Hubungkan fact table ke dimensi lewat `Product_Key`, `Date_Key`, dan `Store_Key`/`Warehouse_Key`/`Supplier_Key`. Karena ini galaxy schema, agregasikan tiap fact table **secara terpisah per bulan dan produk** lalu gabungkan hasilnya (jangan melakukan join langsung antar-fact table agar tidak terjadi duplikasi baris).
- Untuk Closing Stock, filter `Date_Key = 20251231`. Jangan menjumlahkan stok lintas bulan karena stok bersifat snapshot (semi-additive).
- Untuk tren stok toko vs gudang, bedakan lokasi dengan `Store_Key IS NOT NULL` / `Warehouse_Key IS NOT NULL`.
- Untuk menampilkan lokasi, hubungkan `dim_store`, `dim_warehouse`, atau `dim_supplier` ke `dim_location` melalui `Location_Key`.

## 9. Disclaimer

Dataset ini sepenuhnya sintetis, dibangkitkan dengan skrip berbasis acak (seed tetap) dan aturan musiman sederhana (mis. kenaikan menjelang Lebaran Maret dan akhir tahun). Dataset tidak mewakili perusahaan, merek, atau pemasok yang sebenarnya, dan hanya untuk keperluan akademik.