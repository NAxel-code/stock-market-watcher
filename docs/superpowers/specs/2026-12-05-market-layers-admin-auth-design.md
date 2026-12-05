# Desain: Layer Market (Global · US · SGX · IDX), Login Admin/User, Technical Desk Admin-Only

Tanggal: 2026-12-05 · Status: draf, menunggu persetujuan

## 1. Maksud & alasan

StockPulse sekarang terasa padat. Header berisi 10 link dan 6 tombol, dan tiap halaman punya filter market sendiri yang tidak konsisten. Contohnya, Map memakai `US/ID/SG`, Calendar memakai `ALL/US/SG/ID`, dan News menggabungkan ID+SG menjadi "ASIA". Pemilik ingin UI yang bersih dengan acuan prototipe TetraHedge (`Downloads/tetrahedge-prototype.html`). Pengguna memilih satu market di header, lalu **seluruh aplikasi** mengikuti market itu.

Selain itu, analisis teknikal (Technical Desk) menjadi fitur khusus admin. Karena itu perlu login terpisah untuk admin dan user. IDX Lot Calculator dihapus.

## 2. Tujuan, non-tujuan, anti-tujuan

**Tujuan**
- Ada 4 layer dengan bentuk identik: **Global, US, SGX, IDX**. Setiap layer punya set halaman yang sama, dan datanya hanya dari market layer itu.
- Layer **Global** memakai halaman yang sama, tetapi datanya gabungan dari ketiga market (US+SGX+IDX).
- Header baris atas hanya berisi logo, search, pilihan layer, dan akun/login. Link halaman ada di baris kedua.
- Ada halaman `/login` (user) dan `/admin/login` (admin).
- Technical Desk (`/desk` dan `/backtest`) hanya bisa diakses admin. Pembatasan ini dipaksakan di **backend**, dan di UI tab-nya disembunyikan total untuk non-admin.
- IDX Lot Calculator dihapus seluruhnya.
- Bahasa visual mengikuti prototipe (lihat §9).

**Non-tujuan**
- Halaman kelola user untuk admin. Promosi admin hanya lewat `.env`.
- Login Google/Supabase. Tombol Google OAuth dihapus.
- Pencabutan token di server saat logout. JWT tetap stateless (keterbatasan yang sudah ada dan dicatat di §7).
- Sumber data berbayar untuk data yang belum punya sumber gratis, misalnya yield SBN Indonesia.

**Anti-tujuan** (gagal walaupun secara teknis berjalan)
- Mengisi kekosongan data dengan angka palsu atau hardcoded yang tampak live. Data yang tidak tersedia harus diberi label jujur, misalnya "Belum terhubung".
- Global dibuat sebagai desain atau halaman terpisah, bukan layer yang sama dengan data gabungan.
- Data Technical Desk masih bisa diambil oleh non-admin lewat API langsung.

## 3. Batasan

- Stack tetap: Next.js 16 App Router, TanStack Query, Zustand, FastAPI, Pydantic v2, SQLite (`backend/data/stockpulse.db`) lewat `app/db/store.py`, dan data dari yfinance serta RSS gratis.
- Auth tetap memakai sistem yang ada: JWT HS256 dari `app/core/security.py` dan tabel `users` di SQLite. Supabase hanya opsional dan tidak dipakai untuk role.
- Aturan `AGENTS.md`: semua fetch lewat TanStack Query, Pydantic untuk semua schema, Vitest/pytest untuk kode baru, dan tanpa secret hardcoded.
- Semua teks UI baru dibuat dwibahasa EN/ID lewat `lib/i18n.ts`.

## 4. Pendekatan

| | A. Layer di URL (**dipilih**) | B. Layer hanya di state Zustand |
|---|---|---|
| Bentuk | `/{layer}/{halaman}`, misalnya `/idx/screener` | URL tetap, `selectedMarket` di store |
| Untung | Link bisa dibagikan, tombol back berfungsi, cocok dengan App Router, sama dengan prototipe | Perubahan route lebih sedikit |
| Rugi | Halaman lama harus dipindah ke struktur baru | Link tidak bisa dibagikan, back tidak mengembalikan market, Global sebagai Home jadi canggung |

Pemilik memilih **A**.

