import json
from datetime import date, timedelta

import matplotlib.pyplot as plt
import pandas as pd
import requests
import streamlit as st

st.set_page_config(
    page_title="SehatKu - Dashboard Kesehatan & Nutrisi",
    page_icon="🌿",
    layout="wide",
)

USDA_API_KEY = "DEMO_KEY"
GEMINI_API_KEY = ""

LOKASI_KOORDINAT = {
    "Yogyakarta": (-7.7972, 110.3688),
    "Jakarta": (-6.2088, 106.8456),
    "Surabaya": (-7.2575, 112.7521),
    "Bandung": (-6.9175, 107.6191),
}

PILIHAN_CEPAT_USDA = ["Rice", "Chicken", "Fish", "Egg", "Meat"]


def ambil_cuaca_terkini(lat, lon):
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m",
        "timezone": "Asia/Jakarta",
    }
    resp = requests.get(url, params=params, timeout=10)
    resp.raise_for_status()
    return float(resp.json()["current"]["temperature_2m"])


def cari_nutrisi_usda(query_makanan, api_key, jumlah_hasil=5):
    url = "https://api.nal.usda.gov/fdc/v1/foods/search"
    params = {
        "api_key": api_key or "DEMO_KEY",
        "query": query_makanan.strip(),
        "pageSize": jumlah_hasil,
    }
    resp = requests.get(url, params=params, timeout=12)
    resp.raise_for_status()
    foods = resp.json().get("foods", [])[:jumlah_hasil]
    if not foods:
        raise ValueError(f"Makanan '{query_makanan}' tidak ditemukan di USDA.")

    daftar_hasil = []
    for item in foods:
        nutrisi_map = {"energi": 0.0, "protein": 0.0, "karbo": 0.0, "lemak": 0.0}
        for n in item.get("foodNutrients", []):
            nama = str(n.get("nutrientName", "")).lower()
            nilai = float(n.get("value", 0.0) or 0.0)
            if "energy" in nama and n.get("unitName", "").upper() == "KCAL":
                nutrisi_map["energi"] = nilai
            elif nama == "protein":
                nutrisi_map["protein"] = nilai
            elif "carbohydrate" in nama:
                nutrisi_map["karbo"] = nilai
            elif "total lipid (fat)" in nama:
                nutrisi_map["lemak"] = nilai

        daftar_hasil.append(
            {
                "deskripsi": item.get("description", query_makanan),
                "kalori_100g": round(nutrisi_map["energi"], 1),
                "protein_100g": round(nutrisi_map["protein"], 1),
                "karbo_100g": round(nutrisi_map["karbo"], 1),
                "lemak_100g": round(nutrisi_map["lemak"], 1),
            }
        )

    return daftar_hasil


def analisis_kesehatan_gemini(ringkasan_data, kota, suhu_c, api_key):
    if not api_key or not api_key.strip():
        raise ValueError("GEMINI_API_KEY belum diisi.")

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.5-flash:generateContent?key={api_key.strip()}"
    )
    prompt = f"""
Anda adalah asisten analisis kesehatan dan nutrisi harian.
Analisislah data riwayat kesehatan berikut secara objektif, ringkas, dan praktis dalam Bahasa Indonesia.

Konteks Lingkungan:
- Kota: {kota}
- Suhu udara terkini: {suhu_c:.1f} °C

Data Riwayat Kesehatan (JSON):
{json.dumps(ringkasan_data, ensure_ascii=False, indent=2)}

Kembalikan HANYA objek JSON valid tanpa markdown fence dengan struktur persis berikut:
{{
  "status_tren": "Ringkasan singkat kondisi dan tren utama pengguna (2-3 kalimat).",
  "observasi": [
    "Poin observasi pola tidur, berat badan, atau kalori 1",
    "Poin observasi 2",
    "Poin observasi 3"
  ],
  "rekomendasi": [
    "Rekomendasi gaya hidup, nutrisi, atau hidrasi yang mempertimbangkan suhu kota 1",
    "Rekomendasi 2",
    "Rekomendasi 3"
  ]
}}
"""
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.4},
    }
    resp = requests.post(url, json=payload, timeout=25)
    resp.raise_for_status()
    kandidat = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()

    if kandidat.startswith("```"):
        kandidat = kandidat.strip("`").strip()
        if kandidat.lower().startswith("json"):
            kandidat = kandidat[4:].strip()

    return json.loads(kandidat)


