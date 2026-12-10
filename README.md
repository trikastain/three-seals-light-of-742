# The Three Seals: Light of 742 — Jianghu Encyclopedia

Aplikasi web statis berupa ensiklopedia dan game pendek, memakai data dari dokumen
*Jianghu_Tiga_Meterai_Lengkap.md* (repo `trikastain/Three-Meterai`).

> Catatan nama: judul kini **The Three Seals: Light of 742**. Nama dalam cerita
> (Perjanjian Tiga Meterai, Monumen Tiga Meterai) tetap dipakai sebagai istilah kanon.

Dokumen aslinya berisi 13.215 baris dan 614 judul. Proyek ini memakai bagian yang
layak dijadikan katalog permainan: 24 sekte, 24 senjata, 37 tokoh (22 sejarah dan
15 tokoh hidup), 12 rahasia berlapis, dan 20 perang/pemberontakan.

## Aset

Semua aset visual dan audio dibuat sendiri untuk proyek ini oleh
`tools/gen_assets.py` (Pillow + NumPy + FFmpeg), tanpa paket art/audio pihak
ketiga. `assets/` berisi 1.963 gambar dan 23 audio:

- 24 ikon sekte, 24 ikon senjata, 37 potret tokoh (semua unik), 12 sigil,
  20 banner perang, 18 banner kerajaan, 12 ikon bentang, 3 latar, dan 3 elemen UI.
- 45 banner provinsi, 135 ikon kabupaten, 405 ikon kecamatan, 1.215 ikon desa,
  dan 10 emblem faksi — semuanya diambil dari nama, bentang, penghidupan,
  konflik, dan `art` di `js/world.js`, bukan aset acak.
- 3 lagu loop 24 detik (`music_jejak`, `music_peta`, `music_perang`) dan 20 SFX.
  SFX mencakup klik/UI, pilihan, perang, damai, level, mulai, peta, maju waktu,
  rekrut, militer, rakat, hukum, diplomatik, deklarasi, simpan/muat, mulai ulang,
  tab, dan tujuan. Semua audio terverifikasi 200, berdurasi sesuai manifest,
  dan tidak senyap.
- `assets/manifest.js` / `assets/manifest.json` mendaftar file dan jumlah entri;
  `CREDITS.md` menjelaskan sumber dan lisensi aset.

Total gambar naik dari 153 menjadi 1.963 (sekitar 12,8x), melewati target 10x.
Kartu, infobox, pilihan beranda, pemilih perguruan, akhir game, detail provinsi,
dan diplomasi memuat gambar ini secara langsung; `tools/test_browser.js`
memastikan URL tersebut 200, gambar terdekode, 37 potret unik, dan tidak ada
404 aset.

## Menjalankan

```bash
cd three-meterai-game
python3 -m http.server 8000
```

Buka `http://localhost:8000/`. Server lokal disarankan karena beberapa browser
membatasi `localStorage` pada file://; aplikasi tetap statis dan tidak butuh build.

Untuk distribusi satu file, jalankan `npm run build:html5`. Hasilnya
`the-three-seals.html` (±31 MB) berisi kedua aplikasi — ensiklopedia/Jejak dan
Peta — dengan seluruh gambar (WebP q90) dan audio (OGG) sebagai data URI.
Buka langsung secara double-click; tidak perlu server dan tidak perlu folder
`assets/` di sebelahnya. Simpanan tetap per browser. Setelah `npm run genassets`
atau mengubah JS/CSS, jalankan ulang `npm run build:html5` agar file tunggal
memuat versi terbaru.

## Fitur

- **Beranda** — ringkasan dunia, entri pilihan, dan dua pintu game: **Jejak** (game pendek) dan **Peta** (game strategi).
- **Sekte / Senjata / Tokoh / Rahasia / Perang** — daftar dengan filter, lalu
  halaman detail bergaya ensiklopedia (infobox, teks kanon, tautan terkait).
- **Pencarian global** — ketik di bilah pencarian atau tekan `/`; hasil menunjukkan
  kategori dan menuju halaman detail.
- **Jejak: The Three Seals** — game pendek: pilih salah satu dari 24 perguruan, lalu
  tiga keputusan. Pilihan mengubah jalan (disiplin/kebebasan), reputasi, Qi, dan
  ending (Penjaga Piagam, Pembuka Bukti, Penimbang, Penghubung). Rahasia yang
  ditunjukkan mengikuti jenis perguruan. Progres disimpan otomatis di
  `localStorage`; `#/jejak/reset` memulai kembali.
