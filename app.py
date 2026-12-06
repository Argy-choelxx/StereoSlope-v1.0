# =====================================================================
#  STEREOSLOPE (versi desktop)
#  Analisis kinematik potensi longsor lereng batuan (planar, wedge,
#  toppling) berbasis stereonet.
#  TIMD - Project Akhir
#
#  Cara menjalankan:   python app.py
#  Library            : customtkinter pandas matplotlib numpy openpyxl pillow
# =====================================================================

# ===== TAHAP 0: IMPORT & KONFIGURASI =====
# Library: pandas/numpy (data & hitungan), matplotlib (stereonet & grafik),
# customtkinter + tkinter (jendela aplikasi), json (simpan sesi).
import json
import os
import re
import sys
from functools import lru_cache
import numpy as np
import pandas as pd
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import customtkinter as ctk
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from PIL import Image, ImageDraw, ImageTk

ctk.set_appearance_mode("light")          # tema terang
ctk.set_default_color_theme("blue")

# Warna status bidang pada stereonet & tabel
WARNA = {"Aman": "#2e9e5b", "Planar": "#d62728",
         "Toppling": "#ff7f0e", "Wedge": "#7b3fbf"}
WARNA_BARIS = {"Aman": "#e6f5ec", "Planar": "#fde3e3",
               "Toppling": "#ffeedd", "Wedge": "#efe6fa"}
BIRU_TUA, HIJAU, LATAR = "#1f3a5f", "#16a06a", "#f3f5f8"

# Identitas aplikasi (ditampilkan di Bantuan > Tentang). GANTI nama pengembang di sini.
APP_NAMA, APP_VERSI = "StereoSlope", "1.0"
PENGEMBANG = ["Argyanto Fakhar Ghaly", "Danendra Alvaro Badriansyah", "Jonathan RC Tampubolon", ]
MATKUL = "TIMD - Project Akhir | Teknik Geologi, Universitas Padjadjaran"

# Pilihan format input dan aturan strike
FORMAT_STRIKE, FORMAT_DD = "Strike / Dip", "Dip Direction / Dip"
KIRI, KANAN = "Tangan kiri", "Tangan kanan"

# Nama kolom alternatif yang dikenali saat membuka file
ALIAS = {"strike": "Strike", "jurus": "Strike", "dipdir": "DipDir",
         "dip direction": "DipDir", "dip_direction": "DipDir", "dd": "DipDir",
         "dip": "Dip", "kemiringan": "Dip", "jenis": "Jenis", "id": "ID",
         "stasiun": "Stasiun", "station": "Stasiun",
         "spasi_cm": "Spasi_cm", "spasi": "Spasi_cm", "type": "Jenis", "station": "Stasiun",
         "spacing": "Spasi_cm", "spacing_cm": "Spasi_cm", "spasi cm": "Spasi_cm",
         "spasi (cm)": "Spasi_cm", "spacing (cm)": "Spasi_cm"}

# Nama kolom di layar & file ekspor (tanpa garis bawah)
TAMPIL = {"Spasi_cm": "Spasi cm"}


def untuk_tampil(df):
    """Mengganti nama kolom internal menjadi nama yang enak dibaca."""
    return df.rename(columns=TAMPIL)



# ===== TAHAP 1: INPUT DATA =====
# Konversi strike <-> dip direction, pembacaan file CSV/Excel, dan
# pembuatan data sintetik (sengaja "kotor" agar tahap cleaning bekerja).
def strike_ke_dipdir(strike, aturan):
    """Aturan tangan kiri: dip direction = strike - 90; tangan kanan: + 90."""
    return (np.asarray(strike, float) + (90 if aturan == KANAN else -90)) % 360


def dipdir_ke_strike(dd, aturan):
    """Kebalikan dari strike_ke_dipdir (dipakai oleh data sintetik)."""
    return (np.asarray(dd, float) + (-90 if aturan == KANAN else 90)) % 360


def baca_file(path):
    """Membaca CSV atau Excel lalu menyeragamkan nama kolomnya."""
    if path.lower().endswith((".xlsx", ".xls")):
        df = pd.read_excel(path)
    else:
        df = pd.read_csv(path, sep=None, engine="python")
    df.columns = [ALIAS.get(str(c).strip().lower(), str(c).strip()) for c in df.columns]
    return df


def periksa_kolom(df, fmt):
    """Memastikan kolom wajib ada. Bila format yang dipilih tidak cocok
    dengan isi file, format diganti otomatis. Return (format, pesan_error, info)."""
    kol = "Strike" if fmt == FORMAT_STRIKE else "DipDir"
    lain = "DipDir" if kol == "Strike" else "Strike"
    info = ""
    if kol not in df.columns and lain in df.columns:
        fmt = FORMAT_STRIKE if lain == "Strike" else FORMAT_DD
        kol, info = lain, f"Format input otomatis diganti ke '{fmt}' sesuai isi file."
    kurang = [k for k in (kol, "Dip") if k not in df.columns]
    if kurang:
        return fmt, (f"Kolom wajib tidak ditemukan: {', '.join(kurang)}.\n\n"
                     f"Kolom di data Anda: {', '.join(map(str, df.columns))}"), info
    return fmt, None, info


def buat_data_sintetik(n=120, seed=42, fmt=FORMAT_STRIKE, aturan=KIRI):
    """Data pengukuran bidang (kekar, perlapisan, sesar) di 3 stasiun."""
    rng = np.random.default_rng(seed)
    himpunan = [  # (jenis, dipdir rata2, sd, dip rata2, sd, proporsi)
        ("Perlapisan", 290, 10, 28, 5, 0.35),   # miring ke dalam lereng
        ("Kekar", 200, 10, 85, 4, 0.20),        # curam, oblik terhadap lereng
        ("Kekar", 305, 8, 78, 4, 0.20),         # curam, berlawanan lereng (toppling)
        ("Kekar", 125, 8, 45, 5, 0.15),         # searah lereng (planar)
        ("Sesar", 40, 10, 80, 5, 0.10),
    ]
    pilih = rng.choice(len(himpunan), size=n, p=[h[5] for h in himpunan])
    baris = []
    for i, k in enumerate(pilih):
        jenis, dd, sdd, dp, sdp, _ = himpunan[k]
        dip = float(np.clip(rng.normal(dp, sdp), 5, 89))
        baris.append({"ID": f"D{i+1:03d}",
                      "Stasiun": str(rng.choice(["ST-1", "ST-2", "ST-3"])),
                      "Jenis": jenis, "DipDir": rng.normal(dd, sdd) % 360,
                      "Dip": dip, "Spasi_cm": max(2.0, rng.normal(60 - 0.5 * dip, 8))})
    df = pd.DataFrame(baris)
    kol_arah = "DipDir"
    if fmt == FORMAT_STRIKE:                       # ubah ke Strike sesuai aturan
        df["Strike"] = dipdir_ke_strike(df["DipDir"], aturan)
        df = df.drop(columns="DipDir")
        kol_arah = "Strike"
    df = df[["ID", "Stasiun", "Jenis", kol_arah, "Dip", "Spasi_cm"]].round(1)
    df = df.astype({kol_arah: object, "Dip": object, "Spasi_cm": object})

    kotor = rng.choice(n, size=int(n * 0.15), replace=False)   # sisipkan kotoran
    for m, r in enumerate(kotor):
        if m % 5 == 0:
            df.loc[r, "Dip"] = np.nan
        elif m % 5 == 1:
            df.loc[r, kol_arah] = float(rng.choice([400, -15, 361]))
        elif m % 5 == 2:
            df.loc[r, "Dip"] = float(rng.choice([95, 120, -5]))
        elif m % 5 == 3:
            df.loc[r, "Jenis"] = str(rng.choice(["kekar ", "KEKAR", "perlapisan", "Sesar "]))
        else:
            df.loc[r, kol_arah] = str(df.loc[r, kol_arah]).replace(".", ",")
    return pd.concat([df, df.sample(3, random_state=seed)], ignore_index=True)


# ===== TAHAP 2: CLEANING DATA =====
# Merapikan teks, mengubah angka, membuang duplikat/kosong/di luar rentang,
# lalu (bila format Strike) mengonversi ke dip direction. Semua langkah dicatat.
def bersihkan_data(df_mentah, fmt, aturan):
    d = df_mentah.copy()
    kol_arah = "Strike" if fmt == FORMAT_STRIKE else "DipDir"
    log = [("Data mentah", 0, len(d))]

    def catat(langkah, sebelum):
        log.append((langkah, sebelum - len(d), len(d)))

    if "ID" not in d.columns:
        d.insert(0, "ID", [f"D{i+1:03d}" for i in range(len(d))])
    if "Stasiun" not in d.columns:
        d["Stasiun"] = "-"
    if "Jenis" not in d.columns:
        d["Jenis"] = "Tidak Diketahui"
    if "Spasi_cm" not in d.columns:
        d["Spasi_cm"] = np.nan
    d["Stasiun"] = d["Stasiun"].astype(str).str.strip()
    d["Jenis"] = d["Jenis"].astype(str).str.strip().str.title()
    d["Jenis"] = d["Jenis"].replace({"Nan": "Tidak Diketahui", "None": "Tidak Diketahui",
                                     "": "Tidak Diketahui"})
    for kol in [kol_arah, "Dip", "Spasi_cm"]:      # koma desimal -> titik
        d[kol] = pd.to_numeric(
            d[kol].astype(str).str.replace(",", ".", regex=False), errors="coerce")

    n = len(d); d = d.drop_duplicates(); catat("Hapus duplikat", n)
    n = len(d); d = d.dropna(subset=[kol_arah, "Dip"]); catat("Hapus data kosong", n)
    d.loc[d[kol_arah] == 360, kol_arah] = 0
    n = len(d)
    d = d[d[kol_arah].between(0, 360, inclusive="left") & d["Dip"].between(0, 90)]
    catat("Hapus nilai di luar rentang", n)
    d.loc[d["Spasi_cm"] <= 0, "Spasi_cm"] = np.nan

    d = d.copy()
    if kol_arah == "Strike":                       # konversi sesuai aturan tangan
        d["DipDir"] = strike_ke_dipdir(d["Strike"], aturan).round(1)
    urut = ["ID", "Stasiun", "Jenis"] + (["Strike"] if kol_arah == "Strike" else []) \
        + ["DipDir", "Dip", "Spasi_cm"]
    return d[urut].reset_index(drop=True), pd.DataFrame(
        log, columns=["Langkah", "Baris dibuang", "Baris tersisa"])


# ===== TAHAP 3: STATISTIK =====
# Orientasi adalah data melingkar, jadi rata-ratanya memakai penjumlahan
# vektor. k = konsentrasi Fisher (makin besar makin mengumpul).
def normal_atas(dd, dip):
    """Vektor normal bidang (E, N, Up) dari dip direction & dip."""
    dd, dip = np.radians(np.asarray(dd, float)), np.radians(np.asarray(dip, float))
    return np.column_stack([np.sin(dip) * np.sin(dd), np.sin(dip) * np.cos(dd), np.cos(dip)])