def buat_data_awal():
    hari_ini = date.today()
    return [
        {
            "Tanggal": (hari_ini - timedelta(days=4)).isoformat(),
            "Berat_Kg": 51.2,
            "Tinggi_Cm": 168.0,
            "Tidur_Jam": 7.5,
            "Kalori_Kcal": 1950.0,
            "Protein_G": 92.0,
            "Karbo_G": 240.0,
            "Lemak_G": 58.0,
            "Kondisi": "Baik",
            "Catatan_Makanan": "Latihan fisik rutin | Rice, Chicken",
        },
        {
            "Tanggal": (hari_ini - timedelta(days=3)).isoformat(),
            "Berat_Kg": 51.0,
            "Tinggi_Cm": 168.0,
            "Tidur_Jam": 6.0,
            "Kalori_Kcal": 1780.0,
            "Protein_G": 80.0,
            "Karbo_G": 220.0,
            "Lemak_G": 52.0,
            "Kondisi": "Cukup",
            "Catatan_Makanan": "Begadang tugas | Rice, Egg",
        },
        {
            "Tanggal": (hari_ini - timedelta(days=2)).isoformat(),
            "Berat_Kg": 50.8,
            "Tinggi_Cm": 168.0,
            "Tidur_Jam": 7.2,
            "Kalori_Kcal": 2050.0,
            "Protein_G": 105.0,
            "Karbo_G": 250.0,
            "Lemak_G": 60.0,
            "Kondisi": "Baik",
            "Catatan_Makanan": "Kondisi bugar | Rice, Fish, Egg",
        },
        {
            "Tanggal": (hari_ini - timedelta(days=1)).isoformat(),
            "Berat_Kg": 50.6,
            "Tinggi_Cm": 168.0,
            "Tidur_Jam": 8.0,
            "Kalori_Kcal": 2120.0,
            "Protein_G": 110.0,
            "Karbo_G": 255.0,
            "Lemak_G": 64.0,
            "Kondisi": "Baik",
            "Catatan_Makanan": "Pemulihan otot optimal | Rice, Meat",
        },
    ]


def inisialisasi_state():
    if "catatan_kesehatan" not in st.session_state:
        data_awal = buat_data_awal()
        st.session_state["catatan_kesehatan"] = list(data_awal)
        st.session_state["stack_riwayat"] = list(data_awal)
    if "asupan_makanan_draft" not in st.session_state:
        st.session_state["asupan_makanan_draft"] = []
    if "kandidat_usda" not in st.session_state:
        st.session_state["kandidat_usda"] = []
    if "query_usda_aktif" not in st.session_state:
        st.session_state["query_usda_aktif"] = ""
    if "hasil_analisis_ai" not in st.session_state:
        st.session_state["hasil_analisis_ai"] = None


def muat_kandidat_usda(kata_kunci, jumlah_hasil=5):
    bersih = kata_kunci.strip()
    if not bersih:
        return
    with st.spinner(f"Mencari '{bersih}' di USDA FoodData Central..."):
        try:
            st.session_state["query_usda_aktif"] = bersih
            st.session_state["kandidat_usda"] = cari_nutrisi_usda(
                bersih, USDA_API_KEY, jumlah_hasil=jumlah_hasil
            )
        except Exception as err:
            st.error(f"Gagal mengambil data USDA: {err}")


def tentukan_kondisi_otomatis(tidur_jam, catatan_teks):
    teks_kecil = catatan_teks.lower()
    if "sakit" in teks_kecil or "pusing" in teks_kecil or "nyeri" in teks_kecil:
        return "Perlu Perhatian"
    if tidur_jam >= 7.0:
        return "Baik"
    if tidur_jam >= 5.5:
        return "Cukup"
    return "Buruk"


def hitung_bmi(berat_kg, tinggi_cm):
    if tinggi_cm <= 0:
        return 0.0, "-"
    tinggi_m = tinggi_cm / 100.0
    bmi = berat_kg / (tinggi_m ** 2)
    if bmi < 18.5:
        kategori = "Kurus"
    elif bmi < 25.0:
        kategori = "Normal"
    elif bmi < 30.0:
        kategori = "Berlebih"
    else:
        kategori = "Obesitas"
    return bmi, kategori


