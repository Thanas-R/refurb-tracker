# MacBook refurb stock alert

Live at https://refurb-tracker.onrender.com

Runs as a free Render Web Service and checks all watched Apple refurbished pages every 30 seconds. It emails you through Resend while a watched product is in stock. Each email includes the product name, color, price, and SKU.

## Deploy

1. Push this folder to GitHub.
2. In Render, choose **New > Blueprint** and select the repo.
3. Set `RESEND_API_KEY` and `ALERT_TO`.
4. Deploy. The service should stay live at `/health`.

If you already created the web service, change its Start Command to `python app.py` and redeploy.

`ALERT_FROM` defaults to `onboarding@resend.dev`, which can only email the Resend account owner.

Render free web services sleep after 15 minutes without traffic. The app pings its own `/health` every 5 minutes, and GitHub Actions pings it every 5 minutes from outside. This keeps the service awake and wakes it if Render sleeps.

## Local test

```powershell
pip install -r requirements.txt
$env:DRY_RUN="1"
python check.py
```

Add more product URLs to `products.json`. Resend's free plan has a daily sending limit.