## 5. Layer & routing

**Definisi market** dari suffix ticker, ditulis sebagai satu util bersama `getTickerMarket(ticker)` di frontend dan padanannya di backend:
- `IDX`: `.JK`
- `SGX`: `.SI`
- `US`: tanpa suffix (indeks `^…` diperlakukan sesuai konfigurasinya)
- Lainnya (`.L`, misalnya CSPX.L/VWRA.L): **hanya muncul di Global**

**Route**: `app/[layer]/[page]`, dengan `layer ∈ global | us | sgx | idx` dan `page` salah satu dari:

`overview · portfolio · watchlist · movers · map · sectors · screener · calendar · news · macro · models`

- Layer atau halaman yang tidak valid menghasilkan `notFound()`.
- `/` diarahkan ke layer terakhir yang dibuka (disimpan di cookie supaya bisa dibaca saat redirect di server), atau ke `/global/overview` saat kunjungan pertama.
- Route lama (`/markets`, `/map`, `/screener`, `/calendar`, `/news`, `/macro`, `/models`, `/portfolio`, `/watchlist`) di-redirect permanen ke padanannya di bawah `/global/…`.
- `/stocks/[ticker]` tetap di luar layer. Pil layer di header menyala sesuai market ticker tersebut.

**Isi halaman per layer**

| Halaman | Layer tunggal (US / SGX / IDX) | Global (gabungan 3 market) | Perubahan backend |
|---|---|---|---|
| Overview | Kartu indeks (^GSPC / ^STI / ^JKSE), bar sesi bursa, tabel saham universe dengan 1D dan rentang 52 minggu, cuplikan event terdekat | 3 kartu market (indeks + bar sesi + status), ringkasan portfolio, watchlist dikelompokkan per market (mengikuti Home prototipe) | Pakai `/market/summary` dan `/market/status` yang sudah ada, tambah filter `market` bila perlu |
| Portfolio | Holding market itu saja, nilai dalam mata uang market | Semua holding termasuk LSE, dikelompokkan per market dengan subtotal, total dalam mata uang pilihan | `/portfolio/analyze` menerima `market` opsional, atau analisis dihitung dari holding yang sudah difilter (keputusan builder) |
| Watchlist | Ticker market itu saja | Semua ticker, dikelompokkan per market | Tidak ada. Filter di frontend. Ticker yang ditambahkan dari layer mana pun disimpan ke satu watchlist yang sama |
| Movers | Top gainers, losers, dan paling aktif dari universe market | Peringkat gabungan berdasarkan % perubahan, dengan badge market | **Baru**: `GET /market/movers?market=` |
| Map | Treemap universe market | Tiga blok treemap berdampingan, satu per market | Pakai `/stocks/batch`, dengan universe dipindah ke backend |
| Sectors | Kinerja rata-rata per sektor | Sektor × market | **Baru**: `GET /market/sectors?market=` |
| Screener | **Live**: filter atas universe (harga, 1D, jarak dari high 52 minggu, market cap, sektor) dan preset screen per market | Gabungan universe | **Baru**: `GET /market/screener?market=&…`. Data hardcoded di halaman screener lama dihapus |
| Calendar | Earnings dan dividen ticker market itu, plus libur bursa | Semua event, dengan badge market | `/market/calendar` menerima `market` |
| News | Feed RSS market itu (US: Yahoo/CNBC; SGX: Google News STI/SGX/MAS; IDX: Google News IHSG/BEI/Bank Indonesia) | Semua berita dengan badge market, ditambah filter topik (Tech/Macro) | `/market/news` menerima `market`, dan setiap item diberi tag market |
| Macro | US: Fed, kurva Treasury. SGX: SORA, MAS, USD/SGD. IDX: BI-Rate, CPI (World Bank), USD/IDR. Yang tidak punya sumber diberi label "Belum terhubung" | Tabel bank sentral ketiga market (setting, langkah terakhir, "why it matters"), matriks FX, ditambah komoditas dan yield global dari halaman `/markets` lama | `/market/macro` menerima `market` |
| Models | Sinyal tren SMA 10 bulan untuk instrumen market itu (indeks atau ETF lokal yang tersedia di yfinance) | Set lintas market yang sekarang | `/market/models` menerima `market` |