def cari_catatan(daftar_data, kata_kunci):
    kunci = kata_kunci.strip().lower()
    if not kunci:
        return list(daftar_data)

    hasil = []
    for item in daftar_data:
        cocok_tanggal = kunci in str(item.get("Tanggal", "")).lower()
        cocok_catatan = kunci in str(item.get("Catatan_Makanan", "")).lower()
        cocok_kondisi = kunci in str(item.get("Kondisi", "")).lower()
        if cocok_tanggal or cocok_catatan or cocok_kondisi:
            hasil.append(item)
    return hasil


def urutkan_catatan(daftar_data, kriteria):
    salinan = list(daftar_data)
    if kriteria == "Tanggal Terbaru":
        salinan.sort(key=lambda x: str(x.get("Tanggal", "")), reverse=True)
    elif kriteria == "Tanggal Terlama":
        salinan.sort(key=lambda x: str(x.get("Tanggal", "")), reverse=False)
    elif kriteria == "Berat Badan Tertinggi":
        salinan.sort(key=lambda x: float(x.get("Berat_Kg", 0)), reverse=True)
    elif kriteria == "Berat Badan Terendah":
        salinan.sort(key=lambda x: float(x.get("Berat_Kg", 0)), reverse=False)
    elif kriteria == "Kalori Tertinggi":
        salinan.sort(key=lambda x: float(x.get("Kalori_Kcal", 0)), reverse=True)
    elif kriteria == "Durasi Tidur Tertinggi":
        salinan.sort(key=lambda x: float(x.get("Tidur_Jam", 0)), reverse=True)
    return salinan


def buat_grafik_tren_kesehatan(df_urut):
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2))

    axes[0].plot(
        df_urut["Tanggal_Str"],
        df_urut["Berat_Kg"],
        marker="o",
        linewidth=2.2,
        color="#2563EB",
    )
    axes[0].set_title("Tren Berat Badan (kg)", fontsize=11, fontweight="bold")
    axes[0].set_xlabel("Tanggal")
    axes[0].set_ylabel("Berat (kg)")
    axes[0].grid(True, linestyle="--", alpha=0.4)
    axes[0].tick_params(axis="x", rotation=25)

    warna_tidur = [
        "#10B981" if jam >= 7.0 else "#F59E0B" if jam >= 5.5 else "#EF4444"
        for jam in df_urut["Tidur_Jam"]
    ]
    axes[1].bar(df_urut["Tanggal_Str"], df_urut["Tidur_Jam"], color=warna_tidur, alpha=0.9)
    axes[1].axhline(7.0, color="#DC2626", linestyle="--", linewidth=1.3, label="Target Ideal (7 jam)")
    axes[1].set_title("Durasi Tidur Harian (jam)", fontsize=11, fontweight="bold")
    axes[1].set_xlabel("Tanggal")
    axes[1].set_ylabel("Jam")
    axes[1].legend(loc="upper right")
    axes[1].grid(True, axis="y", linestyle="--", alpha=0.4)
    axes[1].tick_params(axis="x", rotation=25)

    fig.tight_layout()
    return fig


def buat_grafik_nutrisi(df_urut):
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2))

    axes[0].plot(
        df_urut["Tanggal_Str"],
        df_urut["Kalori_Kcal"],
        marker="s",
        linewidth=2.2,
        color="#059669",
    )
    axes[0].fill_between(
        df_urut["Tanggal_Str"],
        df_urut["Kalori_Kcal"],
        color="#10B981",
        alpha=0.15,
    )
    axes[0].set_title("Tren Kalori Harian (kcal)", fontsize=11, fontweight="bold")
    axes[0].set_xlabel("Tanggal")
    axes[0].set_ylabel("Kalori (kcal)")
    axes[0].grid(True, linestyle="--", alpha=0.4)
    axes[0].tick_params(axis="x", rotation=25)

    tanggal = df_urut["Tanggal_Str"]
    protein = df_urut["Protein_G"]
    karbo = df_urut["Karbo_G"]
    lemak = df_urut["Lemak_G"]

    axes[1].bar(tanggal, protein, label="Protein (g)", color="#3B82F6")
    axes[1].bar(tanggal, karbo, bottom=protein, label="Karbohidrat (g)", color="#F59E0B")
    axes[1].bar(tanggal, lemak, bottom=protein + karbo, label="Lemak (g)", color="#EF4444")
    axes[1].set_title("Komposisi Makronutrisi Harian (gram)", fontsize=11, fontweight="bold")
    axes[1].set_xlabel("Tanggal")
    axes[1].set_ylabel("Gram (g)")
    axes[1].legend(loc="upper right")
    axes[1].grid(True, axis="y", linestyle="--", alpha=0.4)
    axes[1].tick_params(axis="x", rotation=25)

    fig.tight_layout()
    return fig