def statistik_orientasi(dd, dip):
    n = normal_atas(dd, dip)
    jml = len(n)
    s = n.sum(axis=0)
    R = np.linalg.norm(s)
    rata_dip = np.degrees(np.arccos(np.clip(s[2] / R, -1, 1)))
    rata_dd = np.degrees(np.arctan2(s[0], s[1])) % 360
    k = (jml - 1) / (jml - R) if jml > 1 and (jml - R) > 1e-9 else np.inf
    return rata_dd, rata_dip, k


def tabel_statistik(d):
    """Statistik dalam bentuk tabel: deskriptif, orientasi rata-rata per jenis, korelasi."""
    desk = d[["DipDir", "Dip", "Spasi_cm"]].describe().T.round(2).reset_index()
    desk = desk.rename(columns={"index": "Variable"})
    desk["count"] = desk["count"].astype(int)
    desk["Variable"] = desk["Variable"].replace(TAMPIL)
    baris = []
    for jenis, g in d.groupby("Jenis"):
        mdd, mdp, k = statistik_orientasi(g["DipDir"].to_numpy(), g["Dip"].to_numpy())
        baris.append({"Type": jenis, "N": len(g), "Mean DipDir": round(mdd, 1),
                      "Mean Dip": round(mdp, 1), "Fisher k": round(k, 1) if np.isfinite(k) else np.nan})
    kor = d[["DipDir", "Dip", "Spasi_cm"]].corr().round(2)
    r = kor.loc["Dip", "Spasi_cm"]
    kor.index = [TAMPIL.get(x, x) for x in kor.index]
    kor.columns = [TAMPIL.get(x, x) for x in kor.columns]
    kor = kor.reset_index().rename(columns={"index": "Variable"})
    catatan = ""
    if np.isfinite(r):
        catatan = f"Korelasi Dip-Spasi r = {r:.2f}: " + (
            "makin curam bidang, makin rapat spasinya." if r < -0.3 else
            "makin curam bidang, makin renggang spasinya." if r > 0.3 else "hubungan keduanya lemah.")
    return desk, pd.DataFrame(baris), kor, catatan


# ===== TAHAP 4: ANALISIS KINEMATIK (planar, wedge, toppling) =====
def selisih_sudut(a, b):
    return (a - b + 180) % 360 - 180


def uji_kinematik(d, lereng_dd, lereng_dip, phi, batas):
    """Mengembalikan (status tiap bidang, tabel wedge kritis)."""
    dd, dip = d["DipDir"].to_numpy(), d["Dip"].to_numpy()
    # Planar: menghadap searah lereng, lebih landai dari lereng, lebih curam dari phi
    planar = ((np.abs(selisih_sudut(dd, lereng_dd)) <= batas)
              & (dip < lereng_dip) & (dip > phi))
    # Toppling (Goodman & Bray): curam, miring berlawanan arah lereng
    toppling = ((np.abs(selisih_sudut(dd, lereng_dd + 180)) <= batas)
                & ((90 - dip) <= (lereng_dip - phi)))

    # Wedge: garis perpotongan tiap pasangan bidang. Kritis bila muncul di
    # muka lereng dan plunge-nya di antara phi dan kemiringan semu lereng.
    n = normal_atas(dd, dip)
    i, j = np.triu_indices(len(n), k=1)
    garis = np.cross(n[i], n[j])
    panjang = np.linalg.norm(garis, axis=1)
    ok = panjang > 0.1                              # buang bidang hampir sejajar
    i, j, garis, panjang = i[ok], j[ok], garis[ok], panjang[ok]
    garis = garis / panjang[:, None]
    garis[garis[:, 2] > 0] *= -1                    # arahkan garis ke bawah
    arah = np.degrees(np.arctan2(garis[:, 0], garis[:, 1])) % 360
    plunge = np.degrees(np.arcsin(np.clip(-garis[:, 2], 0, 1)))
    cosa = np.cos(np.radians(arah - lereng_dd))
    semu = np.degrees(np.arctan(np.tan(np.radians(lereng_dip)) * cosa))
    kritis = (cosa > 0) & (plunge > phi) & (plunge < semu)

    # Bidang ditandai "Wedge" bila >= 30% pasangannya membentuk baji kritis
    total = np.bincount(np.r_[i, j], minlength=len(d))
    krit = np.bincount(np.r_[i[kritis], j[kritis]], minlength=len(d))
    terlibat = (total > 0) & (krit >= 0.3 * np.maximum(total, 1))

    status = []
    for a, b, c in zip(planar, toppling, terlibat):
        s = [nama for nama, f in (("Planar", a), ("Toppling", b), ("Wedge", c)) if f]
        status.append("+".join(s) if s else "Aman")
    ids = d["ID"].to_numpy()
    wedge = pd.DataFrame({"Bidang_1": ids[i][kritis], "Bidang_2": ids[j][kritis],
                          "Arah_perpotongan": arah[kritis].round(1),
                          "Plunge": plunge[kritis].round(1)})
    return status, wedge


def kurva_sensitivitas(d, lereng_dd, phi, batas):
    """Persentase bidang kritis untuk sudut lereng 30-85 derajat."""
    sudut = np.arange(30, 90, 5)
    persen = [100 * np.mean(np.array(uji_kinematik(d, lereng_dd, s, phi, batas)[0]) != "Aman")
              for s in sudut]
    return sudut, np.array(persen)


# ===== TAHAP 5: VISUALISASI =====
# Proyeksi stereonet belahan bawah: Schmidt (sama-luas) atau Wulff (sama-sudut).
def proyeksi(v, mode="Schmidt"):
    v = np.atleast_2d(v).astype(float)
    v = np.where(v[:, [2]] > 1e-9, -v, v)          # ambang kecil agar titik di tepi tidak terbalik
    v[:, 2] = np.minimum(v[:, 2], 0)
    pembagi = np.sqrt(1 - v[:, 2]) if mode == "Schmidt" else (1 - v[:, 2])
    return v[:, 0] / pembagi, v[:, 1] / pembagi


def kutub(dd, dip):
    return -normal_atas(dd, dip)


def vektor_bidang(dd, dip, n=90):
    """Vektor-vektor (E, N, Up) yang membentuk great circle sebuah bidang."""
    d, p = np.radians(dd), np.radians(dip)
    jurus = np.array([-np.cos(d), np.sin(d), 0])
    miring = np.array([np.sin(d) * np.cos(p), np.cos(d) * np.cos(p), -np.sin(p)])
    t = np.linspace(0, np.pi, n)[:, None]
    return np.cos(t) * jurus + np.sin(t) * miring


def lingkaran_besar(dd, dip, mode, n=90):
    """Titik-titik great circle sebuah bidang pada stereonet."""
    return proyeksi(vektor_bidang(dd, dip, n), mode)


@lru_cache(maxsize=8)
def jaring_xy(mode, langkah, tutup=10):
    """Jaring meridional: bidang strike N-S (dip tiap `langkah` derajat) dan
    lingkaran kecil terhadap sumbu N-S. Garis dipotong sejauh `tutup` derajat
    dari titik N dan S, sehingga ada tutup kosong seperti pada kertas stereonet."""
    garis = []
    for dip in np.arange(langkah, 90, langkah):          # bidang menghadap timur & barat
        for dd in (90, 270):
            garis.append(vektor_bidang(dd, dip))
    fi = np.linspace(np.pi, 2 * np.pi, 90)
    for alfa in np.radians(np.arange(langkah, 180, langkah)):   # lingkaran kecil
        garis.append(np.column_stack([np.sin(alfa) * np.cos(fi), np.cos(alfa) * np.ones_like(fi),
                                      np.sin(alfa) * np.sin(fi)]))
    xs, ys = [], []
    for v in garis:
        v = np.where(v[:, [2]] > 1e-9, -v, v).astype(float)
        v[np.abs(v[:, 1]) > np.cos(np.radians(tutup))] = np.nan
        x, y = proyeksi(v, mode)
        xs += [x, [np.nan]]
        ys += [y, [np.nan]]
    return np.concatenate(xs), np.concatenate(ys)


def gambar_jaring(ax, mode, halus, kasar):
    """Menggambar jaring stereonet: garis halus tiap 2 derajat, garis tebal tiap 10 derajat."""
    if halus:
        ax.plot(*jaring_xy(mode, 2), color="#c4c4c4", lw=0.4, zorder=0.2)
    if kasar:
        ax.plot(*jaring_xy(mode, 10), color="#808080", lw=0.7, zorder=0.3)


def warna_status(s):
    return WARNA[s.split("+")[0]]


def gambar_stereonet(fig, hasil, wedge_k, lereng_dd, lereng_dip, phi, bidang, mode, opsi=None):
    """Menggambar stereonet lengkap ke dalam objek Figure.
    `opsi` = dict centang tampilan: legenda, zona, gesek, lereng, wedge."""
    opsi = {**dict.fromkeys(("legenda", "zona", "gesek", "lereng", "wedge", "jaring",
                             "jaring_halus", "jaring_kasar"), True), **(opsi or {})}
    fig.clf()
    ax = fig.add_subplot(111)
    if opsi["jaring"]:
        gambar_jaring(ax, mode, opsi["jaring_halus"], opsi["jaring_kasar"])

    # zona kritis (daylight envelope): plunge antara phi dan kemiringan semu
    g = np.linspace(-1, 1, 400)
    X, Y = np.meshgrid(g, g)
    r = np.sqrt(X ** 2 + Y ** 2)
    theta = 2 * np.arcsin(np.clip(r / np.sqrt(2), 0, 1)) if mode == "Schmidt" else 2 * np.arctan(r)
    plunge = 90 - np.degrees(theta)
    cosa = np.cos(np.radians(np.degrees(np.arctan2(X, Y)) - lereng_dd))
    semu = np.degrees(np.arctan(np.tan(np.radians(lereng_dip)) * cosa))
    zona = (r <= 1) & (cosa > 0) & (plunge > phi) & (plunge < semu)
    if opsi["zona"] and zona.any():
        ax.contourf(X, Y, zona.astype(float), levels=[0.5, 1.5], colors=["#f4b6b6"], alpha=0.6)

    t = np.linspace(0, 2 * np.pi, 400)              # lingkaran luar & garis bantu
    ax.plot(np.sin(t), np.cos(t), "k", lw=1.5)
    ax.plot([0, 0], [-1, 1], "k", lw=0.3)
    ax.plot([-1, 1], [0, 0], "k", lw=0.3)
    for teks, (x, y) in {"N": (0, 1.06), "E": (1.06, 0), "S": (0, -1.1), "W": (-1.1, 0)}.items():
        ax.text(x, y, teks, ha="center", va="center", fontweight="bold")
    for a in np.radians(np.arange(0, 360, 10)):         # skala di tepi lingkaran
        ax.plot([0.975 * np.sin(a), np.sin(a)], [0.975 * np.cos(a), np.cos(a)], "k", lw=0.8)

    p = np.radians(phi)                              # lingkaran gesek & bidang lereng
    vg = np.column_stack([np.cos(p) * np.sin(t), np.cos(p) * np.cos(t),
                          -np.sin(p) * np.ones_like(t)])
    if opsi["gesek"]:
        ax.plot(*proyeksi(vg, mode), color="#1f77b4", ls=":", lw=1.8)
    if opsi["lereng"]:
        ax.plot(*lingkaran_besar(lereng_dd, lereng_dip, mode), "k--", lw=2)

    if bidang.startswith("Bidang") and len(hasil) <= 150:     # great circle
        for b in hasil.itertuples():
            ax.plot(*lingkaran_besar(b.DipDir, b.Dip, mode), color=warna_status(b.Status),
                    lw=0.8, alpha=0.7)
    else:                                                      # kutub (pole)
        x, y = proyeksi(kutub(hasil["DipDir"].to_numpy(), hasil["Dip"].to_numpy()), mode)
        ax.scatter(x, y, c=[warna_status(s) for s in hasil["Status"]], s=30,
                   edgecolors="k", linewidths=0.4, zorder=3)

    if opsi["wedge"] and len(wedge_k):                         # titik wedge kritis
        w = wedge_k.head(400)
        a, pl = np.radians(w["Arah_perpotongan"]), np.radians(w["Plunge"])
        vw = np.column_stack([np.cos(pl) * np.sin(a), np.cos(pl) * np.cos(a), -np.sin(pl)])
        ax.scatter(*proyeksi(vw, mode), marker="^", c=WARNA["Wedge"], s=22,
                   edgecolors="k", linewidths=0.3, zorder=4)

    handles = [Patch(color="#f4b6b6", label="Zona kritis"),
               Line2D([], [], color="k", ls="--", label=f"Bidang lereng ({lereng_dd:.0f}°/{lereng_dip:.0f}°)"),
               Line2D([], [], color="#1f77b4", ls=":", label=f"Lingkaran gesek (φ={phi:.0f}°)")]
    for nama, w_ in WARNA.items():
        handles.append(Line2D([], [], marker="o", color="w", markerfacecolor=w_,
                              markeredgecolor="k", markersize=8, label=nama))
    handles.append(Line2D([], [], marker="^", color="w", markerfacecolor=WARNA["Wedge"],
                          markeredgecolor="k", markersize=8, label="Perpotongan wedge kritis"))
    if opsi["legenda"]:
        ax.legend(handles=handles, loc="center left", bbox_to_anchor=(1.02, 0.5), frameon=False)
    ax.set_aspect("equal")
    ax.set_xlim(-1.15, 1.15)
    ax.set_ylim(-1.15, 1.15)
    ax.axis("off")
    nama_proj = "Sama-Luas (Schmidt)" if mode == "Schmidt" else "Sama-Sudut (Wulff)"
    ax.set_title(f"Stereonet {nama_proj} - belahan bawah")
    fig.tight_layout()