**Universe per market** didefinisikan sekali di backend (modul baru, misalnya `app/services/market_universe.py`) dan dipakai Movers, Map, Sectors, Screener, dan Calendar. US 16 dan IDX 16 diambil dari `DEFAULT_WATCHLIST`. Universe SGX diperluas dari 6 menjadi sekitar 10–15 ticker. Setiap ticker wajib dicek tersedia di yfinance.

**Halaman `/markets` lama** dibagi: indeks ke Overview, unusual movers ke Movers, serta FX, yield, dan komoditas ke Macro Global.

## 6. Header & navigasi

```
┌───────────────────────────────────────────────────────────────────────┐
│ ◬ StockPulse   [ Search…  Ctrl K ]  Global │ US │ SGX │ IDX    Masuk ▾ │
├───────────────────────────────────────────────────────────────────────┤
│ Overview Portfolio Watchlist Movers Map Sectors Screener Calendar     │
│ News Macro Models                              ● US buka · tutup 04:00 │
└───────────────────────────────────────────────────────────────────────┘
```

- **Baris 1** berisi logo, search (`SearchCommand`), pil layer, dan akun. Pil layer berupa link ke halaman yang **sama** di layer lain, misalnya dari `/us/screener` ke `/idx/screener`.
- **Baris 2** berisi tab halaman untuk layer aktif dan status sesi ringkas di kanan. Di Global ditampilkan tiga titik status, satu per market.
- **Menu akun (▾)**: mata uang total (hanya relevan di Global), bahasa, tema, panduan/tour, badge `ADMIN` bila admin, dan logout. Tamu hanya melihat tombol "Masuk" yang mengarah ke `/login`.
- `MarketStatusRibbon` diganti status ringkas di baris 2 dan bar sesi di Overview.
- Bottom nav mobile disesuaikan dengan struktur baru (keputusan builder, lihat §11).
- Search: hasil dari market layer aktif diurutkan di atas, tetapi semua ticker tetap bisa dicari.
- Spotlight tour: target elemen disesuaikan dengan header baru, langkah yang tidak relevan dihapus.

## 7. Auth: admin & user

**Database (SQLite)**
- Tambah kolom `users.role TEXT NOT NULL DEFAULT 'user'`, dengan nilai `'user' | 'admin'`. Untuk DB lama, migrasinya idempoten di `_init_schema`: `ALTER TABLE` bila kolom belum ada.
- `migrations.sql` (Supabase) ikut ditambah kolom `role` agar tetap sejalan.

**Seed admin**
- Saat backend start, bila `ADMIN_EMAIL` dan `ADMIN_PASSWORD` di-set: buat akun admin bila belum ada, atau set `role='admin'` dan perbarui hash password sesuai `.env`. Dengan begitu `.env` menjadi sumber kebenaran.
- Password admin minimal 12 karakter. Bila lebih pendek, backend menulis log error dan tidak membuat admin.
- `.env.example` ditambah `ADMIN_EMAIL`, `ADMIN_PASSWORD`, dan `JWT_SECRET_KEY` dengan catatan bahwa variabel ini wajib di-set. Tanpa itu, sesi hilang tiap restart karena secret efemeral.

**Token & otorisasi**
- JWT menambah klaim `role`.
- Dependency baru `require_admin`: tanpa token menghasilkan **401**, dengan token tetapi bukan admin menghasilkan **403**. Role dibaca ulang dari DB, bukan hanya dari klaim, sehingga penurunan role langsung berlaku.
- `GET /stocks/{ticker}/desk` dan `GET /stocks/{ticker}/backtest` memakai `require_admin`.
- `POST /auth/register` selalu membuat `role='user'`, dan field role dari klien diabaikan.
- Endpoint baru `POST /auth/admin/login` hanya menerima akun admin. Akun non-admin mendapat 403 dengan pesan umum.
- `POST /auth/login` menerima semua akun, termasuk admin.
- `GET /auth/me` dan `AuthUserProfile` menyertakan `role`.

