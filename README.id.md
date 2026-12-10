# studio3d-shorts

[English](README.md) | **Bahasa Indonesia**

`studio3d-shorts` adalah Agent Skill (`SKILL.md`) sumber terbuka beserta paket skrip Python terkunci yang memandu AI agent untuk membuat video explainer 3D vertikal (`1080x1920`, `30 fps`, H.264 High) di Blender 5.1+ pada Windows, macOS, atau Linux. Skill ini berjalan di Google Antigravity, Claude Code, Codex, maupun Cursor.

![Perbandingan tampilan studio terkunci: Cycles GPU di kiri dan EEVEE 5.3 terkalibrasi di kanan](docs/images/studio_preview.jpg)

## Baru memakai AI agent? Cukup tempel link repo ini

Pengguna pemula tidak perlu hafal perintah terminal untuk memulai. Salin tautan repositori GitHub ini, tempelkan saja ke Google Antigravity, Claude Code, Codex, atau Cursor, lalu tekan Enter. Kamu juga bisa mengetik singkat *"tolong pasang skill ini dan pandu aku membuat video pertama"*.

Begitu AI agent membaca tautan repositori ini, agent langsung membuka [SKILL.md](SKILL.md) (Step 0) dan [references/ONBOARDING_INTERVIEW.md](references/ONBOARDING_INTERVIEW.md). Agent akan memeriksa sendiri apakah Python, Blender 5.1+, FFmpeg, dan skill ini sudah terpasang di laptopmu sebelum bertanya hal teknis apa pun. Setelah menampilkan status perangkat dengan bahasa sederhana dan meminta izin memasang perangkat gratis yang kurang, agent mengajukan empat pertanyaan singkat. Keempatnya mencakup ide video (atau tawaran lima ide sains unik), pilihan suara (berkas MP3/WAV sendiri, AI suara gratis Edge-TTS, atau ElevenLabs), mode render sesuai GPU laptopmu, serta watermark opsional. Pengguna berpengalaman yang sudah menuliskan detail lengkap sejak pesan pertama akan langsung melewati wawancara ini.

## Mengapa hasil video AI sering berbeda dan cara menguncinya

Sebagian besar skill video AI di GitHub hanya berisi instruksi teks biasa. Saat dua orang memakai prompt yang sama, hasil akhirnya sering jauh berbeda. Pada satu laptop, cahaya pantulan langit biru ikut mewarnai kulit dan bulu subjek. Pada laptop lain, tabung kaca tampak hitam pekat karena batas pantulan transmisi Blender tertinggal di angka 2. Ada pula video yang kehilangan suara narator akibat filter `afade` FFmpeg dipasang tanpa nilai awal.

Untuk mencegah ketimpangan tersebut, `studio3d-shorts` memindahkan seluruh tetapan visual dan audio dari prosa bebas ke dalam skrip Python siap pakai di folder `templates/` yang wajib diimpor langsung oleh AI agent pada setiap proyek baru. Tampilannya tetap sama di perangkat mana pun.

