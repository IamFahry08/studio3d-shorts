# Panduan Lengkap Pengguna `studio3d-shorts` (Bahasa Indonesia)

Panduan ini membahas cara memakai skill `studio3d-shorts` dari instalasi awal sampai pemeriksaan berkas MP4 akhir. Aturan utama bagi AI agent disimpan di berkas [../SKILL.md](../SKILL.md) dalam bahasa Inggris supaya kepatuhan instruksi lintas model tetap stabil, sementara bahasa naskah, suara narator, subtitle, dan caption unggahan akan menyesuaikan bahasa percakapanmu. Semua berkas kode tetap memakai nama Inggris baku.

## 1. Bagian yang dikunci dan bagian yang bisa diubah

Banyak panduan video AI menghasilkan tampilan yang berubah-ubah karena model dibiarkan mengarang ulang pencahayaan, latar, kamera, dan ukuran teks di setiap sesi. Pada skill ini, aturan baku dipisahkan dari bagian cerita.

Bagian baku sudah ditulis di dalam skrip `templates/`. Di dalamnya ada kanvas `1080x1920` pada `30 fps`, warna `AgX - Punchy`, serta motion blur shutter `0.50`. Latar biru langit radial juga dikunci dengan pemisahan sinar `Is Camera Ray` agar pantulan warna biru tidak mengotori subjek. Meja abu-abu metalik diletakkan tepat pada `Z = 0.000` dengan tiga lampu rim hangat. Selain itu, constraint `Child Of`, cek kamera `world_to_camera_view`, standar loudness `-12.8 LUFS`, dan compositor Pillow RGBA sudah berlaku otomatis.

Bagian cerita tetap bebas kamu ubah untuk setiap episode. Kamu menentukan sendiri topik sains, bahasa narasi (`id` atau `en`), pilihan suara, serta model 3D dari Poly Haven atau Sketchfab. Kamu juga bebas menambah klip SFX lokal milikmu, memilih warna sorotan kata (`gold` atau `cyan`), dan memasang watermark tipis di bagian atas layar.

## 2. Memulai dari nol (khusus pemula) dan memeriksa kesiapan laptop

Apabila kamu belum terbiasa memakai terminal, cukup tempelkan tautan repositori GitHub `studio3d-shorts` ke obrolan AI agent lalu tekan Enter. Agent akan menjalankan Step 0 dari `references/ONBOARDING_INTERVIEW.md`, mengecek sendiri keberadaan Python, Blender 5.1+, FFmpeg, dan GPU di laptopmu, lalu menanyakan izin sebelum memasang perangkat gratis yang kurang. Setelah itu, agent akan mengajukan empat pertanyaan sederhana seputar ide cerita, pilihan berkas MP3 sendiri atau AI suara, mode render, serta watermark opsional.

Jika kamu sudah memasang skill ini secara manual ke Antigravity, Claude Code, Codex, atau Cursor, buka terminal di folder skill lalu jalankan:

```bash
python3 scripts/env_check.py
```

Skrip itu akan mengecek sistem operasi, jalur Blender 5.1+, `numpy`, `Pillow`, kelengkapan filter FFmpeg, font tebal sistem, serta jenis GPU yang terpasang. Apabila ada alat wajib yang belum tersedia, skrip tersebut langsung mencetak perintah instalasi yang cocok untuk laptopmu.

Kamu dapat menguji apakah Blender sudah menghasilkan warna studio yang tepat lewat perintah berikut:

```bash
python3 scripts/validate_skill.py --blender
```

Perintah tersebut menjalankan `examples/starter-demo/build_demo_scene.py` secara headless di Blender untuk menguji `verify_subject_framing()` dan merender satu gambar uji ke folder sementara. Bila terminal menampilkan `ALL CHECKS PASSED`, laptopmu sudah siap.

## 3. Alur produksi 7 tahap bersama AI agent

Buka folder proyek baru yang masih kosong, lalu sebut nama skill `studio3d-shorts` beserta topik videomu. Agent akan mengikuti tujuh langkah berurutan dan tidak boleh melompati gerbang pemeriksaan.

### Tahap 1 dan 2: Cek lingkungan dan konfirmasi konsep

Pertama, agent menjalankan `env_check.py --json` untuk mencatat jalur Blender dan rekomendasi profil render. Setelah itu, agent mengajukan ringkasan cerita berdurasi 35 sampai 55 detik beserta daftar model 3D yang dibutuhkan. Agent juga akan menanyakan profil render (`cycles-gpu`, `eevee-calibrated`, atau `colab-optix`) serta pilihan sumber suara. Bila kamu memilih ElevenLabs, agent wajib menjalankan mode `--estimate-only` dulu agar jumlah karakter yang terpakai terlihat jelas sebelum kredit terpotong.

### Tahap 3: Mengunci suara narator dan `words_final.json`

Seluruh animasi dan gerakan kamera di Blender mengikuti stempel waktu kata dari audio akhir. Karena itu, audio harus dikunci sebelum scene 3D dibangun. Kamu dapat memilih salah satu dari tiga jalur suara ini:

- **ElevenLabs:** Memberikan intonasi yang paling ekspresif jika kamu menyimpan kunci API di variabel lingkungan `ELEVENLABS_API_KEY` atau memakai MCP ElevenLabs yang sudah terhubung. Kunci API tidak boleh masuk ke repositori.
- **Suara rekaman sendiri:** Rekam narasi bersih di ponsel atau mikrofon tanpa musik latar. Serahkan berkas WAV atau MP3 tersebut ke agent agar diselaraskan memakai `faster-whisper`.
- **Edge-TTS gratis:** Jalankan `templates/audio/tts_align.py --provider edge --lang id` jika kamu ingin mencoba seluruh alur tanpa biaya API.

