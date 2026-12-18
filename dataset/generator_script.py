import numpy as np, pandas as pd, datetime as dt, calendar, os
rng = np.random.default_rng(2025)
OUT = "/mnt/user-data/outputs/dataset"
os.makedirs(OUT, exist_ok=True)

def split_int(total, weights):
    w = np.array(weights, float); w = w / w.sum()
    raw = w * total; base = np.floor(raw).astype(int)
    rem = int(total - base.sum())
    idx = np.argsort(-(raw - base))[:rem]
    base[idx] += 1
    return base

def rand_split(total, n, minv=1):
    w = rng.dirichlet(np.ones(n) * 6)
    parts = split_int(total - minv * n, w) + minv
    return parts

# ---------------- Dimensions ----------------
dim_location = pd.DataFrame([
 (1,"Jakarta Selatan","Kota Jakarta Selatan","DKI Jakarta","Jawa Bagian Barat"),
 (2,"Bandung","Kota Bandung","Jawa Barat","Jawa Bagian Barat"),
 (3,"Surabaya","Kota Surabaya","Jawa Timur","Jawa Bagian Timur"),
 (4,"Malang","Kota Malang","Jawa Timur","Jawa Bagian Timur"),
 (5,"Tangerang","Kabupaten Tangerang","Banten","Jawa Bagian Barat"),
 (6,"Semarang","Kota Semarang","Jawa Tengah","Jawa Bagian Tengah"),
 (7,"Gresik","Kabupaten Gresik","Jawa Timur","Jawa Bagian Timur"),
 (8,"Cikarang","Kabupaten Bekasi","Jawa Barat","Jawa Bagian Barat"),
 (9,"Sidoarjo","Kabupaten Sidoarjo","Jawa Timur","Jawa Bagian Timur"),
], columns=["Location_Key","City","Regency","Province","Region"])

dim_store = pd.DataFrame([
 (1,"STR-001","Toko Nusantara Kebayoran","Jl. Contoh Raya No. 10, Kebayoran Baru, Jakarta Selatan",1),
 (2,"STR-002","Toko Nusantara Dago","Jl. Contoh Dago No. 25, Coblong, Bandung",2),
 (3,"STR-003","Toko Nusantara Tunjungan","Jl. Contoh Tunjungan No. 7, Genteng, Surabaya",3),
 (4,"STR-004","Toko Nusantara Dinoyo","Jl. Contoh Dinoyo No. 18, Lowokwaru, Malang",4),
], columns=["Store_Key","Store_ID","Store_Name","Store_Address","Location_Key"])

dim_supplier = pd.DataFrame([
 (1,"SUP-001","PT Sumber Pangan Makmur","Kawasan Industri Contoh Blok A-5, Tangerang",5),
 (2,"SUP-002","PT Tirta Niaga Sejahtera","Jl. Contoh Industri No. 33, Semarang",6),
 (3,"SUP-003","PT Karya Distribusi Utama","Jl. Contoh Raya Gresik No. 12, Gresik",7),
], columns=["Supplier_Key","Supplier_ID","Supplier_Name","Supplier_Address","Location_Key"])

dim_warehouse = pd.DataFrame([
 (1,"WH-001","Gudang Distribusi Cikarang","Kawasan Pergudangan Contoh Blok C-12, Cikarang",8),
 (2,"WH-002","Gudang Distribusi Sidoarjo","Kawasan Pergudangan Contoh Blok B-3, Sidoarjo",9),
], columns=["Warehouse_Key","Warehouse_ID","Warehouse_Name","Warehouse_Address","Location_Key"])

dim_product = pd.DataFrame([
 (1,"PRD-001","Beras Premium 5 kg","Bahan Pokok","5 kg"),
 (2,"PRD-002","Minyak Goreng 2 L","Bahan Pokok","2 L"),
 (3,"PRD-003","Susu UHT Full Cream 1 L","Minuman","1 L"),
 (4,"PRD-004","Mi Instan Goreng Isi 5","Makanan Instan","5 x 85 g"),
 (5,"PRD-005","Deterjen Cair 800 ml","Kebutuhan Rumah Tangga","800 ml"),
], columns=["Product_Key","Product_ID","Product_Name","Product_Category","Product_Size"])
PRICE = {1:72000, 2:38000, 3:19500, 4:16500, 5:29000}

