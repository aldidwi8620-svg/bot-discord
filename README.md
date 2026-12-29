# Bot Discord (Nilou)

Bot Discord berbasis Python (`discord.py`) untuk manajemen server, moderasi otomatis, dan pengelolaan voice channel menggunakan **Slash Commands**.

## Fitur Utama

- **Temporary Voice Channel** — Membuat voice channel sementara lewat `/createvc` yang otomatis terhapus saat kosong.
- **Auto-AFK Move** — Memindahkan member yang *server mute* atau *self-mute* terlalu lama ke channel AFK (default 2 menit).
- **Anti-Spam Voice Channel** — Memberi timeout otomatis jika member keluar-masuk voice channel melebihi batas dalam rentang waktu tertentu.
- **Moderasi Server** — Mendukung `/server lockdown`, `/server unlock` (dengan daftar pengecualian), `/timeout`, `/timeoutcategory`, dan `/modlog`.
- **Utilitas & Manajemen VC** — Mendukung `/moveall`, `/disconnectall`, `/summon`, `/userinfo`, dan `/help`.
- **Konfigurasi Aman** — Token bot dan seluruh ID channel diatur lewat environment variable (`.env`), tidak ditanam di dalam kode.

## Struktur Proyek

```text
bot-discord/
├── cogs/
│   ├── __init__.py
│   ├── moderation.py   # /server lockdown, /server unlock, /timeout, /timeoutcategory, /modlog
│   ├── utility.py      # /userinfo, /help
│   └── voice.py        # /createvc, /moveall, /disconnectall, /summon, auto-AFK, anti-spam VC
├── .env.example        # Template konfigurasi environment variable
├── .gitignore
├── config.py           # Loader konfigurasi dari .env
├── main.py             # Entry point bot
├── requirements.txt    # Daftar dependensi Python
└── README.md
```

## Daftar Slash Command

| Command | Deskripsi | Izin |
| :--- | :--- | :--- |
| `/createvc [nama]` | Membuat voice channel sementara di kategori yang ditentukan | Semua member |
| `/moveall <dari_channel> <ke_channel>` | Memindahkan semua member antar voice channel | `Move Members` |
| `/disconnectall <channel> [reason]` | Mengeluarkan semua member dari voice channel | `Move Members` |
| `/summon <voice_channel> <target> [pesan]` | Mengirim undangan ke member atau role untuk bergabung ke VC | `Mention Everyone` |
| `/server lockdown` | Mengunci semua channel teks di server | `Administrator` |
| `/server unlock` | Membuka semua channel teks kecuali daftar pengecualian | `Administrator` |
| `/timeout <user> <seconds>` | Memberikan timeout kepada satu member | `Moderate Members` |
| `/timeoutcategory <category> <seconds> [reason]` | Memberikan timeout ke semua member di dalam kategori | `Moderate Members` |
| `/modlog <member>` | Melihat riwayat moderasi seorang member dari log channel | `Moderate Members` |
| `/userinfo <member>` | Mengirim detail informasi member ke channel log | Semua member |
| `/help` | Menampilkan daftar perintah dan konfigurasi sistem otomatis | Semua member |

## Instalasi & Menjalankan Bot

1. **Clone repository**
   ```bash
   git clone https://github.com/aldidwiryanto/bot-discord.git
   cd bot-discord
   ```

2. **Buat virtual environment & install dependensi**
   ```bash
   python -m venv .venv
   # Windows (PowerShell)
   .venv\Scripts\Activate.ps1
   # Linux / macOS
   source .venv/bin/activate

   pip install -r requirements.txt
   ```

3. **Siapkan file `.env`**
   ```bash
   cp .env.example .env
   ```
   Buka `.env` lalu isi `DISCORD_TOKEN` dan seluruh ID channel/kategori server kamu.

4. **Aktifkan Intents di Discord Developer Portal**
   Buka **Applications → Bot → Privileged Gateway Intents**, lalu aktifkan **Server Members Intent**.

5. **Jalankan bot**
   ```bash
   python main.py
   ```

## Konfigurasi Environment Variable

| Variabel | Default | Keterangan |
| :--- | :--- | :--- |
| `DISCORD_TOKEN` | *(wajib)* | Token bot dari Discord Developer Portal |
| `COMMAND_PREFIX` | `!` | Prefix cadangan untuk command teks |
| `TEMP_VC_CATEGORY_ID` | `0` | ID kategori tempat `/createvc` dibuat |
| `AFK_CHANNEL_ID` | `0` | ID voice channel AFK untuk auto-move |
| `MUTE_MOVE_DELAY` | `120` | Durasi mute/self-mute sebelum dipindahkan (detik) |
| `VC_SPAM_THRESHOLD` | `4` | Batas perpindahan VC sebelum timeout otomatis |
| `VC_SPAM_RESET_SECONDS` | `120` | Waktu reset hitungan anti-spam (detik) |
| `VC_SPAM_TIMEOUT_SECONDS` | `120` | Durasi timeout anti-spam (detik) |
| `WARNING_LOG_CHANNEL_ID` | `0` | ID channel log timeout & `/modlog` |
| `VOICE_LOG_CHANNEL_ID` | `0` | ID channel log `/moveall`, `/disconnectall`, `/summon`, & auto-move |
| `USERINFO_LOG_CHANNEL_ID` | `0` | ID channel log `/userinfo` |
| `LOCKDOWN_LOG_CHANNEL_ID` | `0` | ID channel log `/server lockdown` & `/server unlock` |
| `UNLOCK_EXCLUSION_IDS` | *(kosong)* | Daftar ID channel/kategori yang dilewati saat `/server unlock` (dipisah koma) |

## Catatan Keamanan

Jangan pernah meng-upload file `.env` atau menuliskan token bot langsung di dalam kode sumber. Jika token pernah ter-commit ke repository publik, segera lakukan **Reset Token** di Discord Developer Portal.
