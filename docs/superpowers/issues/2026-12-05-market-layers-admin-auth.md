# Layer market (Global / US / SGX / IDX), login admin & user, Technical Desk khusus admin

## Latar belakang

Navbar lama memuat terlalu banyak kontrol, dan setiap halaman mencampur data US dan IDX tanpa pilihan market. Technical Desk bisa dibuka siapa saja, dan kalkulator lot IDX sudah tidak dipakai.

## Perubahan

### Navigasi & layer market
- Navbar dua baris. Baris atas: logo, pencarian (Ctrl/Cmd+K), pilihan layer **Global · US · SGX · IDX**, menu akun. Baris bawah: tab halaman dan status sesi bursa.
- Layer disimpan di URL: `/{layer}/{page}`, misalnya `/idx/screener` atau `/global/news`. Pindah layer tetap di halaman yang sama.
- Halaman per layer: Overview, Portfolio, Watchlist, Movers, Map, Sectors, Screener, Calendar, News, Macro, Models.
- **Global** menggabungkan data ketiga market. US, SGX, dan IDX masing-masing berdiri sendiri. Portfolio dan Watchlist difilter per layer.
- `/` mengarah ke layer terakhir lewat cookie `sp_layer` (default Global). Route lama (`/markets`, `/screener`, `/news`, dan lainnya) di-redirect permanen ke `/global/...`.
- Status sesi memakai jam lokal tiap bursa, termasuk jeda siang SGX dan IDX.

### Backend
- Endpoint baru: `/market/movers`, `/market/sectors`, `/market/screener` (parameter `market=GLOBAL|US|SGX|IDX`).
- `/market/macro`, `/market/news`, `/market/calendar`, `/market/models` sekarang menerima `market`.
- Universe saham per market: US 16, SGX 14, IDX 16, semuanya sudah dicek ke yfinance.
- Fed funds target diambil dari NY Fed (EFFR target range). BI-Rate belum punya sumber gratis, jadi tampil "Belum terhubung" dan tidak diisi angka karangan.

### Auth & admin
- Halaman `/login` (user, termasuk daftar) dan `/admin/login` (admin saja).
- Kolom `role` di tabel `users` (migrasi idempoten). Admin di-seed dari `ADMIN_EMAIL` / `ADMIN_PASSWORD` di `.env`, dengan panjang password minimal 12 karakter.
- Dependency `require_admin` membaca ulang role dari DB. Endpoint desk dan backtest mengembalikan 401/403 untuk non-admin, dengan cache `private`.
- Tab Technical Desk disembunyikan total untuk non-admin.
- Parameter `next` di halaman login dijaga dari open redirect.

### Dihapus
- Kalkulator lot IDX beserta testnya.
- Komponen yang tidak dipakai lagi: AuthModal, CurrencySwitcher, LanguageSwitcher, MarketStatusRibbon, ThemeToggle, TerminalDashboard, TerminalWatchlist, MarketsBoard, useMarketsOverview.

## Kriteria selesai
- [x] Backend `pytest`: 113 lulus
- [x] Frontend `vitest`: 125 lulus, `tsc --noEmit` bersih, `eslint` 0 error, `next build` sukses (44 route layer di-prerender)
- [x] Dicek di browser: Global/SGX overview, IDX screener, US news, Global/IDX macro, Global calendar
- [x] Guest tidak melihat Desk dan API desk mengembalikan 401. Admin login, diarahkan ke `next`, dan Desk tampil.

## Belum dikerjakan / tindak lanjut
- [ ] `/market/overview` (`markets_screen.py`): `SOVEREIGN_RATES_CONFIG` berisi yield statis, dan harga fallback/sintetis (batu bara, nikel) tidak ditandai `is_stale`. Bagian ini sengaja tidak ditampilkan di Macro Global sampai ada sumber live.
- [ ] MAS SORA sering tidak tersedia (timeout dari MAS Open API).
- [ ] BI-Rate: cari sumber resmi yang bisa diambil otomatis.
- [ ] Unusual movers (z-score) dari halaman `/markets` lama belum dipindah ke halaman Movers.
- [ ] Kolom `role` belum ditambahkan ke skema Supabase, karena RLS belum ada.
- [ ] Satu test frontend sempat gagal sekali dari 4 kali run penuh dan tidak terulang. Perlu dicari test mana yang flaky.
