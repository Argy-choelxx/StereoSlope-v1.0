# StereoSlope

Analisis kinematik potensi longsor lereng batuan (planar, wedge, toppling)
berbasis stereonet. Project Akhir TIMD.

## Unduh
Ambil `StereoSlope_v1.exe` di halaman **Releases** (Windows saja).

## Menjalankan dari kode
Butuh Python 3.11 atau lebih baru.

    pip install -r requirements.txt
    python app.py

## Format data
Kolom wajib: `Strike` (atau `DipDir`) dan `Dip`.
Opsional: `Jenis`/`Type`, `Stasiun`/`Station`, `Spasi cm`/`Spacing (cm)`, `ID`.
Header di baris pertama, hanya sheet pertama yang dibaca.
Strike/DipDir 0-360, Dip 0-90. Disarankan format .xlsx atau .csv.

| Jenis | Strike | Dip | Stasiun | Spasi cm |
|---|---|---|---|---|
| Kekar | 10 | 56 | ST-1 | 25 |
| Sesar | 111 | 72 | ST-1 | |

## Aturan strike
Default: tangan kiri (dip direction = strike - 90). Bisa diganti ke tangan
kanan di panel Settings.

## Pengembang
Argyanto Fakhar Ghaly,
Danendra Alvaro Badriansyah,
Jonathan RC tampubolon,
Febri Saputra
- Teknik Geologi, Universitas Padjadjaran
Dibantu oleh Claude (Anthropic)
