import asyncio
import csv
import json
import sys
from datetime import datetime
from pathlib import Path
from twikit import Client
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(message)s',
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

CONFIG_PATH = Path(__file__).parent / "config.json"


def load_config():
    if not CONFIG_PATH.exists():
        logger.error(
            "config.json tidak ditemukan. Salin config.example.json ke config.json lalu isi cookies."
        )
        sys.exit(1)
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


_cfg = load_config()
COOKIES_LIST = _cfg["cookies_list"]
KEYWORDS = _cfg["keywords"]
TARGET_TWEETS = _cfg["target_tweets"]
TWEETS_PER_ACCOUNT = _cfg["tweets_per_account"]
DELAY_BETWEEN_REQUESTS = _cfg["delay_between_requests"]
MAX_TWEETS_PER_REQUEST = _cfg["max_tweets_per_request"]
MAX_RETRY_ON_DUPLICATE = _cfg["max_retry_on_duplicate"]

OUTPUT_DIR = Path("hasil_scraping")
OUTPUT_DIR.mkdir(exist_ok=True)

all_tweets = []
seen_tweet_ids = set()
current_account_idx = 0


def extract_tweet_data(tweet):
    """Ekstrak data dari tweet"""
    try:
        return {
            'tweet_id': tweet.id,
            'username': tweet.user.screen_name,
            'nama_lengkap': tweet.user.name,
            'waktu': str(tweet.created_at),
            'isi_tweet': tweet.text.replace('\n', ' '),
            'likes': tweet.favorite_count,
            'retweets': tweet.retweet_count,
            'replies': tweet.reply_count,
            'link': f"https://twitter.com/{tweet.user.screen_name}/status/{tweet.id}",
            'verified': tweet.user.verified,
            'followers': tweet.user.followers_count
        }
    except Exception as e:
        logger.error(f"Error extract: {e}")
        return None


async def login_account(account_idx):
    """Login ke akun Twitter"""
    try:
        account = COOKIES_LIST[account_idx]
        logger.info(f"🔑 Login akun #{account_idx + 1}...")
        
        client = Client('en-US')
        client.set_cookies({
            'auth_token': account['auth_token'],
            'ct0': account['ct0']
        })
        
        logger.info(f"✅ Login berhasil (akun #{account_idx + 1})")
        return client
    except Exception as e:
        logger.error(f"❌ Login gagal: {e}")
        return None


async def scrape_with_account(client, account_idx, target_for_this_account):
    """Scraping menggunakan 1 akun sampai dapat target"""
    global all_tweets, seen_tweet_ids
    
    logger.info(f"\n{'='*60}")
    logger.info(f"📥 SCRAPING DENGAN AKUN #{account_idx + 1}")
    logger.info(f"Target: {target_for_this_account} tweets")
    logger.info(f"{'='*60}\n")
    
    query = " OR ".join(KEYWORDS)
    account_tweets = 0
    consecutive_no_new = 0  # Counter untuk duplikat berturut-turut
    
    while account_tweets < target_for_this_account:
        # Safety check: kalau 5x berturut-turut nggak dapat baru, stop
        if consecutive_no_new >= MAX_RETRY_ON_DUPLICATE:
            logger.warning(f"⚠️ {MAX_RETRY_ON_DUPLICATE}x berturut-turut dapat duplikat semua. Switch akun.")
            break
        
        try:
            logger.info(f"📡 Request... (Progress akun ini: {account_tweets}/{target_for_this_account})")
            
            # Search tweets
            tweets = await client.search_tweet(query, product='Latest', count=MAX_TWEETS_PER_REQUEST)
            
            if not tweets:
                logger.warning("⚠️ Tidak dapat tweets, retry...")
                await asyncio.sleep(10)
                continue
            
            # Process tweets
            new_count = 0
            for tweet in tweets:
                tweet_id = tweet.id
                
                # Skip duplikat
                if tweet_id in seen_tweet_ids:
                    continue
                
                # Extract data
                data = extract_tweet_data(tweet)
                if data:
                    data['scraped_by'] = f"Account_{account_idx + 1}"
                    all_tweets.append(data)
                    seen_tweet_ids.add(tweet_id)
                    account_tweets += 1
                    new_count += 1
                
                # Stop kalau sudah cukup
                if account_tweets >= target_for_this_account:
                    break
            
            # Log hasil
            logger.info(f"✅ Dapat {new_count} tweet baru (Total: {len(all_tweets)}/{TARGET_TWEETS})")
            
            # Update counter duplikat berturut-turut
            if new_count == 0:
                consecutive_no_new += 1
                logger.warning(f"⚠️ Semua duplikat ({consecutive_no_new}/{MAX_RETRY_ON_DUPLICATE})")
                await asyncio.sleep(15)  # Tunggu lebih lama
            else:
                consecutive_no_new = 0  # Reset counter
            
            # Cek apakah overall target sudah tercapai
            if len(all_tweets) >= TARGET_TWEETS:
                logger.info(f"🎉 TARGET GLOBAL TERCAPAI! Total: {len(all_tweets)} tweets")
                return True
            
            # Delay
            logger.info(f"⏳ Delay {DELAY_BETWEEN_REQUESTS} detik...\n")
            await asyncio.sleep(DELAY_BETWEEN_REQUESTS)
            
        except Exception as e:
            logger.error(f"❌ Error: {e}")
            await asyncio.sleep(10)
    
    logger.info(f"✅ Akun #{account_idx + 1} selesai: {account_tweets} tweets")
    return False