Pada naskah bahasa Indonesia, istilah asing seperti `RPM` atau `gravity` terkadang terdengar kaku di mesin TTS. Agent bisa menulis ejaan fonetis pada berkas teks suara, lalu mengembalikan ejaan aslinya di `words_final.json` untuk teks subtitle. Sesudah itu, `templates/audio/master_mix.py` akan memotong tiap babak dengan presisi dan menambahkan musik latar yang otomatis mengecil saat narator berbicara. Skrip mixer juga akan memeriksa RMS suara narator supaya suara tidak mungkin bisu, lalu merapikan loudness ke `-12.8 LUFS`.

### Tahap 4 dan 5: Membangun scene 3D dan dua gerbang QA visual

Agent membangun scene dengan mengimpor modul dari `templates/blender/`. Setiap benda yang menempel di tubuh atau tangan diikat dengan `attach_child_of()`. Setiap dinding kaca diberi ketebalan `Solidify`, dan panah diagram dimatikan bayangannya (`visible_shadow = False`).

Agent tidak boleh memulai render penuh sebelum lulus dua pemeriksaan wajib berikut:

1. **Gerbang QA 1 (Lookdev dan close-up kontak 1:1):** Agent merender dua still `1080x1920` ditambah bidikan jarak dekat pada setiap sambungan fisik seperti tali pengikat dan pegangan tangan.
2. **Gerbang QA 2 (Papan 16 shot timeline):** Agent merender 16 frame kunci dari awal sampai akhir dengan motion blur asli. Semua still itu lalu digabung memakai `scripts/qa_gate.py sheet`.

Pada aplikasi agent yang mendukung subagent, papan gambar tersebut juga dikirim ke peninjau terpisah tanpa riwayat obrolan sebelumnya. Render penuh baru boleh berjalan setelah kedua gerbang dinyatakan bebas dari prop tembus, pantulan warna biru di subjek, dan kilau kotak lampu pada kaca.

### Tahap 6: Render penuh yang aman terhadap putus daya

Setiap frame ditulis sebagai gambar PNG terpisah dengan bendera `use_overwrite = False` dan `use_placeholder = False`. Apabila laptop mati atau proses berhenti di frame 700, perintah render ulang akan langsung melanjutkan ke frame 701.

Pada laptop ber-GPU tunggal (misalnya MacBook Apple Silicon atau laptop RTX 8 GB), jalankan satu proses render saja agar VRAM tidak penuh. Jika laptopmu tidak punya GPU khusus, kamu bisa memakai profil `eevee-calibrated` secara lokal. Pilihan lainnya adalah mengemas berkas `.blend` memakai `scripts/pack_for_colab.py` lalu merendernya di Google Colab lewat `templates/render/Blender53_Cycles_OptiX_Colab.ipynb`.

### Tahap 7: Menggabungkan video final dan Gerbang QA 3

Pada langkah terakhir, `templates/edit/compose_final.py` menggabungkan urutan PNG mentah, audio master `-12.8 LUFS`, subtitle karaoke Pillow, serta watermark opsional. Hasilnya langsung dikodekan menjadi MP4 H.264 High (`CRF 17`, `yuv420p`, `AAC 192k`) dalam satu generasi encode.

Begitu MP4 selesai dibuat, agent wajib menjalankan perintah berikut:

```bash
python3 scripts/qa_gate.py verify-mp4 --mp4 out/FINAL.mp4 --out-dir out/qa
```

Skrip tersebut mengecek resolusi, frame rate, nol frame hitam, nol frame beku, serta rentang loudness `-14.5` sampai `-11.5 LUFS`, lalu menyimpan papan kontak 16 frame dari MP4 beserta audio ekstrak `QA_decoded_audio.mp3`. Agent meninjau gambar dan audio itu lebih dulu. Setelah lolos, kamu tinggal menontonnya sekali pada kecepatan normal.

## 4. Menambahkan klip efek suara atau meme milik sendiri

Repositori ini tidak menyertakan klip meme pihak ketiga demi menghormati hak cipta. Bila kamu ingin memasang klip suara komedi lokal di jeda antarbabak, simpan berkas MP3 atau WAV milikmu di folder proyek pribadi di luar folder skill. Minta agent mendaftarkannya pada `sfx_events` dan menyalakan `"meme_drop": true` di `mix_plan.json`. Saat klip itu berbunyi, musik latar otomatis turun `-24 dB` supaya punchline terdengar jelas.

## 5. Penanganan masalah umum

- **Blender tidak terdeteksi di Windows atau macOS:** Isi variabel lingkungan `BLENDER_BIN` dengan jalur lengkap `blender.exe` atau `Blender`, lalu jalankan ulang `env_check.py`.
- **Render Cycles di Google Colab T4 gagal pada denoiser:** Pakai notebook `templates/render/Blender53_Cycles_OptiX_Colab.ipynb` bawaan repositori ini yang sudah memakai `OPENIMAGEDENOISE` (`RGB_ALBEDO_NORMAL`).
- **Ekspresi wajah rig karakter tidak bergerak saat render headless:** Pastikan setiap perintah CLI Blender menyertakan bendera `-y` (`blender -b -y ...`) agar driver Python rig tetap aktif.
- **Font subtitle tampak tipis di Linux:** Pasang paket `fonts-dejavu-core` atau masukkan jalur font tebal milikmu lewat argumen `--font`.