**Frontend**
- `/login` berisi tab Masuk/Daftar: email, password, dan nama tampilan opsional. Formnya divalidasi dengan Zod.
- `/admin/login` hanya berisi email dan password, tanpa pendaftaran.
- Setelah login, pengguna diarahkan ke `?next=` bila ada dan aman (hanya path internal), atau ke overview layer terakhir.
- `AuthModal` dihapus. Pemicu `stockpulse:open-auth` diganti navigasi ke `/login?next=…`.
- `UserProfile` di store ditambah `role`. Tab Technical Desk hanya dirender dan datanya hanya di-fetch bila `role === 'admin'`. Untuk non-admin, tab default di halaman saham adalah Interactive Chart.
- Logout menghapus token di klien (perilaku yang sudah ada). Pencabutan token di server **tidak** termasuk cakupan ini.

## 8. Penghapusan IDX Lot Calculator

Yang dihapus: `IdxLotCalculator.tsx`, `IdxLotCalculator.test.tsx`, tab dan import di `StockDetailClient.tsx`, string i18n terkait, serta penyebutan di `README.md` dan `README.id.md`.

Logika ARA/ARB dan jam bursa di backend (`idx_rules.py`) **tetap**, karena masih dipakai untuk info status market.

## 9. Bahasa visual (dari prototipe)

- **Tipografi:** Geist untuk teks UI dan Geist Mono hanya untuk angka, ticker, dan badge, dimuat lewat `next/font`. Saat ini hampir semua teks memakai mono.
- **Kontrol segmen berbentuk pil:** item aktif berlatar putih dan teks gelap. Dipakai untuk pil layer, mata uang, dan filter.
- **Baris eyebrow di atas H1**, misalnya "Market workspace · IDX (BEI) · harga dalam IDR".
- **Bar sesi bursa:** garis waktu buka/istirahat/tutup dengan penanda jam sekarang dan badge `DELAYED` / `CLOSE · 3 Dec`.
- **Tabel padat bergaris tipis:** angka rata kanan dan `tabular-nums`, mini bar rentang 52 minggu, serta baris kelompok per market dengan subtotal.
- **Label data yang jujur:** `SAMPLE`, `Belum terhubung`, `DELAYED`.
- Palet Obsidian yang sudah ada dipertahankan.
- Banner "Prototype · prices frozen" dan halaman "How it's built" **tidak** diambil.

## 10. Tahapan

Setiap tahap bisa dijalankan dan diuji sendiri.

1. **Auth & desk:** role, seed admin, `require_admin`, `/login`, `/admin/login`, Desk khusus admin, dan penghapusan IDX Lot Calculator.
2. **Kerangka layer:** routing `/[layer]/[page]`, redirect route lama, header baru, tipografi, bar sesi, dan pemindahan halaman yang ada. Pada tahap ini filter market masih memakai data yang sudah ada dan difilter di frontend bila memungkinkan.
3. **Data per market:** universe di backend, endpoint movers/sectors/screener, serta parameter `market` untuk news, calendar, macro, dan models.

## 11. Pengujian

- **pytest:** migrasi kolom role, seed admin (buat, perbarui, password terlalu pendek), `require_admin` (401/403/200), register tidak bisa menjadi admin, admin login menolak user, dan endpoint baru per market termasuk gabungan Global.
- **Vitest:** `getTickerMarket`, validasi layer/halaman, pil layer mempertahankan halaman aktif, tab Desk tersembunyi untuk non-admin, filter Portfolio/Watchlist per layer, dan form login dengan Zod.
- **Playwright** (`scripts/test_webapp_playwright.py`) disesuaikan dengan route baru.
- Test yang dipindah atau dihapus: `IdxLotCalculator.test.tsx` dihapus, `MarketsPage.test.tsx` dan `AnalysisDeskTab.test.tsx` disesuaikan.

## 12. Diserahkan ke builder

- Daftar ticker universe SGX dan preset screen per market.
- Instrumen Models per market (pilih yang tersedia di yfinance, lainnya diberi label "Belum terhubung").
- Detail visual (spasi, ukuran) dalam batas §9, layout mobile, dan bottom nav.
- Pembagian isi `/markets` lama bila ada bagian yang tidak cocok dengan pemetaan di §5.
- Apakah analisis portfolio per layer dihitung di backend (parameter `market`) atau dari holding yang sudah difilter.