- **Peta (game strategi 742 TM)** — `peta.html` membuka peta 45 provinsi dan
  mekanisme grand-strategy: administrasi kabupaten/kecamatan/desa, pajak dan
  pengembangan, pasukan/penjaga, diplomasi (hubungan, aliansi, tutur), perang
  dengan skor dan damai, hukum, peristiwa, suksesi, serta simpan/muat. Lihat
  bagian di bawah.

Data entri diturunkan langsung dari dokumen. Alur cerita di dalam game adalah
ilustrasi playability, bukan klaim kanon tambahan; angka korban sengaja tidak
ditetapkan pasti sesuai peringatan di dokumen.

## Peta: cara bermain

Buka `peta.html` (tautan **Peta** di navigasi ensiklopedia) dan pilih satu dari
15 kerajaan (3 provinsi) atau 3 kekaisaran (9–27 provinsi). Peta menampilkan
45 provinsi; klik salah satu untuk membuka pusat, bentang, penghidupan, benih
konflik, dan hierarki 3 kabupaten → 3 kecamatan → 3 desa.

- **Waktu:** tombol 30 hari / 1 tahun memindahkan kalender TM (360 hari + 5
  hari penutup, 744 kacau). Setiap tahun memuat pajak, biaya, manusia, prestise,
  peristiwa, perang, dan suksesi bila penguasa mencapai usia akhir.
- **Wilayah:** rekrut pasukan (15 emas), pasang/panggil penjaga, rakatkan
  provinsi (40 emas, maks. level 5), dan lihat pajak efektif sesuai hukum.
- **Diplomasi:** hubungan per kerajaan (-100…100), aliansi (80 emas), tutur
  (25 emas), dan nyatakan perang dengan memilih target serta provinsi tujuan.
- **Perang:** setiap pertempuran menaikkan/naikkan skor; mencapai ±70 atau 5
  putaran memunculkan damai. Pilih ambil provinsi, bayar tebusan, serahkan
  provinsi, atau lanjut perang. Penaklukan 3 provinsi memberi prestise dan
  menuntaskan tujuan untuk pemain kerajaan.
- **Hukum:** pajak (wesel/rakyat/bea), air (piagam/konsesi/katron), suksesi
  (dinasti/elektif/berpara). Perubahan menurunkan prestise 10.
- **Peristiwa:** delapan peristiwa berkisar utang, sekte, paceklik, arsip,
  perbatasan, qi, dan diplomasi; setiap pilihan punya biaya/manfaat.
- **Suksesi:** pewaris dan pilihan Wei Jing untuk Timur Raya; suksesi memunculkan
  modal.
- **Simpan/muat:** `localStorage` (kunci `tm-peta-v1`). "Mulai ulang" menghapus
  simpanan.

Mekanik sengaja sederhana dibanding CK3: satu perang per target, lawan statis
berdasarkan jumlah provinsi, tanpa advisor/decision fisik, tanpa ekonomi per
kepala keluarga, dan tidak ada diplomasi multi-pihak yang penuh. Ini lapisan
strategi yang bisa dimainkan, bukan replika penuh CK3.

Struktur tambahan: `peta.html`, `css/strategy.css`, `js/strategy.js`,
`js/world.js`, `tools/smoke_strategy.js`. `js/world.js` dibuat oleh
`tools/parse_world.py` dari dokumen sumber (3/15/45/135/405/1215/10).

## Struktur

```
index.html              kerangka halaman ensiklopedia (tautan Peta)
styles.css              tata letak gaya ensiklopedia
peta.html               kerangka game strategi Peta
css/strategy.css        gaya game strategi (dark)
js/data.js              data turunan (dibuat otomatis)
js/world.js              data administrasi 3/15/45/135/405/1215/10
js/app.js                router, halaman, pencarian, dan game Jejak
js/strategy.js          logika game Peta
js/audio.js              audio loop + SFX dan tombol suara
assets/                  1.963 gambar dan 23 audio hasil generate
tools/gen_assets.py       menghasilkan 153 gambar inti dan 23 audio
tools/gen_world_assets.py menghasilkan 1.810 gambar administrasi/faksi dari world.js
tools/build_single.py membangun the-three-seals.html tunggal (WebP/OGG data URI)
tools/parse_data.py     memparsing dokumen Markdown menjadi js/data.js
tools/parse_world.py     memparsing dokumen menjadi js/world.js
tools/smoke.js          uji ensiklopedia dan Jejak dengan jsdom
tools/smoke_strategy.js uji game Peta dengan jsdom
tools/verify_assets.py  verifier tanpa browser: jumlah, ukuran, unik, audio
tools/test_browser.js   uji browser headless: rute, aset, tata letak, game
tools/test_single.js    uji build the-three-seals.html dari file://
CREDITS.md               sumber dan lisensi aset
package.json            skrip npm
```