def render_dashboard_utama(catatan_data, kota_aktif, suhu_aktif):
    st.title("🌿 Dashboard Utama SehatKu")
    st.caption(
        f"Lokasi pemantauan: **{kota_aktif}** • Suhu udara terkini: **{suhu_aktif:.1f} °C** • "
        f"Total catatan tersimpan: **{len(catatan_data)} hari**"
    )

    if not catatan_data:
        st.info(
            "Belum ada catatan kesehatan yang tersimpan. "
            "Silakan tambahkan data terlebih dahulu di halaman **Input & Riwayat Data**."
        )
        return

    df = pd.DataFrame(catatan_data).copy()
    df["Tanggal_Str"] = df["Tanggal"].astype(str)
    df_urut = df.sort_values("Tanggal_Str", ascending=True).reset_index(drop=True)

    terbaru = df_urut.iloc[-1]
    sebelumnya = df_urut.iloc[-2] if len(df_urut) > 1 else terbaru

    berat_terkini = float(terbaru["Berat_Kg"])
    delta_berat = berat_terkini - float(sebelumnya["Berat_Kg"])
    tinggi_terkini = float(terbaru.get("Tinggi_Cm", 168.0))
    bmi_nilai, bmi_kategori = hitung_bmi(berat_terkini, tinggi_terkini)

    rata_tidur = float(df_urut["Tidur_Jam"].mean())
    rata_kalori = float(df_urut["Kalori_Kcal"].mean())
    kondisi_terakhir = str(terbaru.get("Kondisi", "-"))

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric(
        "Berat Badan Terkini",
        f"{berat_terkini:.1f} kg",
        delta=f"{delta_berat:+.1f} kg" if len(df_urut) > 1 else None,
    )
    c2.metric("Indeks Massa Tubuh (BMI)", f"{bmi_nilai:.1f}", delta=bmi_kategori, delta_color="off")
    c3.metric("Rata-Rata Tidur", f"{rata_tidur:.1f} jam/hari")
    c4.metric("Rata-Rata Kalori", f"{rata_kalori:.0f} kcal/hari")
    c5.metric("Kondisi Terakhir", kondisi_terakhir)

    st.markdown("---")
    kol_makro, kol_cuaca = st.columns([2, 1])

    with kol_makro:
        st.subheader("Rata-Rata Asupan Makronutrisi Harian")
        m1, m2, m3 = st.columns(3)
        m1.metric("Protein", f"{df_urut['Protein_G'].mean():.1f} g")
        m2.metric("Karbohidrat", f"{df_urut['Karbo_G'].mean():.1f} g")
        m3.metric("Lemak", f"{df_urut['Lemak_G'].mean():.1f} g")

    with kol_cuaca:
        st.subheader("Catatan Lingkungan")
        if suhu_aktif >= 31.0:
            st.warning(
                f"Suhu di **{kota_aktif}** cukup panas (**{suhu_aktif:.1f} °C**). "
                "Pastikan asupan cairan dan elektrolit tercukupi saat beraktivitas."
            )
        elif suhu_aktif <= 23.0:
            st.info(
                f"Suhu di **{kota_aktif}** relatif sejuk (**{suhu_aktif:.1f} °C**). "
                "Lakukan pemanasan lebih awal sebelum olahraga."
            )
        else:
            st.success(
                f"Suhu di **{kota_aktif}** nyaman (**{suhu_aktif:.1f} °C**). "
                "Kondisi ideal untuk menjaga rutinitas aktivitas fisik."
            )

    st.markdown("---")
    st.subheader("Visualisasi Tren Kesehatan & Nutrisi")

    tab_fisik, tab_nutrisi = st.tabs(["📈 Berat Badan & Durasi Tidur", "🥗 Kalori & Makronutrisi"])
    with tab_fisik:
        fig_fisik = buat_grafik_tren_kesehatan(df_urut)
        st.pyplot(fig_fisik, clear_figure=True)

    with tab_nutrisi:
        fig_nutrisi = buat_grafik_nutrisi(df_urut)
        st.pyplot(fig_nutrisi, clear_figure=True)

    st.markdown("---")
    st.subheader("Ringkasan Catatan Terbaru")
    df_tampil = df_urut.sort_values("Tanggal_Str", ascending=False).drop(columns=["Tanggal_Str"])
    st.dataframe(df_tampil, use_container_width=True, hide_index=True)


