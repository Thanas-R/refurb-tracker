# MacBook refurb stock alert

Checks Apple refurbished pages every minute and emails you through Resend while a watched product is in stock. Each email includes the product name, color, price, and SKU.

## Deploy

Important: create a Cron Job, not a Web Service. The script is supposed to exit after each check.

1. Push this folder to GitHub.
2. In Render, choose **New > Blueprint** and select the repo.
3. Set `RESEND_API_KEY` and `ALERT_TO`.
4. Deploy, then click **Trigger Run** to test.

`ALERT_FROM` defaults to `onboarding@resend.dev`, which can only email the Resend account owner. Render cron jobs cost from $1/month.

## Local test

```powershell
pip install -r requirements.txt
$env:DRY_RUN="1"
python check.py
```

Add more product URLs to `products.json`. Resend's free plan has a daily sending limit.