def save_results():
    """Simpan hasil ke CSV dan JSON"""
    if not all_tweets:
        logger.warning("⚠️ Tidak ada data untuk disimpan")
        return
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    
    # Save CSV
    csv_file = OUTPUT_DIR / f"tweets_{len(all_tweets)}_tweets_{timestamp}.csv"
    try:
        with open(csv_file, 'w', newline='', encoding='utf-8') as f:
            if all_tweets:
                writer = csv.DictWriter(f, fieldnames=all_tweets[0].keys())
                writer.writeheader()
                writer.writerows(all_tweets)
        logger.info(f"💾 CSV saved: {csv_file}")
    except Exception as e:
        logger.error(f"❌ Error save CSV: {e}")
    
    # Save JSON
    json_file = OUTPUT_DIR / f"tweets_{len(all_tweets)}_tweets_{timestamp}.json"
    try:
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(all_tweets, f, indent=2, ensure_ascii=False)
        logger.info(f"💾 JSON saved: {json_file}")
    except Exception as e:
        logger.error(f"❌ Error save JSON: {e}")


def print_statistics():
    """Tampilkan statistik"""
    if not all_tweets:
        return
    
    logger.info(f"\n{'='*60}")
    logger.info("📊 STATISTIK")
    logger.info(f"{'='*60}")
    logger.info(f"Total tweets: {len(all_tweets)}")
    
    # Per akun
    from collections import Counter
    accounts = Counter(t['scraped_by'] for t in all_tweets)
    for acc, count in accounts.items():
        pct = (count / len(all_tweets)) * 100
        logger.info(f"{acc}: {count} tweets ({pct:.1f}%)")
    
    # Engagement
    total_likes = sum(t['likes'] for t in all_tweets)
    total_rts = sum(t['retweets'] for t in all_tweets)
    logger.info(f"\nTotal likes: {total_likes:,}")
    logger.info(f"Total retweets: {total_rts:,}")
    logger.info(f"Rata-rata likes: {total_likes/len(all_tweets):.2f}")
    logger.info(f"Rata-rata retweets: {total_rts/len(all_tweets):.2f}")
    logger.info(f"{'='*60}\n")


async def main():
    """Main function"""
    logger.info("\n" + "="*60)
    logger.info("🐦 TWITTER SCRAPER - SIMPLE VERSION")
    logger.info(f"Target: {TARGET_TWEETS} tweets")
    logger.info(f"Keywords: {', '.join(KEYWORDS)}")
    logger.info("="*60 + "\n")
    
    # Loop melalui akun-akun
    for account_idx in range(len(COOKIES_LIST)):
        # Login
        client = await login_account(account_idx)
        if not client:
            logger.error(f"Skip akun #{account_idx + 1}")
            continue
        
        # Hitung target untuk akun ini
        remaining = TARGET_TWEETS - len(all_tweets)
        target_for_account = min(TWEETS_PER_ACCOUNT, remaining)
        
        if target_for_account <= 0:
            logger.info("🎉 Target sudah tercapai!")
            break
        
        # Scraping
        done = await scrape_with_account(client, account_idx, target_for_account)
        
        if done:
            break
        
        # Istirahat sebelum ganti akun
        if account_idx < len(COOKIES_LIST) - 1:
            logger.info("💤 Istirahat 30 detik sebelum ganti akun...\n")
            await asyncio.sleep(30)
    
    # Trim jika lebih dari target
    if len(all_tweets) > TARGET_TWEETS:
        all_tweets[:] = all_tweets[:TARGET_TWEETS]
    
    # Simpan hasil
    logger.info("\n" + "="*60)
    logger.info("💾 MENYIMPAN HASIL...")
    logger.info("="*60 + "\n")
    
    save_results()
    print_statistics()
    
    logger.info("="*60)
    logger.info("✅ SCRAPING SELESAI!")
    logger.info("="*60)


if __name__ == "__main__":
    asyncio.run(main())