def render_input_dan_riwayat():
    st.title("📝 Input & Riwayat Data Kesehatan")

    if not st.session_state["kandidat_usda"] and not st.session_state["query_usda_aktif"]:
        muat_kandidat_usda("Rice", jumlah_hasil=5)

    kol_form, kol_usda = st.columns([1.15, 1])

    with kol_usda:
        st.subheader("1. Pilih Makanan (USDA FoodData Central)")
        st.caption("Klik kategori cepat atau ketik kata kunci bahan makanan dalam bahasa Inggris:")

        cols_cepat = st.columns(len(PILIHAN_CEPAT_USDA))
        for idx, nama_item in enumerate(PILIHAN_CEPAT_USDA):
            if cols_cepat[idx].button(nama_item, key=f"quick_{nama_item}", use_container_width=True):
                muat_kandidat_usda(nama_item, jumlah_hasil=5)

        with st.form("form_cari_usda", clear_on_submit=False):
            input_cari = st.text_input(
                "Kata kunci makanan (contoh: Banana, Salmon, Oats)",
                value=st.session_state.get("query_usda_aktif", "Rice"),
            )
            tombol_cari_usda = st.form_submit_button("🔍 Cari Nutrisi", use_container_width=True)
            if tombol_cari_usda:
                muat_kandidat_usda(input_cari, jumlah_hasil=5)

        kandidat = st.session_state.get("kandidat_usda", [])
        if kandidat:
            st.markdown(f"**Hasil Pencarian ({len(kandidat)} item teratas per 100g):**")
            porsi_gram = st.number_input("Porsi konsumsi (gram)", min_value=10, max_value=2000, value=100, step=10)
            faktor = porsi_gram / 100.0

            for idx, item in enumerate(kandidat):
                kal = round(item["kalori_100g"] * faktor, 1)
                pro = round(item["protein_100g"] * faktor, 1)
                kar = round(item["karbo_100g"] * faktor, 1)
                lem = round(item["lemak_100g"] * faktor, 1)

                with st.container(border=True):
                    st.markdown(f"**{item['deskripsi']}**")
                    st.caption(
                        f"Porsi {porsi_gram}g → Kalori: **{kal} kcal** | "
                        f"Protein: **{pro}g** | Karbo: **{kar}g** | Lemak: **{lem}g**"
                    )
                    if st.button("➕ Tambah ke Daftar Asupan", key=f"add_food_{idx}"):
                        st.session_state["asupan_makanan_draft"].append(
                            {
                                "nama": f"{item['deskripsi']} ({porsi_gram}g)",
                                "kalori": kal,
                                "protein": pro,
                                "karbo": kar,
                                "lemak": lem,
                            }
                        )
                        st.toast(f"Ditambahkan: {item['deskripsi']}")

    with kol_form:
        st.subheader("2. Catatan Harian & Simpan")

        draft = st.session_state["asupan_makanan_draft"]
        total_kal = round(sum(x["kalori"] for x in draft), 1)
        total_pro = round(sum(x["protein"] for x in draft), 1)
        total_kar = round(sum(x["karbo"] for x in draft), 1)
        total_lem = round(sum(x["lemak"] for x in draft), 1)

        if draft:
            st.info(
                f"**Draft Makanan ({len(draft)} item):** {', '.join(x['nama'] for x in draft)}\n\n"
                f"Total: **{total_kal} kcal** | Protein: **{total_pro}g** | "
                f"Karbo: **{total_kar}g** | Lemak: **{total_lem}g**"
            )
            if st.button("🗑️ Kosongkan Draft Makanan"):
                st.session_state["asupan_makanan_draft"] = []
                st.rerun()
        else:
            st.caption("Belum ada makanan dipilih di draft. Nilai nutrisi akan memakai input manual di bawah.")

        with st.form("form_input_harian"):
            tgl_input = st.date_input("Tanggal", value=date.today())
            k_a, k_b, k_c = st.columns(3)
            berat_input = k_a.number_input("Berat Badan (kg)", min_value=20.0, max_value=250.0, value=50.5, step=0.1)
            tinggi_input = k_b.number_input("Tinggi Badan (cm)", min_value=100.0, max_value=230.0, value=168.0, step=0.5)
            tidur_input = k_c.number_input("Durasi Tidur (jam)", min_value=0.0, max_value=24.0, value=7.5, step=0.5)

            n1, n2, n3, n4 = st.columns(4)
            kalori_input = n1.number_input("Kalori (kcal)", min_value=0.0, max_value=10000.0, value=float(total_kal or 1800.0), step=10.0)
            protein_input = n2.number_input("Protein (g)", min_value=0.0, max_value=1000.0, value=float(total_pro or 85.0), step=1.0)
            karbo_input = n3.number_input("Karbo (g)", min_value=0.0, max_value=1500.0, value=float(total_kar or 220.0), step=1.0)
            lemak_input = n4.number_input("Lemak (g)", min_value=0.0, max_value=500.0, value=float(total_lem or 55.0), step=1.0)

            catatan_teks = st.text_input(
                "Catatan Aktivitas / Keluhan (contoh: Latihan rutin, pusing ringan)",
                value="",
            )
            simpan_btn = st.form_submit_button("💾 Simpan Catatan", type="primary", use_container_width=True)

            if simpan_btn:
                daftar_nama_makanan = ", ".join(x["nama"] for x in draft) if draft else "Input manual"
                gabungan_catatan = (
                    f"{catatan_teks.strip()} | {daftar_nama_makanan}"
                    if catatan_teks.strip()
                    else daftar_nama_makanan
                )
                kondisi_auto = tentukan_kondisi_otomatis(tidur_input, gabungan_catatan)

                record_baru = {
                    "Tanggal": tgl_input.isoformat(),
                    "Berat_Kg": round(float(berat_input), 1),
                    "Tinggi_Cm": round(float(tinggi_input), 1),
                    "Tidur_Jam": round(float(tidur_input), 1),
                    "Kalori_Kcal": round(float(kalori_input), 1),
                    "Protein_G": round(float(protein_input), 1),
                    "Karbo_G": round(float(karbo_input), 1),
                    "Lemak_G": round(float(lemak_input), 1),
                    "Kondisi": kondisi_auto,
                    "Catatan_Makanan": gabungan_catatan,
                }

                st.session_state["catatan_kesehatan"].append(record_baru)
                st.session_state["stack_riwayat"].append(record_baru)
                st.session_state["asupan_makanan_draft"] = []
                st.success(f"Catatan tanggal {tgl_input.isoformat()} berhasil disimpan (Kondisi: {kondisi_auto}).")
                st.rerun()

    st.markdown("---")
    st.subheader("3. Riwayat Catatan Kesehatan")

    b1, b2, b3 = st.columns([2, 1.3, 1])
    kata_cari = b1.text_input("🔎 Cari catatan (tanggal, makanan, atau kondisi)", placeholder="Contoh: Baik, Rice, 2026-12")
    kriteria_urut = b2.selectbox(
        "Urutkan berdasarkan",
        [
            "Tanggal Terbaru",
            "Tanggal Terlama",
            "Berat Badan Tertinggi",
            "Berat Badan Terendah",
            "Kalori Tertinggi",
            "Durasi Tidur Tertinggi",
        ],
    )
    with b3:
        st.write("")
        st.write("")
        if st.button("↩️ Undo Catatan Terakhir (Stack Pop)", use_container_width=True):
            if st.session_state["stack_riwayat"]:
                item_dihapus = st.session_state["stack_riwayat"].pop()
                if item_dihapus in st.session_state["catatan_kesehatan"]:
                    st.session_state["catatan_kesehatan"].remove(item_dihapus)
                st.warning(f"Catatan tanggal {item_dihapus['Tanggal']} dihapus dari riwayat.")
                st.rerun()
            else:
                st.info("Stack riwayat sudah kosong.")

    hasil_cari = cari_catatan(st.session_state["catatan_kesehatan"], kata_cari)
    hasil_urut = urutkan_catatan(hasil_cari, kriteria_urut)

    if hasil_urut:
        st.dataframe(pd.DataFrame(hasil_urut), use_container_width=True, hide_index=True)
    else:
        st.info("Tidak ada catatan yang cocok dengan kata kunci pencarian.")


