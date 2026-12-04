# Roadmap: AI ilustrator AbsentMotion (fork hafefrock)

Diperbarui: 4 Desember 2026

## Posisi sekarang
- Branch kerja: `ai-fitur`. Sudah digabung dengan Comett 5.4.6 (compile-check hijau).
- APK 11 (Comett 5.4.6 + fitur AI) dipicu lewat `apk-trigger.txt`, menunggu dicoba.
- Fitur AI yang sudah jalan: tombol AI di bar atas editor, pengaturan AI di Pengaturan bagian "AI", gambar lewat SVG (`gambar_svg`), revisi gambar dari tangkapan frame (maksimal 2 putaran), `atur_sendi`.

## Keputusan
- Batas pengaman importer SVG **tidak dilewati**: maksimal 1000 bentuk, batas ukuran, tanpa script dan gambar dari luar.
- Efek halus (blur, bayangan, cahaya) tidak lewat SVG, tapi lewat efek bawaan aplikasi yang dipasang pada layer.
- Pilihan model penyedia diputuskan paling akhir.

## Batas yang berlaku
- Importer SVG melewati: teks, gambar di dalam SVG, foreignObject, animasi SVG, pattern, clip-path, mask, filter, marker, garis putus-putus, garis tepi bergradasi. Gradasi hanya 2 warna.
- Jawaban AI untuk penyedia format OpenAI (Groq, NVIDIA NIM, OpenRouter): 8.000 token (3.000 untuk mode ringan). Gemini tidak dibatasi aplikasi; `gemini-3.5-flash-lite` mengizinkan 65.536 token keluaran.
- SVG buatan AI maksimal 120.000 karakter.

## Tahap
1. **Efek bawaan.** Pedoman di prompt ilustrator supaya AI memasang `dropshadow`, `glow`, `blur`, mode campur, dan clipping mask setelah gambar masuk.
2. **Proses menggambar bertahap.** Tata letak, siluet, warna, bayangan, lalu detail. Cek otomatis sebelum SVG masuk (jumlah bentuk, fitur terlarang, id tiap bagian). Gambar dipecah per bagian hanya untuk penyedia yang jawabannya pendek.
3. **Revisi lebih tajam.** AI menilai per bagian (proporsi, warna, posisi); jumlah putaran dinaikkan tapi tetap dibatasi.
4. **Bentuk parametrik bawaan.** Bentuk geometris memakai katalog bentuk aplikasi, bukan path SVG panjang.
5. **Pustaka bagian siap pakai.** Kepala, tangan, mata, awan, pohon; AI merakit dan mengubah warna.
6. **Pilihan model.** Model terbaik khusus untuk ilustrator.

Rencana pengerjaan: tahap 1 sampai 3 jadi satu paket (APK 12); tahap 4 dan 5 menyusul sendiri-sendiri.

## Opsional dan ditunda
- Pemotret SVG ke PNG (render lewat WebView, bagian kaya efek jadi layer gambar). Hanya kalau efek bawaan belum cukup.
- Batas token keluaran bisa diatur per penyedia di Pengaturan.
- Menghapus penyedia Groq dari daftar (belum diputuskan).
- AI luar lewat MCP (relay atau server lokal). Diskusi dulu, dikerjakan belakangan.
- Tahap lanjutan lama yang masih ditunda: uji tanding model, rujuk layer lewat nama, pustaka resep, subtitle otomatis, aksi tambahan.

## Catatan
- Efek tambahan dari pengguna akan ditambahkan ke daftar efek bawaan di tahap 1.