- `templates/blender/studio_stage.py` mengunci latar biru langit radial dengan pemisahan sinar `Is Camera Ray` sehingga warna biru hanya tampil di latar kamera tanpa mengotori warna kulit atau bulu subjek. Skrip itu juga membangun meja lab metalik pada `Z = 0.000`, susunan tiga lampu dengan rim hangat 3800K, warna `AgX - Punchy`, serta motion blur shutter `0.50`, lalu mematikan pantulan kilap pada lampu fill supaya kotak putih tidak memantul di kaca.
- `templates/blender/rig_and_attach.py` mengunci setiap prop yang diikat atau dipegang lewat constraint `Child Of` supaya benda tidak akan melayang di tengah gerakan, sembari mengatur ukuran aset impor tepat pada `Z = 0.000` dan menambahkan ketebalan `Solidify` pada kaca.
- `templates/blender/camera_framing.py` memeriksa posisi subjek lewat `world_to_camera_view` sebelum render penuh dimulai. Tinggi objek utama wajib minimal 6% dari tinggi layar agar jelas di ponsel. Posisi subjek juga dijaga supaya tidak tertabrak teks subtitle di bagian bawah.
- `templates/audio/tts_align.py` dan `templates/audio/master_mix.py` menyatukan masukan suara dari ElevenLabs, rekaman sendiri, atau Edge-TTS gratis ke skema `words_final.json`. Skrip mixer akan menghentikan proses bila level RMS narator di bawah `0.03`. Musik latar akan turun otomatis saat narator bicara, lalu audio akhir disamakan ke `-12.8 LUFS`.
- `templates/edit/compose_final.py` menggambar strip subtitle karaoke RGBA memakai Pillow dan mengirimnya ke filter `overlay` FFmpeg. Cara itu berjalan lancar di semua sistem operasi tanpa butuh filter `libass` atau `drawtext`.
- `scripts/qa_gate.py` membuat papan kontak 16 frame sebelum dan sesudah encode. Skrip tersebut juga mengecek `ffprobe`, frame hitam, frame beku, `ebur128`, serta mengekstrak audio langsung dari berkas MP4 akhir.

