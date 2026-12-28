# @daily.idea8 — Automatic Instagram Reels Publisher

Daily auto-posting at **8:00 AM**, **12:00 PM**, and **6:00 PM IST** (`cron: '30 2,6,12 * * *'` UTC) using **GitHub Actions** + **Official Meta Instagram Graph API v21.0**.

## Already Queued (Ready with Hindi Voice!)
1. `001-chai-vs-coffee` — ₹20 Chai vs ₹300 Café Coffee (83s)
2. `002-pvr-popcorn` — PVR INOX: ₹298 Ticket vs ₹153 Popcorn (68s)
3. `003-upi-phonepe` — UPI Free Hai… Toh PhonePe Ne ₹201 Cr Kaise Kamaya? (81s)
4. `004-zomato-500-order` — ₹500 Food Order Pe Restaurant Ko Kitna Bachta Hai? (77s)
5. `specs/005-quick-commerce-darkstores.json` — **15–20s** auto-built with Hindi voice
6. `specs/006-cod-rto-trap.json` — **15–20s** auto-built with Hindi voice

## One-Time Setup (3 Steps — Takes 5 Minutes)

### Step 1: Convert `@daily.idea8` to Business / Creator Account
- Instagram App → **Settings → Account type and tools → Switch to professional account** (Business or Creator)
- Connect it to a **Facebook Page** (required by Meta's official Reels Publishing API).

### Step 2: Get Your `IG_USER_ID` & Long-Lived `IG_ACCESS_TOKEN`
1. Go to [Meta for Developers](https://developers.facebook.com/) → create an App (type: **Business**).
2. Add **Instagram Graph API** product.
3. In **Graph API Explorer**, request permissions:
   - `instagram_basic`
   - `instagram_content_publish`
   - `pages_show_list`
   - `pages_read_engagement`
4. Exchange your short-lived token for a **60-day long-lived token** (or permanent System User token in Business Manager).
5. Find your **IG User ID**:
   ```
   GET /me/accounts?fields=instagram_business_account
   ```

### Step 3: Add Both Secrets in GitHub (NEVER paste tokens in chat!)
Open this repo on GitHub → **Settings → Secrets and variables → Actions → New repository secret**:
- `IG_USER_ID` → your Instagram Business/Creator Account numeric ID
- `IG_ACCESS_TOKEN` → your long-lived Meta Access Token

That's it! Click **Actions → Auto-Publish Instagram Reel → Run workflow** once to test, and from then on **every 8:00 AM, 12:00 PM & 6:00 PM IST** the next Reel auto-publishes straight to **`@daily.idea8`** and logs in [`posted.json`](posted.json)!

## Adding More 15–20s Reels
Drop a new JSON file into `queue/specs/` (copy `005-quick-commerce-darkstores.json`) — GitHub Actions automatically generates the **1080×1920 MP4 + Hindi voiceover + cover** and publishes it on the next scheduled slot.
