# Twitter Scraper (X)

Script Python untuk mengambil tweet berdasarkan keyword menggunakan [twikit](https://github.com/d60/twikit), dengan rotasi beberapa akun (cookies).

## Setup

```bash
pip install -r requirements.txt
copy config.example.json config.json
```

Edit `config.json`: isi `auth_token` dan `ct0` dari browser (DevTools → Application → Cookies untuk `x.com`). Jangan commit `config.json`.

## Menjalankan

```bash
python scraping.py
```

Hasil disimpan di folder `hasil_scraping/` (CSV dan JSON).

## Konfigurasi

| Field | Keterangan |
|-------|------------|
| `cookies_list` | Daftar akun (auth_token + ct0) |
| `keywords` | Keyword pencarian (OR) |
| `target_tweets` | Jumlah tweet target |
| `tweets_per_account` | Kuota per akun sebelum rotasi |
| `delay_between_requests` | Jeda antar request (detik) |