Panduan pemakaian lengkap tersedia di [docs/GUIDE_ID.md](docs/GUIDE_ID.md), sedangkan penjelasan teknis untuk kontributor ada di [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Kebutuhan laptop dan perangkat lunak

Jalankan skrip pemeriksa lingkungan terlebih dahulu sebelum memulai proyek pertama:

```bash
python3 scripts/env_check.py
```

Pada Windows, pakai perintah `python scripts/env_check.py` jika perintah `python3` belum aktif.

| Perangkat lunak | Versi minimal | Windows | macOS | Linux (Ubuntu/Debian) |
| :--- | :--- | :--- | :--- | :--- |
| Blender | 5.1+ (teruji di 5.3.0) | `winget install BlenderFoundation.Blender` | `brew install --cask blender` | Unduh tarball di blender.org atau `sudo snap install blender --classic` |
| Python | 3.10+ | `winget install Python.Python.3.12` | `brew install python` | `sudo apt install python3 python3-pip` |
| Paket Python | `numpy`, `Pillow` | `pip install numpy Pillow` | `pip3 install numpy Pillow` | `pip3 install numpy Pillow` |
| FFmpeg & FFprobe | 6.0+ (`libx264`, `aac`, `loudnorm`) | `winget install Gyan.FFmpeg` | `brew install ffmpeg` | `sudo apt install ffmpeg` |
| `uv` (opsional, untuk TTS gratis & Whisper) | Terbaru | `winget install astral-sh.uv` | `brew install uv` | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |

### Pilihan mesin render sesuai spesifikasi laptop

Kamu tetap bisa memakai skill ini walaupun tidak punya kartu grafis mahal. Di dalam `studio_stage.py`, tersedia tiga jalur render yang sudah disesuaikan warnanya:

1. **GPU lokal (`cycles-gpu`, jalur utama):** Mendukung NVIDIA RTX (OptiX atau CUDA), Apple Silicon (Metal), serta AMD (HIP). Render berjalan pada 48 sampel adaptif dengan denoiser `OPENIMAGEDENOISE` (`RGB_ALBEDO_NORMAL`).
2. **Laptop biasa (`eevee-calibrated`):** Memakai Blender 5.3 EEVEE Raytracing dan Fast GI dengan kompensasi cahaya yang seragam terhadap Cycles sehingga proses render tetap cepat di GPU terintegrasi.
3. **GPU awan (`colab-optix`):** Kemas seluruh tekstur ke satu file `.blend` memakai `scripts/pack_for_colab.py`. Setelah itu, jalankan render jarak jauh lewat `templates/render/Blender53_Cycles_OptiX_Colab.ipynb` di Google Colab L4 atau T4.

### Pilihan sumber suara narator

Ketiga jalur berikut akan menghasilkan format berkas audio dan stempel waktu kata yang persis sama:

- **ElevenLabs (API atau MCP):** Memberikan akting suara yang paling ekspresif apabila kamu menyimpan kunci API pada variabel lingkungan `ELEVENLABS_API_KEY` atau menyambungkan MCP ElevenLabs, lalu menjalankan `--estimate-only` dulu sebelum memotong kredit.
- **Rekaman suara sendiri (`--provider local`):** Rekam suaramu tanpa musik latar dalam format WAV atau MP3. Skrip akan menyelaraskan tiap kata memakai `faster-whisper` lewat `uv` secara gratis.
- **TTS gratis (`--provider edge`):** Memakai `edge-tts` dalam bahasa Indonesia atau Inggris bersama `faster-whisper`. Siapa pun bisa mencoba alur lengkap tanpa biaya API.

## Cara memasang skill

### Opsi 1: Lewat CLI `skills`

```bash
npx skills add IamFahry08/studio3d-shorts
```

### Opsi 2: Klon repositori dan jalankan skrip pemasang

macOS / Linux:

```bash
git clone https://github.com/IamFahry08/studio3d-shorts.git
bash studio3d-shorts/install/install.sh --agent all
```

Windows (PowerShell):

```powershell
git clone https://github.com/IamFahry08/studio3d-shorts.git
powershell -ExecutionPolicy Bypass -File .\studio3d-shorts\install\install.ps1 -Agent all
```

Argumen `--agent` atau `-Agent` menerima pilihan `antigravity` (`~/.gemini/config/skills/`), `claude` (`~/.claude/skills/`), `agents` (`~/.agents/skills/` untuk Codex, Cursor, Gemini CLI, Copilot), atau `all`. Kamu dapat menambahkan `--project <folder>` untuk memasang skill di satu proyek saja.

## Langkah cepat memulai

1. Periksa kesiapan laptop dan coba render 1 frame uji bawaan:

```bash
python3 scripts/env_check.py
python3 scripts/validate_skill.py --blender
```

2. Buka folder proyek baru di Antigravity, Claude Code, Codex, atau Cursor, lalu kirim prompt berikut:

```text
Pakai skill studio3d-shorts. Buatkan video explainer 3D vertikal 45 detik tentang:
"Apa jadinya kalau bola boling dijatuhkan ke atas tumpukan bantal udara?"
Jalankan Step 1 (env_check) dan Step 2 (konfirmasi konsep cerita, daftar aset 3D, profil render, dan pilihan suara) dulu sebelum membangun scene.
```

3. Setujui konsep cerita sebelum agent membuat scene. Periksa hasil Gerbang QA 1 (Lookdev dan close-up kontak 1:1) serta Gerbang QA 2 (papan 16 shot) sebelum menyetujui render penuh. Setelah Gerbang QA 3 selesai, tonton MP4 akhir sekali pada kecepatan 1x.

## Lisensi, atribusi, dan batas pemeriksaan

Kode dan dokumentasi di repositori ini memakai [Lisensi MIT](LICENSE). Repositori ini sengaja tidak menyertakan potongan video TikTok atau YouTube berhak cipta milik kreator lain, paket suara meme berlisensi, atau kunci API pribadi. Seluruh angka warna, pencahayaan, kamera, serta audio sudah ditanam langsung di dalam `templates/` dan `references/STYLE_SPEC.md`. Apabila kamu ingin menganalisis klip referensi pribadi secara lokal di laptopmu sendiri, taruh berkas itu di folder `local_references/` yang sudah dikecualikan di `.gitignore`. Jika kamu mengimpor model 3D berlisensi CC-BY dari Poly Haven, Sketchfab, atau Blender Studio, tulis kredit pembuat aslinya di deskripsi unggahan.

Papan kontak gambar diam dan skrip FFmpeg dapat mendeteksi cacat cahaya, prop tembus, subtitle terpotong, loudness melenceng, serta frame beku. Penilaian kehalusan gerak 30 fps tetap membutuhkan pemeriksaan singkat saat kamu memutar video akhir.