def gambar_statistik(fig, d):
    """Diagram mawar dip direction + histogram dip."""
    fig.clf()
    ax1 = fig.add_subplot(2, 1, 1, projection="polar")
    ax1.set_theta_zero_location("N")
    ax1.set_theta_direction(-1)
    h, e = np.histogram(d["DipDir"], bins=np.arange(0, 361, 15))
    ax1.bar(np.radians(e[:-1] + 7.5), h, width=np.radians(15), color="#4c72b0", edgecolor="k")
    ax1.set_title("Diagram mawar - Dip Direction", pad=12)
    ax2 = fig.add_subplot(2, 1, 2)
    ax2.hist(d["Dip"], bins=np.arange(0, 95, 5), color="#55a868", edgecolor="k")
    ax2.set_xlabel("Dip (°)")
    ax2.set_ylabel("Jumlah bidang")
    ax2.set_title("Histogram Dip")
    fig.tight_layout()


def gambar_sensitivitas(fig, sudut, persen, lereng_dip):
    fig.clf()
    ax = fig.add_subplot(111)
    ax.plot(sudut, persen, "o-", color="#d62728")
    ax.axhline(10, color="gray", ls="--", lw=1, label="Batas 10%")
    ax.axvline(lereng_dip, color="k", ls=":", lw=1.5, label="Sudut lereng saat ini")
    ax.set_xlabel("Sudut lereng (°)")
    ax.set_ylabel("Bidang kritis (%)")
    ax.set_title("Sensitivitas: sudut lereng vs potensi longsor")
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()


# ===== TAHAP 6: INTERPRETASI GEOLOGI =====
# Angka hasil analisis diterjemahkan menjadi kesimpulan & rekomendasi.
def interpretasi(hasil, wedge_k, lereng_dip, phi):
    n = len(hasil)
    kritis = int((hasil["Status"] != "Aman").sum())
    persen = 100 * kritis / n
    tingkat = "RENDAH" if persen < 10 else "SEDANG" if persen < 30 else "TINGGI"
    out = [f"TINGKAT POTENSI LONGSOR KINEMATIK: {tingkat}",
           f"{kritis} dari {n} bidang kritis ({persen:.0f}%).", ""]
    if lereng_dip <= phi:
        out.append("Sudut lereng tidak melebihi sudut gesek batuan, sehingga secara "
                   "kinematik lereng relatif stabil.")
        return out
    sub = hasil[hasil["Status"].str.contains("Planar")]
    if len(sub):
        out.append(f"[PLANAR] {len(sub)} bidang, dominan {sub['Jenis'].mode()[0]} "
                   f"(rata-rata dip {sub['Dip'].mean():.0f}°). Bidang menghadap searah lereng dan "
                   f"muncul di muka lereng sehingga dapat meluncur.\n   Saran: landaikan lereng "
                   f"mendekati dip bidang, pasang rock bolt tegak lurus bidang, buat drainase.\n")
    sub = hasil[hasil["Status"].str.contains("Toppling")]
    if len(sub):
        out.append(f"[TOPPLING] {len(sub)} bidang, dominan {sub['Jenis'].mode()[0]} "
                   f"(rata-rata dip {sub['Dip'].mean():.0f}°). Kolom batuan curam yang miring ke "
                   f"dalam lereng berpotensi menggulingkan diri.\n   Saran: kurangi tinggi lereng, "
                   f"buat bench, lakukan scaling pada blok yang lepas.\n")
    if len(wedge_k):
        out.append(f"[WEDGE] {len(wedge_k)} pasangan bidang membentuk baji kritis "
                   f"(rata-rata plunge perpotongan {wedge_k['Plunge'].mean():.0f}°).\n"
                   f"   Saran: identifikasi pasangan dominan, perkuat dengan rock bolt atau "
                   f"shotcrete pada zona baji.\n")
    if kritis == 0:
        out.append("Tidak ada bidang yang memenuhi kriteria planar, wedge, maupun toppling.")
    return out


# ===== TAHAP 7: SIMPAN & EKSPOR =====
# Ringkasan parameter + hasil untuk lembar Excel, dan penyimpanan sesi (JSON).
def buat_ringkasan(p, fmt, aturan, proj, lereng_dd, hasil, wedge_k):
    n_pl = int(hasil["Status"].str.contains("Planar").sum())
    n_tp = int(hasil["Status"].str.contains("Toppling").sum())
    baris = [("Format input", fmt), ("Aturan strike", aturan if fmt == FORMAT_STRIKE else "-"),
             ("Arah lereng (input)", p["arah"]), ("Dip direction lereng", round(lereng_dd, 1)),
             ("Sudut lereng", p["dip"]), ("Sudut gesek (phi)", p["phi"]),
             ("Batas lateral", p["batas"]), ("Proyeksi", proj),
             ("Total bidang", len(hasil)), ("Bidang planar", n_pl), ("Bidang toppling", n_tp),
             ("Pasangan wedge kritis", len(wedge_k)),
             ("Bidang kritis (%)", round(100 * (hasil["Status"] != "Aman").mean(), 1))]
    return pd.DataFrame(baris, columns=["Parameter", "Value"]).astype({"Value": str})


WARNA_XLSX = {"Aman": "C6EFCE", "Planar": "F8CBAD", "Toppling": "FFE0B2", "Wedge": "D9C8F0"}


def tulis_excel_tabel(path, lembar, kolom_status="Status"):
    """Menyimpan beberapa DataFrame ke satu file Excel sebagai tabel Excel sungguhan:
    header berwarna + filter, baris selang-seling, lebar kolom otomatis, baris judul
    dibekukan, dan kolom Status diberi warna."""
    from openpyxl.worksheet.table import Table, TableStyleInfo
    from openpyxl.styles import PatternFill
    from openpyxl.utils import get_column_letter
    with pd.ExcelWriter(path, engine="openpyxl") as w:
        for nama, df in lembar.items():
            df = untuk_tampil(df)
            df.to_excel(w, sheet_name=nama, index=False)
            ws = w.sheets[nama]
            for i, kol in enumerate(df.columns, start=1):
                lebar = max([len(str(kol))] + [len(str(x)) for x in df[kol].head(500)]) + 3
                ws.column_dimensions[get_column_letter(i)].width = min(lebar, 45)
            ws.freeze_panes = "A2"
            if len(df):
                tab = Table(displayName="T_" + re.sub(r"\W", "", nama),
                            ref=f"A1:{get_column_letter(len(df.columns))}{len(df) + 1}")
                tab.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
                ws.add_table(tab)
            if kolom_status in df.columns:
                j = list(df.columns).index(kolom_status) + 1
                for r in range(2, len(df) + 2):
                    sel = ws.cell(row=r, column=j)
                    warna = WARNA_XLSX.get(str(sel.value).split("+")[0])
                    if warna:
                        sel.fill = PatternFill("solid", fgColor=warna)


# ===== TAHAP 8: KOMPONEN ANTARMUKA =====
# Ikon, tooltip, tabel, pohon opsi bercentang kecil, dan tabel pengaturan
# nama|nilai. Gayanya mengikuti panel "Plot Options" & "Display Settings" di Dips.
def folder_ikon():
    """Folder 'ikon' di samping app.py (atau di dalam .exe hasil PyInstaller)."""
    dasar = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(dasar, "ikon")


def cari_file_ikon(nama):
    """Mencari file ikon berdasarkan nama (tanpa memperhatikan huruf besar/kecil)."""
    folder = folder_ikon()
    if not os.path.isdir(folder):
        return None
    for f in os.listdir(folder):
        stem, ext = os.path.splitext(f)
        if stem.lower() == nama and ext.lower() in (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".ico"):
            return os.path.join(folder, f)
    return None


_CACHE_IKON = {}


def muat_ikon(nama, ukuran=20):
    """Memuat ikon dan mengecilkannya ke `ukuran` px. Bila file tidak ada -> None
    (tombol lalu otomatis memakai teks)."""
    kunci = (nama, ukuran)
    if kunci not in _CACHE_IKON:
        hasil, path = None, cari_file_ikon(nama)
        if path:
            try:
                img = Image.open(path).convert("RGBA")
                skala = ukuran / max(img.size)
                hasil = ctk.CTkImage(light_image=img, dark_image=img,
                                     size=(max(1, round(img.width * skala)),
                                           max(1, round(img.height * skala))))
            except Exception:
                hasil = None
        _CACHE_IKON[kunci] = hasil
    return _CACHE_IKON[kunci]


class Tooltip:
    """Teks bantuan kecil saat kursor berada di atas tombol."""
    def __init__(self, widget, teks):
        self.widget, self.teks, self.tip = widget, teks, None
        widget.bind("<Enter>", self.tampil, add="+")
        widget.bind("<Leave>", self.sembunyi, add="+")
        widget.bind("<ButtonPress>", self.sembunyi, add="+")

    def tampil(self, _=None):
        x = self.widget.winfo_rootx() + 8
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry(f"+{x}+{y}")
        tk.Label(self.tip, text=self.teks, background="#ffffe0", relief="solid",
                 borderwidth=1, font=("Segoe UI", 9)).pack()

    def sembunyi(self, _=None):
        if self.tip:
            self.tip.destroy()
            self.tip = None