def render_analisis_ai(catatan_data, kota_aktif, suhu_aktif):
    st.title("🤖 Analisis Kesehatan & Nutrisi dengan Gemini AI")
    st.caption(
        f"Konteks aktif: **{kota_aktif}** (**{suhu_aktif:.1f} °C**) • "
        "Analisis otomatis pola berat badan, tidur, dan nutrisi harian."
    )

    if not catatan_data:
        st.info("Belum ada data untuk dianalisis. Tambahkan catatan di menu **Input & Riwayat Data**.")
        return

    df = pd.DataFrame(catatan_data).copy()
    df["Tanggal_Obj"] = pd.to_datetime(df["Tanggal"]).dt.date
    tgl_min = df["Tanggal_Obj"].min()
    tgl_max = df["Tanggal_Obj"].max()

    col_f1, col_f2 = st.columns(2)
    mulai_tgl = col_f1.date_input("Dari Tanggal", value=tgl_min, min_value=tgl_min, max_value=tgl_max)
    akhir_tgl = col_f2.date_input("Sampai Tanggal", value=tgl_max, min_value=tgl_min, max_value=tgl_max)

    df_filter = df[(df["Tanggal_Obj"] >= mulai_tgl) & (df["Tanggal_Obj"] <= akhir_tgl)].drop(columns=["Tanggal_Obj"])
    st.write(f"Jumlah catatan terpilih: **{len(df_filter)} hari**")

    if st.button("✨ Jalankan Analisis Gemini AI", type="primary"):
        if df_filter.empty:
            st.warning("Tidak ada catatan pada rentang tanggal yang dipilih.")
        else:
            with st.spinner("Menganalisis pola kesehatan dan nutrisi dengan Gemini..."):
                try:
                    hasil = analisis_kesehatan_gemini(
                        df_filter.to_dict(orient="records"),
                        kota_aktif,
                        suhu_aktif,
                        GEMINI_API_KEY,
                    )
                    st.session_state["hasil_analisis_ai"] = hasil
                except Exception as err:
                    st.error(f"Gagal menjalankan analisis Gemini AI: {err}")

    hasil_ai = st.session_state.get("hasil_analisis_ai")
    if hasil_ai:
        st.markdown("---")
        st.subheader("📌 Status & Tren Kesehatan")
        st.info(hasil_ai.get("status_tren", "-"))

        kol_obs, kol_rek = st.columns(2)
        with kol_obs:
            st.subheader("🔍 Observasi Utama")
            for poin in hasil_ai.get("observasi", []):
                st.markdown(f"- {poin}")

        with kol_rek:
            st.subheader("💡 Rekomendasi Gaya Hidup")
            for poin in hasil_ai.get("rekomendasi", []):
                st.markdown(f"- {poin}")