days = pd.date_range("2025-01-01","2025-12-31")
dim_date = pd.DataFrame({
 "Date_Key": days.strftime("%Y%m%d").astype(int),
 "Full_Date": days.strftime("%Y-%m-%d"),
 "Day": days.day, "Month": days.month,
 "Quarter": ["Q%d"%q for q in days.quarter], "Year": days.year})
def dkey(m, d): return int(f"2025{m:02d}{d:02d}")

# ---------------- Simulation parameters ----------------
P = [1,2,3,4,5]
BASE = {1:700, 2:620, 3:560, 4:950, 5:360}          # base monthly units
SEAS = np.array([0.92,0.97,1.18,1.05,0.95,0.93,0.96,1.00,0.95,0.98,1.05,1.20])
SEXP = {1:1.2, 2:1.5, 3:0.9, 4:1.0, 5:1.0}
NOISE= {1:0.07, 2:0.10, 3:0.06, 4:0.07, 5:0.09}
A1   = {1:0.05, 2:0.35, 3:0.0, 4:0.55, 5:0.2}
A2   = {1:0.0, 2:0.2, 3:0.0, 4:0.3, 5:0.1}
STORE_W = np.array([0.34,0.24,0.26,0.16])
PRIM_WH = {1:1, 2:1, 3:2, 4:2}

D = {}; Dprev = {}
for p in P:
    d = BASE[p]*(SEAS**SEXP[p])*np.exp(rng.normal(0,NOISE[p],12))
    D[p] = np.round(d).astype(int)

# ---------------- Fact Sales ----------------
extra = set(rng.choice(60, 20, replace=False).tolist())
rows=[]; sales_store = {}   # (p,m)->array per store
sk=1; i=0
for p in P:
    tilt = rng.dirichlet(np.ones(4)*40)
    for m in range(1,13):
        n = 9 if i in extra else 8; i+=1
        qtys = rand_split(int(D[p][m-1]), n, minv=5)
        w = STORE_W*(0.8+0.4*rng.random(4))*(tilt/tilt.mean()); w/=w.sum()
        used=set(); per_store=np.zeros(4,int)
        for q in qtys:
            while True:
                s = int(rng.choice(4,p=w))+1; d = int(rng.integers(1,calendar.monthrange(2025,m)[1]+1))
                if (s,d) not in used: used.add((s,d)); break
            per_store[s-1]+=q
            rows.append((p,dkey(m,d),s,int(q),int(q)*PRICE[p]))
        sales_store[(p,m)] = per_store
rows.sort(key=lambda r:(r[1],r[0],r[2]))
fact_sales = pd.DataFrame(rows, columns=["Product_Key","Date_Key","Store_Key","Quantity_Sold","Sales_Amount"])
fact_sales.insert(0,"Sales_Key",range(1,len(fact_sales)+1))

# ---------------- Simulate stocks & order volumes (network level) ----------------
S1={}; S2={}; ST={}; WH={}
for p in P:
    st_prev = int(D[p][0]*1.0); wh_prev = int(D[p][0]*1.4)
    d_prev = D[p][0]*0.95; s1_prev = D[p][0]*1.0
    for m in range(1,13):
        d = D[p][m-1]
        # stage 1: store -> warehouse
        s1 = d + A1[p]*(d-d_prev) + 0.2*(1.0*d - st_prev) + rng.normal(0,0.025*d)
        s1 = int(max(round(s1), d - st_prev + 0.15*d, 0.2*d))
        st_close = st_prev + s1 - d
        # stage 2: warehouse -> supplier
        s2 = s1 + A2[p]*(s1-s1_prev) + 0.2*(1.4*s1 - wh_prev) + rng.normal(0,0.03*s1)
        s2 = int(max(round(s2), s1 - wh_prev + 0.2*s1, 0.2*s1))
        wh_close = wh_prev + s2 - s1
        S1[(p,m)],S2[(p,m)],ST[(p,m)],WH[(p,m)] = s1,s2,st_close,wh_close
        st_prev,wh_prev,d_prev,s1_prev = st_close,wh_close,d,s1