def buat_tabel(parent, scroll=True):
    """Treeview dengan scrollbar (opsional); mengembalikan (frame, tree)."""
    frame = ctk.CTkFrame(parent, fg_color="transparent")
    tree = ttk.Treeview(frame, show="headings")
    ys = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    xs = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=ys.set, xscrollcommand=xs.set)
    frame.grid_rowconfigure(0, weight=1)
    frame.grid_columnconfigure(0, weight=1)
    tree.grid(row=0, column=0, sticky="nsew")
    ys.grid(row=0, column=1, sticky="ns")
    xs.grid(row=1, column=0, sticky="ew")
    if not scroll:
        ys.grid_remove()
        xs.grid_remove()
    for nama, warna in WARNA_BARIS.items():
        tree.tag_configure(nama, background=warna)
    return frame, tree


def isi_tabel(tree, df, maks=500, kolom_tag=None, lebar_min=70):
    """Mengisi Treeview dari DataFrame (maksimal `maks` baris).
    iid baris = index DataFrame, supaya baris terpilih bisa dihapus dari data."""
    tree.delete(*tree.get_children())
    df = untuk_tampil(df)
    tree["columns"] = list(df.columns)
    for k in df.columns:
        tree.heading(k, text=k)
        tree.column(k, width=max(lebar_min, 12 * len(str(k))), anchor="center", stretch=True)
    idx = list(df.columns).index(kolom_tag) if kolom_tag in df.columns else None
    for nomor, baris in zip(df.index[:maks], df.head(maks).itertuples(index=False)):
        nilai = ["" if (isinstance(v, float) and np.isnan(v)) else v for v in baris]
        tag = str(nilai[idx]).split("+")[0] if idx is not None else ""
        tree.insert("", "end", iid=str(nomor), values=nilai, tags=(tag,))


def set_teks(kotak, teks):
    kotak.configure(state="normal")
    kotak.delete("1.0", "end")
    kotak.insert("1.0", teks)
    kotak.configure(state="disabled")