def main():
    inisialisasi_state()

    with st.sidebar:
        st.header("🌿 SehatKu")
        st.caption("Asisten Pemantauan Kesehatan & Nutrisi")

        menu = st.radio(
            "Navigasi Halaman",
            [
                "Dashboard Utama",
                "Input & Riwayat Data",
                "Analisis AI",
            ],
        )

        st.markdown("---")
        kota_aktif = st.selectbox("Pilih Kota (Cuaca Real-Time)", list(LOKASI_KOORDINAT.keys()))
        lat, lon = LOKASI_KOORDINAT[kota_aktif]

        try:
            suhu_aktif = ambil_cuaca_terkini(lat, lon)
            st.metric(f"Suhu {kota_aktif}", f"{suhu_aktif:.1f} °C")
        except Exception:
            suhu_aktif = 29.0
            st.metric(f"Suhu {kota_aktif} (Fallback)", f"{suhu_aktif:.1f} °C")

    catatan_data = st.session_state["catatan_kesehatan"]

    if menu == "Dashboard Utama":
        render_dashboard_utama(catatan_data, kota_aktif, suhu_aktif)
    elif menu == "Input & Riwayat Data":
        render_input_dan_riwayat()
    elif menu == "Analisis AI":
        render_analisis_ai(catatan_data, kota_aktif, suhu_aktif)


if __name__ == "__main__":
    main()