# ---------------- Fact Orders (200 rows) ----------------
two = set(rng.choice(60, 20, replace=False).tolist())
orows=[]; i=0
for p in P:
    for m in range(1,13):
        nd = calendar.monthrange(2025,m)[1]
        # Store -> Warehouse (2 rows)
        parts = rand_split(S1[(p,m)], 2, minv=10)
        sw = sales_store[(p,m)]/sales_store[(p,m)].sum()
        for q in parts:
            s = int(rng.choice(4,p=sw))+1
            wh = PRIM_WH[s] if rng.random()<0.9 else 3-PRIM_WH[s]
            orows.append((p,dkey(m,int(rng.integers(1,nd+1))),s,None,wh,None,int(q)))
        # Warehouse -> Supplier (1 or 2 rows)
        n2 = 2 if i in two else 1; i+=1
        parts = rand_split(S2[(p,m)], n2, minv=10)
        for q in parts:
            wh = int(rng.integers(1,3)); sup = int(rng.integers(1,4))
            orows.append((p,dkey(m,int(rng.integers(1,nd+1))),None,wh,None,sup,int(q)))
orows.sort(key=lambda r:(r[1],r[0]))
fact_orders = pd.DataFrame(orows, columns=["Product_Key","Date_Key","Ordering_Store_Key","Ordering_Warehouse_Key","Receiving_Warehouse_Key","Receiving_Supplier_Key","Order_Quantity"])
fact_orders.insert(0,"Order_Key",range(1,len(fact_orders)+1))
for c in ["Ordering_Store_Key","Ordering_Warehouse_Key","Receiving_Warehouse_Key","Receiving_Supplier_Key"]:
    fact_orders[c]=fact_orders[c].astype("Int64")

# ---------------- Fact Inventory (360 rows) ----------------
irows=[]
for p in P:
    for m in range(1,13):
        eom = dkey(m, calendar.monthrange(2025,m)[1])
        sw = sales_store[(p,m)]/sales_store[(p,m)].sum()
        w = sw*(0.85+0.3*rng.random(4)); st = split_int(ST[(p,m)], w)
        for s in range(4): irows.append((p,eom,s+1,None,int(st[s])))
        ww = np.array([sw[0]+sw[1], sw[2]+sw[3]])*(0.9+0.2*rng.random(2))
        wh = split_int(WH[(p,m)], ww)
        for w_ in range(2): irows.append((p,eom,None,w_+1,int(wh[w_])))
fact_inventory = pd.DataFrame(irows, columns=["Product_Key","Date_Key","Store_Key","Warehouse_Key","Stock_Quantity"])
fact_inventory.insert(0,"Inventory_Key",range(1,len(fact_inventory)+1))
for c in ["Store_Key","Warehouse_Key"]: fact_inventory[c]=fact_inventory[c].astype("Int64")

tables = dict(dim_product=dim_product,dim_date=dim_date,dim_store=dim_store,dim_supplier=dim_supplier,
 dim_warehouse=dim_warehouse,dim_location=dim_location,fact_sales=fact_sales,fact_orders=fact_orders,fact_inventory=fact_inventory)
for n,t in tables.items(): t.to_csv(f"{OUT}/{n}.csv", index=False, encoding="utf-8")
pd.to_pickle(tables, "/home/claude/tables.pkl")

# quick bullwhip view
fs=fact_sales.merge(dim_date[["Date_Key","Month"]],on="Date_Key"); fo=fact_orders.merge(dim_date[["Date_Key","Month"]],on="Date_Key")
sm=fs.groupby(["Product_Key","Month"]).Quantity_Sold.sum().unstack(0)
o1=fo[fo.Ordering_Store_Key.notna()].groupby(["Product_Key","Month"]).Order_Quantity.sum().unstack(0)
o2=fo[fo.Ordering_Warehouse_Key.notna()].groupby(["Product_Key","Month"]).Order_Quantity.sum().unstack(0)
ot=fo.groupby(["Product_Key","Month"]).Order_Quantity.sum().unstack(0)
print(pd.DataFrame({"S1/Sales":o1.var()/sm.var(),"S2/S1":o2.var()/o1.var(),"Total/Sales":ot.var()/sm.var(),"S2/Sales":o2.var()/sm.var()}).round(2))
print({n:len(t) for n,t in tables.items()})