## Membuat ulang data dan aset

```bash
python3 tools/parse_data.py
npm run genassets
```

Skrip data mencari dokumen di `../Three-Meterai/` oleh default. Beri path lain bila
berada di lokasi berbeda:

```bash
python3 tools/parse_data.py /path/to/Jianghu_Tiga_Meterai_Lengkap.md
```

Parser membaca tabel (`SJT`, `H`, rahasia, perang) dan bagian `#### SKxx` untuk
perguruan, termasuk pemimpin yang tercantum di dalam bullet Letak
(`Ketua`, `Tetua utama`, `Rektor`, `Pemimpin`, `Pendiri ...`).

`npm run genassets` membuat ulang 1.963 gambar dan 23 audio. Dua skrip jalan
berurutan: `tools/gen_assets.py` untuk aset inti, lalu
`tools/gen_world_assets.py` membaca `js/world.js` dan membuat 45 banner provinsi,
135 ikon kabupaten, 405 ikon kecamatan, 1.215 ikon desa, dan 10 emblem faksi.
Generator butuh Pillow, NumPy, Node.js (membaca `js/data.js` dan `js/world.js`),
dan ffmpeg/ffprobe dengan libvorbis. Gambar dan manifest deterministik; PCM
audio juga deterministik, walaupun container OGG bisa berbeda bila di-encode
ulang karena serial Ogg. Konten audio tetap sama.

## Menguji

```bash
npm run build:html5
# hasil: the-three-seals.html (±31 MB), dua app + semua aset sebagai data URI
npm test
# logika jsdom: ensiklopedia, Jejak, dan Peta
npm run verify:assets
# 2.086 pemeriksaan aset: jumlah, ukuran, 1.963 gambar unik, potret unik, durasi/level audio
npm run test:browser
# browser headless: 117 rute detail, 1.963 gambar, 23 audio, 20 SFX, 37 potret unik,
# 3 kabupaten/9 kecamatan/27 desa per provinsi, 10 emblem faksi, tata letak
# 1440/800/390, alur game dua jalur, reset, dan peta.html
npm run test:html5
# build file:// dari the-three-seals.html: mode Peta/Ensiklopedia, 1.986 aset data URI,
# Jejak/ending, peta 45 provinsi, tata letak 1440/800/390, dan tanpa request eksternal
```

Uji jsdom mencakup jumlah entri, kelengkapan field, semua 117 rute detail,
pencarian, filter jenis, alur game dua jalur, ending, dan reset. Uji Peta
memulai salah satu kerajaan, memeriksa peta 45 provinsi, kelima tab, perang
sampai modal damai, detail kabupaten, perubahan hukum, dan kemajuan waktu.

`npm run test:browser` memakai `playwright-core` dan Chromium asli. Jalankan
`npm install` bila dependensi belum ada; browser default diuji di
`/usr/local/bin/chromium`. Bila Chromium di lokasi lain, set
`CHROMIUM_PATH=/path/to/chromium`. Uji ini memastikan semua aset 200, gambar
terdekode, potret tokoh unik, tidak ada 404 aset, satu h1 per rute, tanpa
overflow horizontal, dan tombol pilihan game benar-benar diklik (bukan sekadar
state hook).

## Catatan

- Nama, gelar, dan angka berasal dari dokumen sumber; penyebutan "STM"/"TM" dan
  bentuk tanggal dibiarkan seperti tulisan sumber.
- Dokumen memberi judul "21 tokoh sejarah" tetapi tabel 21.1 memuat H00–H21
  (22 baris); data ini memuat semuanya, termasuk Chen Bei Xuan (H00).
- Kode dan teks berbahasa Indonesia; beberapa nama tokoh sengaja tidak diromanisasi.
- Proyek ini bukan afiliasi dengan Paradox Interactive atau situs wiki Crusader Kings;
  gaya navigasi ensiklopedia hanya sebagai acuan tampilan.
