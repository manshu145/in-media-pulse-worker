name: India Media Pulse (15-Min Cron)

on:
  schedule:
    # Runs every 15 minutes — 100% Unlimited Free on a Public GitHub Repository!
    - cron: '*/15 * * * *'
  workflow_dispatch:

jobs:
  run-pulse:
    runs-on: ubuntu-latest
    timeout-minutes: 8

    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Set up Python 3.11
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Install lightweight dependencies
        run: |
          pip install --quiet "httpx[http2]" beautifulsoup4 lxml rapidfuzz supabase

      - name: Run Media Pulse, SerpApi P1 Intel & 10-Point X-Ray
        env:
          OWN_SITE_NAME: ${{ secrets.OWN_SITE_NAME }}
          OWN_SITE_DOMAIN: ${{ secrets.OWN_SITE_DOMAIN }}
          OWN_YT_HANDLE: ${{ secrets.OWN_YT_HANDLE }}
          SUPABASE_URL: ${{ secrets.SUPABASE_URL }}
          SUPABASE_SERVICE_KEY: ${{ secrets.SUPABASE_SERVICE_KEY }}
          YOUTUBE_API_KEY: ${{ secrets.YOUTUBE_API_KEY }}
          SERPAPI_KEY: ${{ secrets.SERPAPI_KEY }}
          TELEGRAM_BOT_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}
          TELEGRAM_CHAT_ID: ${{ secrets.TELEGRAM_CHAT_ID }}
          PSI_API_KEY: ${{ secrets.PSI_API_KEY }}
        run: python3 newsroom_pulse_spider.py