def buat_gambar_centang(jenis, aktif, u=14):
    """Gambar centang kecil: kotak kosong, atau kotak biru terisi dengan tanda centang putih.
    Jenis 'radio' = lingkaran. Digambar 6x lebih besar lalu dikecilkan agar halus."""
    k = 6
    s_ = u * k
    im = Image.new("RGBA", (s_, s_), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    biru, abu = (28, 120, 210, 255), (140, 148, 160, 255)
    kotak = (k, k, s_ - k, s_ - k)
    if jenis == "cek":
        d.rounded_rectangle(kotak, radius=2 * k, fill=biru if aktif else (255, 255, 255, 255),
                            outline=biru if aktif else abu, width=k // 2 + 1)
        if aktif:
            titik = [(0.27 * s_, 0.53 * s_), (0.43 * s_, 0.69 * s_), (0.74 * s_, 0.33 * s_)]
            d.line(titik, fill=(255, 255, 255, 255), width=int(1.7 * k), joint="curve")
    else:
        d.ellipse(kotak, fill=biru if aktif else (255, 255, 255, 255),
                  outline=biru if aktif else abu, width=k // 2 + 1)
        if aktif:
            d.ellipse((0.36 * s_, 0.36 * s_, 0.64 * s_, 0.64 * s_), fill=(255, 255, 255, 255))
    return ImageTk.PhotoImage(im.resize((u, u), Image.LANCZOS))


class PohonOpsi(ttk.Frame):
    """Pohon opsi dengan centang/radio kecil (seperti 'Plot Options' di Dips)."""
    def __init__(self, master, saat_berubah):
        super().__init__(master)
        self.saat_berubah = saat_berubah            # dipanggil dengan kunci opsi
        self.tree = ttk.Treeview(self, show="tree", selectmode="none", style="Opsi.Treeview")
        sb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.item = {}                               # iid -> info opsi
        self.gbr = {(j, a): buat_gambar_centang(j, a) for j in ("cek", "radio") for a in (False, True)}
        self.tree.bind("<ButtonRelease-1>", self.klik)

    def tambah(self, induk, kunci, label, tipe="cek", var=None, nilai=None, buka=True):
        iid = self.tree.insert(induk, "end", text=label, open=buka)
        self.item[iid] = {"kunci": kunci, "label": label, "tipe": tipe, "var": var, "nilai": nilai}
        self.tulis(iid)
        return iid

    def tulis(self, iid):
        it = self.item[iid]
        if it["tipe"] == "cek":
            self.tree.item(iid, text=" " + it["label"], image=self.gbr[("cek", bool(it["var"].get()))])
        elif it["tipe"] == "radio":
            self.tree.item(iid, text=" " + it["label"],
                           image=self.gbr[("radio", it["var"].get() == it["nilai"])])
        else:
            self.tree.item(iid, text=it["label"], image="")

    def segarkan(self):
        for iid in self.item:
            self.tulis(iid)

    def hapus_anak(self, induk):
        def hapus(iid):
            for c in self.tree.get_children(iid):
                hapus(c)
                self.item.pop(c, None)
        hapus(induk)
        self.tree.delete(*self.tree.get_children(induk))

    def klik(self, e):
        if "indicator" in self.tree.identify_element(e.x, e.y):
            return                                   # klik panah buka/tutup
        iid = self.tree.identify_row(e.y)
        it = self.item.get(iid)
        if it is None:
            return
        if it["tipe"] == "judul":
            self.tree.item(iid, open=not self.tree.item(iid, "open"))
            return
        if it["tipe"] == "cek":
            it["var"].set(not it["var"].get())
        else:
            it["var"].set(it["nilai"])
        self.segarkan()
        self.saat_berubah(it["kunci"])


class GridPengaturan(ttk.Frame):
    """Tabel 'nama | nilai' yang nilainya bisa diedit langsung (seperti 'Display Settings')."""
    def __init__(self, master, saat_berubah, tinggi=10):
        super().__init__(master)
        self.saat_berubah = saat_berubah
        self.tree = ttk.Treeview(self, columns=("nilai",), show="tree", selectmode="none",
                                 height=tinggi, style="Opsi.Treeview")
        self.tree.column("#0", width=152, stretch=False)
        self.tree.column("nilai", width=100, anchor="w")
        self.tree.tag_configure("bagian", background="#e3e8ef", font=("Segoe UI", 9, "bold"))
        self.tree.tag_configure("mati", foreground="#a0a0a0")
        self.tree.pack(fill="both", expand=True)
        self.baris, self.editor = {}, None
        self.tree.bind("<ButtonRelease-1>", self.klik)

    def tambah_bagian(self, teks):
        return self.tree.insert("", "end", text=teks, open=True, tags=("bagian",))

    def tambah_baris(self, induk, kunci, label, var, jenis, pilihan=None):
        iid = self.tree.insert(induk, "end", text=label, values=(var.get(),))
        self.baris[iid] = {"kunci": kunci, "label": label, "var": var, "jenis": jenis,
                           "pilihan": pilihan or [], "aktif": True}

    def _iid(self, kunci):
        return next(i for i, b in self.baris.items() if b["kunci"] == kunci)

    def ubah_label(self, kunci, teks):
        iid = self._iid(kunci)
        self.baris[iid]["label"] = teks
        self.tree.item(iid, text=teks)

    def set_aktif(self, kunci, aktif):
        iid = self._iid(kunci)
        self.baris[iid]["aktif"] = aktif
        self.tree.item(iid, tags=() if aktif else ("mati",))

    def segarkan(self):
        for iid, b in self.baris.items():
            self.tree.set(iid, "nilai", b["var"].get())

    def tutup_editor(self):
        if self.editor is not None:
            ed, self.editor = self.editor, None
            ed.destroy()

    def klik(self, e):
        self.tutup_editor()
        iid = self.tree.identify_row(e.y)
        if not iid:
            return
        b = self.baris.get(iid)
        if b is None:                                # judul bagian: buka/tutup
            self.tree.item(iid, open=not self.tree.item(iid, "open"))
            return
        if not b["aktif"] or self.tree.identify_column(e.x) != "#1":
            return
        kotak = self.tree.bbox(iid, "nilai")
        if not kotak:
            return
        x, y, w, h = kotak
        if b["jenis"] == "pilih":
            ed = ttk.Combobox(self.tree, values=b["pilihan"], state="readonly", font=("Segoe UI", 9))
            ed.set(b["var"].get())
            ed.bind("<<ComboboxSelected>>", lambda ev, i=iid, w_=ed: self.simpan(i, w_.get()))
        else:
            ed = ttk.Entry(self.tree, font=("Segoe UI", 9))
            ed.insert(0, b["var"].get())
            ed.select_range(0, "end")
            ed.bind("<Return>", lambda ev, i=iid, w_=ed: self.simpan(i, w_.get()))
            ed.bind("<FocusOut>", lambda ev, i=iid, w_=ed: self.simpan(i, w_.get()))
            ed.bind("<Escape>", lambda ev: self.tutup_editor())
        ed.place(x=x, y=y, width=w, height=h)
        ed.focus_set()
        self.editor = ed

    def simpan(self, iid, nilai):
        if self.editor is None:
            return
        self.tutup_editor()
        b = self.baris[iid]
        if str(nilai) != str(b["var"].get()):
            b["var"].set(nilai)
            self.segarkan()
            self.saat_berubah(b["kunci"])


# ===== TAHAP 9: ANTARMUKA UTAMA (menu, toolbar, panel, tab) =====
class StereoSlopeApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAMA} - Analisis Kinematik Longsor Lereng Batuan")
        self.geometry("1320x800")
        self.minsize(1050, 680)
        self.configure(fg_color=LATAR)

        # --- keadaan aplikasi ---
        self.df_mentah = self.bersih = self.log = self.hasil = self.wedge = None
        self.d = self.p = self.lereng_dd = self.sudut = self.pct = None
        self.sumber, self.seed = "sintetik", 42        # sintetik | file | manual
        self.fmt_data, self.aturan_data = FORMAT_STRIKE, KIRI   # format data manual
        self.var_jenis, self.var_stasiun = {}, {}

        # --- variabel parameter & opsi tampilan ---
        self.v_format = tk.StringVar(value=FORMAT_STRIKE)
        self.v_aturan = tk.StringVar(value=KIRI)
        self.v_arah = tk.StringVar(value="210")      # strike lereng (tangan kiri -> DipDir 120)
        self.v_dip = tk.StringVar(value="60")
        self.v_phi = tk.StringVar(value="30")
        self.v_batas = tk.StringVar(value="20")
        self.v_proyeksi = tk.StringVar(value="Schmidt")
        self.v_bidang = tk.StringVar(value="Kutub (pole)")
        self.opsi = {k: tk.BooleanVar(value=True)
                     for k in ("legenda", "zona", "gesek", "lereng", "wedge",
                               "jaring", "jaring_halus", "jaring_kasar")}
        # --- variabel form input data lapangan ---
        self.f_jenis = tk.StringVar(value="Kekar")
        self.f_arah, self.f_dip, self.f_spasi = tk.StringVar(), tk.StringVar(), tk.StringVar()
        self.f_stasiun = tk.StringVar(value="ST-1")

        self.siapkan_gaya_tabel()
        self.bangun_menu()
        self.bangun_toolbar()
        self.bangun_statusbar()
        self.bangun_isi()
        self.pasang_logo_jendela()
        self.bind("<Control-o>", lambda e: self.buka_file())
        self.bind("<Control-s>", lambda e: self.simpan_sesi())
        self.bind("<F5>", lambda e: self.proses())
        self.protocol("WM_DELETE_WINDOW", self.keluar)
        self.perbarui_label_format()
        self.after(300, lambda: self.muat_sintetik(42))

    # ---------- gaya, menu, toolbar, status ----------
    def siapkan_gaya_tabel(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure("Treeview", background="white", fieldbackground="white", foreground="#222",
                    rowheight=24, borderwidth=0, font=("Segoe UI", 10))
        s.configure("Treeview.Heading", background=BIRU_TUA, foreground="white",
                    font=("Segoe UI", 10, "bold"), relief="flat")
        s.map("Treeview.Heading", background=[("active", "#2d5287")])
        s.map("Treeview", background=[("selected", "#cfe3ff")], foreground=[("selected", "#000")])
        # gaya rapat untuk panel opsi & pengaturan (centang kecil, baris 20 px)
        s.configure("Opsi.Treeview", background="white", fieldbackground="white", foreground="#222",
                    rowheight=20, borderwidth=0, font=("Segoe UI", 9), indent=14)
        s.map("Opsi.Treeview", background=[("selected", "white")], foreground=[("selected", "#222")])
        # tab rata kiri bergaya datar: tab aktif putih dengan garis biru di atasnya
        s.configure("Tab.TNotebook", background=LATAR, borderwidth=0, tabmargins=(0, 0, 0, 0))
        s.configure("Tab.TNotebook.Tab", background="#dde3ec", foreground="#4a5568", padding=(22, 8),
                    font=("Segoe UI", 10), borderwidth=0, focuscolor="#dde3ec")
        s.map("Tab.TNotebook.Tab", background=[("selected", "white"), ("active", "#eaf0f7")],
              foreground=[("selected", BIRU_TUA)], font=[("selected", ("Segoe UI", 10, "bold"))],
              lightcolor=[("selected", "#2d6cb5")], bordercolor=[("selected", "#2d6cb5")])

    def pasang_logo_jendela(self):
        """Logo kecil di pojok jendela (dari ikon/logo.png bila ada)."""
        path = cari_file_ikon("logo")
        if not path:
            return
        try:
            self._foto_logo = ImageTk.PhotoImage(Image.open(path).convert("RGBA").resize((64, 64)))
            self.after(400, lambda: self.iconphoto(False, self._foto_logo))
        except Exception:
            pass

    def bangun_menu(self):
        bar = tk.Menu(self)
        m = tk.Menu(bar, tearoff=0)
        m.add_command(label="Open File (CSV/Excel)...", accelerator="Ctrl+O", command=self.buka_file)
        m.add_command(label="Load Sample Data", command=self.muat_sintetik_baru)
        m.add_separator()
        m.add_command(label="Save Results to Excel...", command=self.simpan_excel)
        m.add_command(label="Save Results to CSV...", command=self.simpan_csv)
        m.add_separator()
        m.add_command(label="Save Session...", accelerator="Ctrl+S", command=self.simpan_sesi)
        m.add_command(label="Load Session...", command=self.muat_sesi)
        m.add_separator()
        g = tk.Menu(m, tearoff=0)
        for nama, kunci in (("Stereonet", "stereonet"), ("Statistics", "statistik"),
                            ("Sensitivity", "sensitivitas")):
            g.add_command(label=nama + " (PNG/JPG)...", command=lambda k=kunci: self.ekspor_gambar(k))
        m.add_cascade(label="Export Image", menu=g)
        m.add_separator()
        m.add_command(label="Exit", command=self.keluar)
        bar.add_cascade(label="File", menu=m)

        a = tk.Menu(bar, tearoff=0)
        a.add_command(label="Run Analysis", accelerator="F5", command=self.proses)
        a.add_command(label="Reset", command=self.reset)
        bar.add_cascade(label="Analysis", menu=a)

        t = tk.Menu(bar, tearoff=0)
        for nama in ("Schmidt", "Wulff"):
            t.add_radiobutton(label=f"{nama} projection", variable=self.v_proyeksi, value=nama,
                              command=self.ganti_tampilan)
        t.add_separator()
        for nama in ("Kutub (pole)", "Bidang (great circle)"):
            t.add_radiobutton(label=nama, variable=self.v_bidang, value=nama,
                              command=self.ganti_tampilan)
        bar.add_cascade(label="View", menu=t)

        b = tk.Menu(bar, tearoff=0)
        b.add_command(label="Quick Guide", command=self.bantuan)
        b.add_command(label="About", command=self.tentang)
        bar.add_cascade(label="Help", menu=b)
        self.configure(menu=bar)

        self.menu_gambar = tk.Menu(self, tearoff=0)
        for nama, kunci in (("Stereonet", "stereonet"), ("Statistics", "statistik"),
                            ("Sensitivity", "sensitivitas")):
            self.menu_gambar.add_command(label=nama, command=lambda k=kunci: self.ekspor_gambar(k))

    def bangun_toolbar(self):
        bar = ctk.CTkFrame(self, fg_color="#e9edf3", corner_radius=0, height=42)
        bar.pack(side="top", fill="x")
        logo = muat_ikon("logo", 28)
        if logo:
            ctk.CTkLabel(bar, image=logo, text="").pack(side="left", padx=(10, 8))
        # (teks cadangan, nama file ikon, perintah, tooltip)
        daftar = [("Open File", "buka", self.buka_file, "Upload a CSV or Excel file (Ctrl+O)"),
                  ("Sample Data", "sintetik", self.muat_sintetik_baru, "Generate sample data"), None,
                  ("Save Session", "simpan_sesi", self.simpan_sesi, "Save your work (Ctrl+S)"),
                  ("Load Session", "muat_sesi", self.muat_sesi, "Open a saved session"), None,
                  ("Export Excel", "excel", self.simpan_excel, "Save results as Excel"),
                  ("Export CSV", "csv", self.simpan_csv, "Save results as CSV"),
                  ("Export Image", "gambar", "menu", "Save a chart as JPG or PNG"), None,
                  ("Reset", "reset", self.reset, "Clear all data and results"),
                  ("Help", "bantuan", self.bantuan, "Quick guide")]
        for item in daftar:
            if item is None:
                ctk.CTkFrame(bar, width=1, height=24, fg_color="#b8c2d0").pack(side="left", padx=6, pady=9)
                continue
            teks, nama_ikon, perintah, tip = item
            ikon = muat_ikon(nama_ikon, 20)
            tombol = ctk.CTkButton(bar, text="" if ikon else teks, image=ikon,
                                   width=36 if ikon else 90, height=30, corner_radius=4,
                                   fg_color="#ffffff", text_color=BIRU_TUA, hover_color="#d6e0ee",
                                   border_width=1, border_color="#c3cddb", font=("Segoe UI", 12))
            if perintah == "menu":
                tombol.configure(command=lambda b=tombol: self.menu_gambar.tk_popup(
                    b.winfo_rootx(), b.winfo_rooty() + b.winfo_height()))
            else:
                tombol.configure(command=perintah)
            tombol.pack(side="left", padx=2, pady=6)
            Tooltip(tombol, tip)
        ikon = muat_ikon("proses", 20)
        proses = ctk.CTkButton(bar, text="" if ikon else "RUN  (F5)", image=ikon, compound="left", width=44 if ikon else 120,
                               height=30, corner_radius=4, fg_color="transparent", hover_color="#d6e0ee",
                               font=("Segoe UI", 12, "bold"), command=self.proses)
        proses.pack(side="right", padx=8, pady=6)
        Tooltip(proses, "Run analysis (F5)")

    def bangun_statusbar(self):
        bar = ctk.CTkFrame(self, fg_color="#dfe5ed", corner_radius=0, height=26)
        bar.pack(side="bottom", fill="x")
        self.lbl_status = ctk.CTkLabel(bar, text="Siap.", anchor="w", font=("Segoe UI", 11))
        self.lbl_status.pack(side="left", padx=10)
        self.lbl_info = ctk.CTkLabel(bar, text="", anchor="e", font=("Segoe UI", 11), text_color="#555")
        self.lbl_info.pack(side="right", padx=10)

    def status(self, teks):
        self.lbl_status.configure(text=teks)

    # ---------- isi utama: panel kiri (gaya Dips) + kartu + tab ----------
    def bangun_isi(self):
        isi = ctk.CTkFrame(self, fg_color="transparent")
        isi.pack(fill="both", expand=True, padx=8, pady=8)
        kiri = tk.Frame(isi, width=270, bg="white", highlightthickness=1, highlightbackground="#d5dbe3")
        kiri.pack(side="left", fill="y", padx=(0, 8))
        kiri.pack_propagate(False)
        kanan = ctk.CTkFrame(isi, fg_color="transparent")
        kanan.pack(side="left", fill="both", expand=True)

        def bar_judul(teks):
            tk.Label(kiri, text=teks, bg=BIRU_TUA, fg="white", font=("Segoe UI", 9, "bold"),
                     pady=3).pack(fill="x")

        # -- panel 1: Opsi Plot (pohon dengan centang kecil) --
        bar_judul("Plot Options")
        self.pohon = PohonOpsi(kiri, self.saat_opsi_berubah)
        self.pohon.pack(fill="both", expand=True)
        p = self.pohon
        grup = p.tambah("", "grup", "Tampilan bidang", "judul")
        for nama in ("Kutub (pole)", "Bidang (great circle)"):
            p.tambah(grup, "bidang", nama, "radio", var=self.v_bidang, nilai=nama)
        for kunci, label in (("legenda", "Legenda"), ("zona", "Zona kritis"),
                             ("gesek", "Lingkaran gesek"), ("lereng", "Bidang lereng"),
                             ("wedge", "Perpotongan wedge")):
            p.tambah("", kunci, label, "cek", var=self.opsi[kunci])
        jar = p.tambah("", "jaring", "Grid", "cek", var=self.opsi["jaring"])
        p.tambah(jar, "jaring_halus", "Fine (2°)", "cek", var=self.opsi["jaring_halus"])
        p.tambah(jar, "jaring_kasar", "Coarse (10°)", "cek", var=self.opsi["jaring_kasar"])
        self.node_jenis = p.tambah("", "grup", "Filter jenis bidang", "judul")
        self.node_stasiun = p.tambah("", "grup", "Filter stasiun", "judul")

        # -- panel 2: Pengaturan (tabel nama | nilai) --
        bar_judul("Settings")
        self.grid_set = GridPengaturan(kiri, self.saat_pengaturan_berubah, tinggi=10)
        self.grid_set.pack(fill="x")
        g = self.grid_set
        b1 = g.tambah_bagian("Data")
        g.tambah_baris(b1, "format", "Format input", self.v_format, "pilih", [FORMAT_STRIKE, FORMAT_DD])
        g.tambah_baris(b1, "aturan", "Aturan strike", self.v_aturan, "pilih", [KIRI, KANAN])
        b2 = g.tambah_bagian("Lereng")
        g.tambah_baris(b2, "arah", "Strike lereng (°)", self.v_arah, "angka")
        g.tambah_baris(b2, "dip", "Sudut lereng (°)", self.v_dip, "angka")
        g.tambah_baris(b2, "phi", "Sudut gesek φ (°)", self.v_phi, "angka")
        g.tambah_baris(b2, "batas", "Batas lateral ± (°)", self.v_batas, "angka")
        b3 = g.tambah_bagian("Stereonet")
        g.tambah_baris(b3, "proyeksi", "Proyeksi", self.v_proyeksi, "pilih", ["Schmidt", "Wulff"])
        ctk.CTkButton(kiri, text="RUN ANALYSIS", height=30, fg_color=HIJAU, hover_color="#0f7f54",
                      font=("Segoe UI", 12, "bold"), command=self.proses).pack(fill="x", padx=6, pady=6)

        # -- kartu hasil --
        kartu = ctk.CTkFrame(kanan, fg_color="transparent")
        kartu.pack(fill="x", pady=(0, 6))
        self.kartu = {}
        for i, (nama, warna) in enumerate([("TOTAL BIDANG", BIRU_TUA), ("PLANAR", WARNA["Planar"]),
                                           ("TOPPLING", WARNA["Toppling"]),
                                           ("WEDGE (pasangan)", WARNA["Wedge"]),
                                           ("BIDANG KRITIS", "#444444")]):
            kartu.grid_columnconfigure(i, weight=1)
            k = ctk.CTkFrame(kartu, fg_color="white", corner_radius=6, border_width=1,
                             border_color="#d5dbe3")
            k.grid(row=0, column=i, sticky="ew", padx=3)
            ctk.CTkLabel(k, text=nama, font=("Segoe UI", 10, "bold"), text_color=warna).pack(pady=(6, 0))
            self.kartu[nama] = ctk.CTkLabel(k, text="-", font=("Segoe UI", 20, "bold"))
            self.kartu[nama].pack(pady=(0, 6))

        # -- tab --
        self.tabs = ttk.Notebook(kanan, style="Tab.TNotebook")
        self.tabs.pack(fill="both", expand=True)
        nama_tab = ["Data", "Cleaning", "Statistics", "Stereonet", "Sensitivity", "Results"]
        self.halaman = {}
        for n in nama_tab:
            fr = ctk.CTkFrame(self.tabs, fg_color="white", corner_radius=0)
            self.tabs.add(fr, text=n)
            self.halaman[n] = fr
        t1, t2, t3, t4, t5, t6 = (self.halaman[n] for n in nama_tab)
        self.bangun_tab_data(t1)

        t2.grid_rowconfigure(1, weight=1)
        t2.grid_rowconfigure(3, weight=3)
        t2.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(t2, text="Log cleaning", font=("Segoe UI", 12, "bold"),
                     text_color=BIRU_TUA).grid(row=0, column=0, sticky="w")
        f, self.tabel_log = buat_tabel(t2)
        f.grid(row=1, column=0, sticky="nsew")
        ctk.CTkLabel(t2, text="Data bersih", font=("Segoe UI", 12, "bold"),
                     text_color=BIRU_TUA).grid(row=2, column=0, sticky="w", pady=(8, 0))
        f, self.tabel_bersih = buat_tabel(t2)
        f.grid(row=3, column=0, sticky="nsew")

        t3.grid_columnconfigure(0, weight=3, minsize=600)
        t3.grid_columnconfigure(1, weight=2, minsize=340)
        t3.grid_rowconfigure(0, weight=1)
        self.frame_stat = ctk.CTkScrollableFrame(t3, fg_color="white")
        self.frame_stat.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.tabel_stat = {}
        for kunci, judul in (("desk", "Descriptive statistics"),
                             ("orient", "Mean orientation per type (vector statistics)"),
                             ("kor", "Correlation (Pearson)")):
            ctk.CTkLabel(self.frame_stat, text=judul, font=("Segoe UI", 12, "bold"),
                         text_color=BIRU_TUA).pack(anchor="w", pady=(6, 2))
            f, tree = buat_tabel(self.frame_stat, scroll=False)
            f.pack(fill="x")
            self.tabel_stat[kunci] = tree
        self.lbl_kor = ctk.CTkLabel(self.frame_stat, text="", font=("Segoe UI", 11), justify="left",
                                    wraplength=520, anchor="w")
        self.lbl_kor.pack(anchor="w", pady=6)
        self.fig_stat, self.canvas_stat = self.buat_kanvas(t3, (4, 6), grid=(0, 1))

        self.fig_st, self.canvas_st = self.buat_kanvas(t4, (8, 6))

        t5.grid_rowconfigure(0, weight=1)
        t5.grid_columnconfigure(0, weight=1)
        self.fig_sen, self.canvas_sen = self.buat_kanvas(t5, (7, 4), grid=(0, 0))
        self.lbl_rek = ctk.CTkLabel(t5, text="", font=("Segoe UI", 13, "bold"))
        self.lbl_rek.grid(row=1, column=0, pady=6)

        t6.grid_columnconfigure(0, weight=1)
        t6.grid_rowconfigure(0, weight=2)
        t6.grid_rowconfigure(2, weight=3)
        self.kotak_int = ctk.CTkTextbox(t6, font=("Segoe UI", 12), wrap="word", state="disabled")
        self.kotak_int.grid(row=0, column=0, sticky="nsew")
        bar6 = ctk.CTkFrame(t6, fg_color="transparent")
        bar6.grid(row=1, column=0, sticky="ew", pady=(8, 2))
        ctk.CTkLabel(bar6, text="Plane status", font=("Segoe UI", 12, "bold"),
                     text_color=BIRU_TUA).pack(side="left")
        ikon = muat_ikon("unduh", 18)
        tombol = ctk.CTkButton(bar6, text="" if ikon else "Download Excel", image=ikon,
                               width=36 if ikon else 110, height=28, corner_radius=4,
                               fg_color="#ffffff", text_color=BIRU_TUA, hover_color="#d6e0ee",
                               border_width=1, border_color="#c3cddb", font=("Segoe UI", 11),
                               command=self.unduh_status)
        tombol.pack(side="right")
        Tooltip(tombol, "Download plane status as Excel")
        f, self.tabel_hasil = buat_tabel(t6)
        f.grid(row=2, column=0, sticky="nsew")

    def bangun_tab_data(self, t1):
        """Tab 1: form input data lapangan (tambah satu per satu) + tabel data mentah."""
        t1.grid_columnconfigure(0, weight=1)
        t1.grid_rowconfigure(2, weight=1)
        ctk.CTkLabel(t1, text="Field data entry", font=("Segoe UI", 12, "bold"),
                     text_color=BIRU_TUA).grid(row=0, column=0, sticky="w")
        form = tk.Frame(t1, bg="#eef1f5", padx=8, pady=6)
        form.grid(row=1, column=0, sticky="ew", pady=(2, 6))

        def label(kolom, teks):
            lbl = tk.Label(form, text=teks, bg="#eef1f5", font=("Segoe UI", 9))
            lbl.grid(row=0, column=kolom, sticky="w", padx=3)
            return lbl

        label(0, "Type")
        self.lbl_form_arah = label(1, "Strike (°)")
        label(2, "Dip (°)")
        label(3, "Station")
        label(4, "Spacing (cm, optional)")
        ttk.Combobox(form, textvariable=self.f_jenis, width=12,
                     values=["Kekar", "Perlapisan", "Sesar"]).grid(row=1, column=0, padx=3)
        self.ent_arah = ttk.Entry(form, textvariable=self.f_arah, width=9, justify="center")
        self.ent_arah.grid(row=1, column=1, padx=3)
        ent_dip = ttk.Entry(form, textvariable=self.f_dip, width=9, justify="center")
        ent_dip.grid(row=1, column=2, padx=3)
        ent_stasiun = ttk.Entry(form, textvariable=self.f_stasiun, width=9, justify="center")
        ent_stasiun.grid(row=1, column=3, padx=3)
        ent_spasi = ttk.Entry(form, textvariable=self.f_spasi, width=12, justify="center")
        ent_spasi.grid(row=1, column=4, padx=3)
        for e in (self.ent_arah, ent_dip, ent_stasiun, ent_spasi):
            e.bind("<Return>", lambda ev: self.tambah_data())
        for kol, (teks, nama_ikon, perintah, tip) in enumerate([
                ("Add", "tambah", self.tambah_data, "Add this measurement (Enter)"),
                ("Delete", "hapus", self.hapus_terpilih, "Delete the selected rows in the table"),
                ("Clear", "reset", self.reset, "Clear all data and results"),
                ("Download", "unduh", self.unduh_data, "Download data as Excel")], start=5):
            ikon = muat_ikon(nama_ikon, 18)
            tombol = ctk.CTkButton(form, text="" if ikon else teks, image=ikon,
                                   width=36 if ikon else 70, height=28, corner_radius=4,
                                   fg_color="#ffffff", text_color=BIRU_TUA, hover_color="#d6e0ee",
                                   border_width=1, border_color="#c3cddb", font=("Segoe UI", 11),
                                   command=perintah)
            tombol.grid(row=1, column=kol, padx=(8 if kol == 5 else 3, 3))
            Tooltip(tombol, tip)
        f, self.tabel_mentah = buat_tabel(t1)
        f.grid(row=2, column=0, sticky="nsew")

    def pilih_tab(self, nama):
        self.tabs.select(self.halaman[nama])

    def buat_kanvas(self, parent, ukuran, grid=None):
        fig = Figure(figsize=ukuran, dpi=100, facecolor="white")
        canvas = FigureCanvasTkAgg(fig, master=parent)
        w = canvas.get_tk_widget()
        if grid:
            w.grid(row=grid[0], column=grid[1], sticky="nsew")
        else:
            w.pack(fill="both", expand=True)
        return fig, canvas

    # ---------- panel: reaksi terhadap perubahan ----------
    def saat_opsi_berubah(self, kunci):
        if kunci == "filter":
            self.analisis()
        else:
            self.ganti_tampilan()

    def saat_pengaturan_berubah(self, kunci):
        if kunci in ("format", "aturan"):
            self.saat_format_berubah()
        elif kunci == "proyeksi":
            self.ganti_tampilan()
        else:
            self.analisis()                          # parameter lereng

    def segarkan_panel(self):
        self.pohon.segarkan()
        self.grid_set.segarkan()
        self.perbarui_label_format()

    def perbarui_label_format(self):
        strike = self.v_format.get() == FORMAT_STRIKE
        self.grid_set.ubah_label("arah", "Strike lereng (°)" if strike else "Dip dir. lereng (°)")
        self.grid_set.set_aktif("aturan", strike)
        self.lbl_form_arah.configure(text="Strike (°)" if strike else "Dip direction (°)")

    def saat_format_berubah(self, _=None):
        self.perbarui_label_format()
        if self.sumber == "sintetik":                # data sintetik ikut format baru
            self.muat_sintetik(self.seed)
        elif self.sumber == "manual" and self.df_mentah is not None and len(self.df_mentah):
            self.konversi_manual()
            self.proses()
        else:
            self.status("Format diubah. Tekan PROSES untuk menerapkan.")

    def konversi_manual(self):
        """Data yang diketik manual dikonversi agar arah fisiknya tetap sama
        saat format (Strike/DipDir) atau aturan tangan diganti."""
        df, fmt, aturan = self.df_mentah, self.v_format.get(), self.v_aturan.get()
        lama = "Strike" if self.fmt_data == FORMAT_STRIKE else "DipDir"
        if lama in df.columns:
            nilai = pd.to_numeric(df[lama], errors="coerce")
            dd = strike_ke_dipdir(nilai, self.aturan_data) if lama == "Strike" else nilai.to_numpy()
            baru = "Strike" if fmt == FORMAT_STRIKE else "DipDir"
            df = df.drop(columns=lama)
            df[baru] = (dipdir_ke_strike(dd, aturan) if baru == "Strike" else dd).round(1)
            kolom = ["ID", "Stasiun", "Jenis", baru, "Dip", "Spasi_cm"]
            self.df_mentah = df[[k for k in kolom if k in df.columns]]
        self.fmt_data, self.aturan_data = fmt, aturan

    def ambil_parameter(self):
        """Membaca & memvalidasi isian parameter. Return dict atau None."""
        try:
            p = {k: float(v.get().replace(",", ".")) for k, v in
                 (("arah", self.v_arah), ("dip", self.v_dip), ("phi", self.v_phi), ("batas", self.v_batas))}
        except ValueError:
            messagebox.showerror("Input tidak valid", "Parameter lereng harus berupa angka.")
            return None
        if not (0 <= p["arah"] <= 360):
            messagebox.showerror("Input tidak valid", "Arah lereng harus 0-360°.")
        elif not (0 < p["dip"] <= 90):
            messagebox.showerror("Input tidak valid", "Sudut lereng harus lebih dari 0 dan maksimal 90°.")
        elif not (0 < p["phi"] < 90):
            messagebox.showerror("Input tidak valid", "Sudut gesek harus di antara 0 dan 90°.")
        elif not (0 < p["batas"] <= 90):
            messagebox.showerror("Input tidak valid", "Batas lateral harus di antara 0 dan 90°.")
        else:
            return p
        return None

    # ---------- memuat data ----------
    def konfirmasi_ganti_data(self):
        """Bila ada data lapangan yang diketik manual, tanya dulu sebelum diganti."""
        if self.sumber == "manual" and self.df_mentah is not None and len(self.df_mentah):
            return messagebox.askyesno("Ganti data?", "Data yang sudah Anda masukkan akan diganti. Lanjut?")
        return True

    def muat_sintetik(self, seed):
        self.seed, self.sumber = int(seed), "sintetik"
        self.df_mentah = buat_data_sintetik(120, self.seed, self.v_format.get(), self.v_aturan.get())
        self.proses()

    def muat_sintetik_baru(self):
        if self.konfirmasi_ganti_data():
            self.muat_sintetik(int(np.random.randint(0, 9999)))

    def buka_file(self):
        if not self.konfirmasi_ganti_data():
            return
        path = filedialog.askopenfilename(title="Buka data", filetypes=[
            ("Data tabel", "*.csv *.xlsx *.xls"), ("Semua file", "*.*")])
        if not path:
            return
        try:
            df = baca_file(path)
        except Exception as e:
            messagebox.showerror("File tidak bisa dibaca", str(e))
            return
        _, pesan, _ = periksa_kolom(df, self.v_format.get())
        if pesan:                                    # data lama tetap dipertahankan
            messagebox.showerror("Kolom tidak lengkap", pesan)
            return
        self.df_mentah, self.sumber = df, "file"
        self.status(f"Membuka {path}")
        self.proses()

    # ---------- input data lapangan satu per satu ----------
    def id_berikutnya(self):
        df = self.df_mentah
        if df is None or "ID" not in df.columns or df.empty:
            return f"D{(0 if df is None else len(df)) + 1:03d}"
        angka = pd.to_numeric(df["ID"].astype(str).str.extract(r"(\d+)$")[0], errors="coerce")
        nomor = int(angka.max()) + 1 if angka.notna().any() else len(df) + 1
        return f"D{nomor:03d}"

    def tambah_data(self):
        """Menambah satu pengukuran dari form lalu langsung memperbarui hasil."""
        try:
            arah = float(self.f_arah.get().replace(",", "."))
            dip = float(self.f_dip.get().replace(",", "."))
            spasi_txt = self.f_spasi.get().strip().replace(",", ".")
            spasi = float(spasi_txt) if spasi_txt else np.nan
        except ValueError:
            messagebox.showerror("Input tidak valid", "Arah, dip, dan spasi harus berupa angka.")
            return
        if not (0 <= arah <= 360):
            messagebox.showerror("Input tidak valid", "Arah harus di antara 0 dan 360°.")
            return
        if not (0 <= dip <= 90):
            messagebox.showerror("Input tidak valid", "Dip harus di antara 0 dan 90°.")
            return
        fmt = self.v_format.get()
        if self.sumber == "sintetik":                # mulai data lapangan baru
            if not messagebox.askyesno("Mulai data baru?", "Data saat ini adalah data sintetik. "
                                       "Mulai data baru dari awal untuk data lapangan Anda?"):
                return
            self.df_mentah = None
        if self.df_mentah is None or self.df_mentah.empty:
            self.df_mentah, self.sumber = None, "manual"
            self.fmt_data, self.aturan_data = fmt, self.v_aturan.get()
        else:
            fmt_df, pesan, _ = periksa_kolom(self.df_mentah, fmt)
            if pesan or fmt_df != fmt:               # data yang ada memakai format lain
                self.v_format.set(fmt_df)
                self.segarkan_panel()
                messagebox.showinfo("Format disesuaikan", f"Data yang ada memakai format '{fmt_df}'. "
                                    "Masukkan ulang data baru dengan format tersebut.")
                return
        kol = "Strike" if fmt == FORMAT_STRIKE else "DipDir"
        baris = {"ID": self.id_berikutnya(), "Stasiun": self.f_stasiun.get().strip() or "-",
                 "Jenis": self.f_jenis.get().strip() or "Tidak Diketahui",
                 kol: arah, "Dip": dip, "Spasi_cm": spasi}
        baru = pd.DataFrame([baris])
        self.df_mentah = baru if self.df_mentah is None else pd.concat(
            [self.df_mentah, baru], ignore_index=True)
        self.f_arah.set("")
        self.f_dip.set("")
        self.f_spasi.set("")
        self.ent_arah.focus_set()
        self.proses()
        self.tabel_mentah.see(str(len(self.df_mentah) - 1))
        self.status(f"Data {baris['ID']} ditambahkan ({len(self.df_mentah)} data).")

    def hapus_terpilih(self):
        terpilih = self.tabel_mentah.selection()
        if self.df_mentah is None or not terpilih:
            messagebox.showinfo("Hapus data", "Pilih dulu baris di tabel yang ingin dihapus.")
            return
        self.df_mentah = self.df_mentah.drop(index=[int(i) for i in terpilih]).reset_index(drop=True)
        if self.df_mentah.empty:
            self.bersihkan_tampilan()
            self.status("Semua data terhapus.")
        else:
            self.proses()
            self.status(f"{len(terpilih)} data dihapus.")

    # ---------- proses: cleaning -> analisis ----------
    def proses(self):
        if self.df_mentah is None:
            messagebox.showinfo("Belum ada data", "Buka data, muat data sintetik, atau input data dulu.")
            return
        if self.df_mentah.empty:
            self.bersihkan_tampilan()
            return
        fmt, pesan, info = periksa_kolom(self.df_mentah, self.v_format.get())
        if pesan:
            messagebox.showerror("Kolom tidak lengkap", pesan)
            return
        if fmt != self.v_format.get():
            self.v_format.set(fmt)
            self.segarkan_panel()
        try:
            bersih, log = bersihkan_data(self.df_mentah, fmt, self.v_aturan.get())
        except Exception as e:
            messagebox.showerror("Cleaning gagal", str(e))
            return
        if bersih.empty:
            messagebox.showerror("Data kosong", "Semua baris terbuang saat cleaning. "
                                 "Periksa isi dan rentang data (arah 0-360, dip 0-90).")
            return
        self.bersih, self.log = bersih, log
        self.bangun_filter()
        isi_tabel(self.tabel_mentah, self.df_mentah.astype(str).replace("nan", ""))
        isi_tabel(self.tabel_log, log)
        isi_tabel(self.tabel_bersih, bersih)
        self.analisis()
        if info:
            self.status(info)

    def bangun_filter(self):
        """Membuat ulang daftar centang filter bila jenis/stasiun berubah."""
        for kamus, node, nilai in ((self.var_jenis, self.node_jenis, sorted(self.bersih["Jenis"].unique())),
                                   (self.var_stasiun, self.node_stasiun, sorted(self.bersih["Stasiun"].unique()))):
            if list(kamus.keys()) == list(nilai):
                continue
            self.pohon.hapus_anak(node)
            kamus.clear()
            for nama in nilai:
                kamus[nama] = tk.BooleanVar(value=True)
                self.pohon.tambah(node, "filter", nama, "cek", var=kamus[nama])

    def analisis(self):
        """Filter data, uji kinematik, lalu perbarui semua tampilan."""
        if self.bersih is None:
            return
        p = self.ambil_parameter()
        if p is None:
            return
        jenis = [k for k, v in self.var_jenis.items() if v.get()]
        stasiun = [k for k, v in self.var_stasiun.items() if v.get()]
        d = self.bersih[self.bersih["Jenis"].isin(jenis) & self.bersih["Stasiun"].isin(stasiun)]
        d = d.reset_index(drop=True)
        if d.empty:
            messagebox.showwarning("Tidak ada data", "Tidak ada data yang cocok dengan filter. "
                                   "Centang minimal satu jenis dan satu stasiun.")
            return
        fmt = self.v_format.get()
        lereng_dd = float(strike_ke_dipdir(p["arah"], self.v_aturan.get())) \
            if fmt == FORMAT_STRIKE else p["arah"] % 360
        status, wedge = uji_kinematik(d, lereng_dd, p["dip"], p["phi"], p["batas"])
        self.d, self.p, self.lereng_dd, self.wedge = d, p, lereng_dd, wedge
        self.hasil = d.assign(Status=status)

        n_pl = int(self.hasil["Status"].str.contains("Planar").sum())
        n_tp = int(self.hasil["Status"].str.contains("Toppling").sum())
        persen = 100 * (self.hasil["Status"] != "Aman").mean()
        for nama, nilai in (("TOTAL BIDANG", len(self.hasil)), ("PLANAR", n_pl), ("TOPPLING", n_tp),
                            ("WEDGE (pasangan)", len(wedge)), ("BIDANG KRITIS", f"{persen:.0f}%")):
            self.kartu[nama].configure(text=str(nilai))

        self.isi_statistik(d)
        gambar_statistik(self.fig_stat, d)
        self.canvas_stat.draw_idle()
        self.gambar_ulang_stereonet()
        self.sudut, self.pct = kurva_sensitivitas(d, lereng_dd, p["phi"], p["batas"])
        gambar_sensitivitas(self.fig_sen, self.sudut, self.pct, p["dip"])
        self.canvas_sen.draw_idle()
        rek = None
        for s_, p_ in zip(self.sudut, self.pct):
            if p_ <= 10:
                rek = int(s_)
            else:
                break
        self.lbl_rek.configure(
            text=(f"Sudut lereng maksimum dengan bidang kritis ≤ 10%: sekitar {rek}°" if rek else
                  "Pada semua sudut yang diuji, bidang kritis masih di atas 10%"),
            text_color=HIJAU if rek else WARNA["Planar"])
        set_teks(self.kotak_int, "\n".join(interpretasi(self.hasil, wedge, p["dip"], p["phi"])))
        isi_tabel(self.tabel_hasil, self.hasil, kolom_tag="Status")
        self.lbl_info.configure(text=f"{len(d)} bidang dianalisis | DipDir lereng {lereng_dd:.0f}° | "
                                     f"Lereng {p['dip']:.0f}° | φ {p['phi']:.0f}°")
        self.status("Selesai diproses.")

    def isi_statistik(self, d):
        """Mengisi tabel-tabel di tab Statistics."""
        desk, orient, kor, catatan = tabel_statistik(d)
        for kunci, df in (("desk", desk), ("orient", orient), ("kor", kor)):
            isi_tabel(self.tabel_stat[kunci], df, lebar_min=48)
            self.tabel_stat[kunci].configure(height=max(1, len(df)))
        self.lbl_kor.configure(text=catatan)

    def gambar_ulang_stereonet(self):
        gambar_stereonet(self.fig_st, self.hasil, self.wedge, self.lereng_dd, self.p["dip"],
                         self.p["phi"], self.v_bidang.get(), self.v_proyeksi.get(),
                         {k: v.get() for k, v in self.opsi.items()})
        self.canvas_st.draw_idle()

    def ganti_tampilan(self, _=None):
        self.pohon.segarkan()
        self.grid_set.segarkan()
        if self.hasil is not None:
            self.gambar_ulang_stereonet()

    # ---------- simpan & ekspor ----------
    def cek_hasil(self):
        if self.hasil is None:
            messagebox.showinfo("Belum ada hasil", "Proses data dulu sebelum menyimpan.")
            return False
        return True

    def simpan_csv(self):
        if not self.cek_hasil():
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")],
                                            initialfile="hasil_stereoslope.csv")
        if path:
            try:
                untuk_tampil(self.hasil).to_csv(path, index=False, encoding="utf-8-sig")
                self.status(f"Hasil disimpan: {path}")
            except Exception as e:
                messagebox.showerror("Gagal menyimpan", str(e))

    def simpan_excel(self):
        if not self.cek_hasil():
            return
        path = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel", "*.xlsx")],
                                            initialfile="hasil_stereoslope.xlsx")
        if not path:
            return
        try:
            ring = buat_ringkasan(self.p, self.v_format.get(), self.v_aturan.get(),
                                  self.v_proyeksi.get(), self.lereng_dd, self.hasil, self.wedge)
            tulis_excel_tabel(path, {"Summary": ring, "Clean Data": self.bersih,
                                     "Plane Status": self.hasil, "Critical Wedges": self.wedge,
                                     "Cleaning Log": self.log})
            self.status(f"Hasil disimpan: {path}")
        except Exception as e:
            messagebox.showerror("Gagal menyimpan", str(e))

    def unduh_data(self):
        """Mengunduh data lapangan (tanpa hasil analisis) sebagai Excel berbentuk tabel."""
        if self.df_mentah is None or self.df_mentah.empty:
            messagebox.showinfo("Belum ada data", "Belum ada data untuk diunduh.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel", "*.xlsx")],
                                            initialfile="field_data.xlsx")
        if path:
            try:
                tulis_excel_tabel(path, {"Data": self.df_mentah})
                self.status(f"Data diunduh: {path}")
            except Exception as e:
                messagebox.showerror("Gagal menyimpan", str(e))

    def unduh_status(self):
        """Mengunduh status tiap bidang (Aman/Planar/Toppling/Wedge) sebagai Excel berbentuk tabel."""
        if not self.cek_hasil():
            return
        path = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel", "*.xlsx")],
                                            initialfile="plane_status.xlsx")
        if path:
            try:
                tulis_excel_tabel(path, {"Plane Status": self.hasil})
                self.status(f"Status bidang diunduh: {path}")
            except Exception as e:
                messagebox.showerror("Gagal menyimpan", str(e))

    def ekspor_gambar(self, nama):
        if not self.cek_hasil():
            return
        fig = {"stereonet": self.fig_st, "statistik": self.fig_stat, "sensitivitas": self.fig_sen}[nama]
        path = filedialog.asksaveasfilename(
            defaultextension=".png", initialfile=f"{nama}.png",
            filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg *.jpeg")])
        if path:
            try:
                fig.savefig(path, dpi=300, facecolor="white", bbox_inches="tight")
                self.status(f"Gambar disimpan: {path}")
            except Exception as e:
                messagebox.showerror("Gagal menyimpan gambar", str(e))

    def simpan_sesi(self):
        if self.df_mentah is None:
            messagebox.showinfo("Belum ada data", "Belum ada data untuk disimpan.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".json", initialfile="sesi_stereoslope.json",
                                            filetypes=[("Sesi StereoSlope", "*.json")])
        if not path:
            return
        sesi = {"versi": 2, "format": self.v_format.get(), "aturan": self.v_aturan.get(),
                "arah": self.v_arah.get(), "dip": self.v_dip.get(), "phi": self.v_phi.get(),
                "batas": self.v_batas.get(), "proyeksi": self.v_proyeksi.get(),
                "bidang": self.v_bidang.get(), "sumber": self.sumber,
                "jenis_dipilih": [k for k, v in self.var_jenis.items() if v.get()],
                "stasiun_dipilih": [k for k, v in self.var_stasiun.items() if v.get()],
                "data": json.loads(self.df_mentah.to_json(orient="records"))}
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(sesi, f, ensure_ascii=False, indent=1)
            self.status(f"Sesi disimpan: {path}")
        except Exception as e:
            messagebox.showerror("Gagal menyimpan sesi", str(e))

    def muat_sesi(self):
        if not self.konfirmasi_ganti_data():
            return
        path = filedialog.askopenfilename(filetypes=[("Sesi StereoSlope", "*.json")])
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                s = json.load(f)
            df = pd.DataFrame(s["data"])
            for var, kunci in ((self.v_format, "format"), (self.v_aturan, "aturan"), (self.v_arah, "arah"),
                               (self.v_dip, "dip"), (self.v_phi, "phi"), (self.v_batas, "batas"),
                               (self.v_proyeksi, "proyeksi"), (self.v_bidang, "bidang")):
                var.set(s[kunci])
        except Exception as e:
            messagebox.showerror("Sesi tidak valid", f"File sesi tidak bisa dibaca:\n{e}")
            return
        self.df_mentah = df
        self.sumber = "manual" if s.get("sumber") == "manual" else "file"
        self.fmt_data, self.aturan_data = self.v_format.get(), self.v_aturan.get()
        self.segarkan_panel()
        self.proses()
        for kamus, kunci in ((self.var_jenis, "jenis_dipilih"), (self.var_stasiun, "stasiun_dipilih")):
            pilih = s.get(kunci) or list(kamus)
            for nama, v in kamus.items():
                v.set(nama in pilih)
        self.pohon.segarkan()
        self.analisis()
        self.status(f"Sesi dimuat: {path}")

    # ---------- reset, bantuan, tentang, keluar ----------
    def bersihkan_tampilan(self):
        """Mengosongkan semua hasil di layar (data mentah tidak diubah)."""
        self.bersih = self.log = self.hasil = self.wedge = self.d = self.p = None
        for tree in (self.tabel_mentah, self.tabel_log, self.tabel_bersih, self.tabel_hasil):
            tree.delete(*tree.get_children())
        for fig, canvas in ((self.fig_stat, self.canvas_stat), (self.fig_st, self.canvas_st),
                            (self.fig_sen, self.canvas_sen)):
            fig.clf()
            canvas.draw_idle()
        for k in self.kartu.values():
            k.configure(text="-")
        for tree in self.tabel_stat.values():
            tree.delete(*tree.get_children())
        self.lbl_kor.configure(text="")
        set_teks(self.kotak_int, "")
        for kamus, node in ((self.var_jenis, self.node_jenis), (self.var_stasiun, self.node_stasiun)):
            self.pohon.hapus_anak(node)
            kamus.clear()
        self.lbl_rek.configure(text="")
        self.lbl_info.configure(text="")

    def reset(self):
        if not messagebox.askyesno("Reset", "Hapus semua data dan hasil?"):
            return
        self.df_mentah, self.sumber = None, "manual"
        self.fmt_data, self.aturan_data = self.v_format.get(), self.v_aturan.get()
        self.bersihkan_tampilan()
        self.status("Data direset. Input data baru atau buka file.")

    def bantuan(self):
        messagebox.showinfo("Panduan singkat", (
            "1. Masukkan data: buka file CSV/Excel, pakai data sintetik, atau ketik satu per satu\n"
            "   di tab Data (isi Jenis, Strike/Dip, lalu Enter atau Tambah).\n"
            "   Kolom file: Strike (atau DipDir), Dip. Opsional: Jenis, ID, Stasiun, Spasi_cm.\n"
            "2. Atur format & aturan tangan kiri/kanan di panel Pengaturan.\n"
            "3. Isi parameter lereng, lalu tekan PROSES (F5) atau Enter di kolom nilai.\n"
            "4. Lihat hasil di tab Cleaning, Statistik, Stereonet, Sensitivitas, Hasil.\n"
            "5. Simpan hasil (Excel/CSV), sesi (JSON), atau gambar (JPG/PNG).\n\n"
            "Warna stereonet: merah = planar, oranye = toppling, ungu = wedge, hijau = aman."))

    def tentang(self):
        w = ctk.CTkToplevel(self)
        w.title(f"Tentang {APP_NAMA}")
        w.geometry("420x440")
        w.resizable(False, False)
        w.transient(self)
        logo = muat_ikon("logo", 96)
        if logo:
            ctk.CTkLabel(w, image=logo, text="").pack(pady=(18, 4))
        ctk.CTkLabel(w, text=APP_NAMA, font=("Segoe UI", 22, "bold"), text_color=BIRU_TUA).pack(pady=(4, 0))
        ctk.CTkLabel(w, text=f"Versi {APP_VERSI}", font=("Segoe UI", 11), text_color="#666").pack()
        ctk.CTkLabel(w, text="Analisis kinematik potensi longsor lereng batuan\n(planar, wedge, toppling) "
                     "berbasis stereonet", font=("Segoe UI", 11), justify="center").pack(pady=8)
        ctk.CTkLabel(w, text="Dikembangkan oleh", font=("Segoe UI", 12, "bold"),
                     text_color=BIRU_TUA).pack(pady=(8, 2))
        for nama in PENGEMBANG:
            ctk.CTkLabel(w, text=nama, font=("Segoe UI", 12)).pack()
        ctk.CTkLabel(w, text=MATKUL, font=("Segoe UI", 11), text_color="#666").pack(pady=(12, 0))
        ctk.CTkLabel(w, text="Dibantu oleh Claude (Anthropic)", font=("Segoe UI", 11),
                     text_color="#666").pack(pady=(2, 10))
        ctk.CTkButton(w, text="Tutup", width=90, command=w.destroy).pack(pady=4)
        w.after(150, w.focus_force)

    def keluar(self):
        self.quit()
        self.destroy()


# ===== TAHAP 10: MENJALANKAN APLIKASI =====
if __name__ == "__main__":
    StereoSlopeApp().mainloop()