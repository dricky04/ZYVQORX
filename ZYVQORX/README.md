# Pocket Option AI — Telegram signal bot (starter v1)

A private Telegram bot for **read-only market analysis and alerts**. It does not log in to Pocket Option, place trades, or handle broker credentials.

## Current scope

- Telegram commands and private-user allowlist.
- Forex candle adapter for Twelve Data (external read-only source).
- Technical indicators: EMA 9/21, RSI 14, MACD 12/26/9, Bollinger 20/2, ADX 14, ATR 14.
- M1 entry analysis with M5 trend confirmation.
- CALL / PUT filtering and SQLite signal history.
- DEMO / REAL are alert labels only. REAL does not connect to or trade a real account.
- OTC is deliberately disabled until a reliable, permitted read-only OTC feed is selected.
- No Martingale, no order execution, no credentials/session cookies.

## Important limitations

Pocket Option does not provide a public, documented developer trading API in the sources reviewed for this project. Do not use unofficial session-token/SSID extraction, browser automation, or give broker credentials to a third party. External Forex candles may differ from Pocket Option quotes. OTC prices are platform-specific and must not be inferred from ordinary Forex feeds.

Signals are experimental technical filters, not investment advice or guaranteed predictions. Backtest and paper-test before considering any real-money decision.

## Run locally or on a cloud host

1. Create a Telegram bot with `@BotFather` and copy its token.
2. Find your numeric Telegram user ID using a trusted Telegram ID utility/bot.
3. Copy `.env.example` to `.env`.
4. Fill in `TELEGRAM_BOT_TOKEN` and `TELEGRAM_ALLOWED_USER_ID`.
5. Install Python 3.12+, then run:

   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   python -m app.main
   ```

   On Windows PowerShell activate with `.venv\\Scripts\\Activate.ps1`.

6. Open your bot in Telegram and send `/start`.

## Enable Forex candle data

- Obtain your own API key from Twelve Data.
- Set `MARKET_DATA_PROVIDER=twelve_data` and `TWELVE_DATA_API_KEY=...` in `.env`.
- Set symbols supported by your Twelve Data plan in `FOREX_SYMBOLS`.
- Restart the app and run `/scan`.

The adapter requests 1-minute and 5-minute candles. Check your provider's rate limits and pricing. The current `/scan` command is manual; continuous scheduling and candle-close deduplication are planned for the next development stage.

## OTC

`ENABLE_OTC=false` by default. The `/otc` command explains the current status. Do not enable OTC until an actual, permitted read-only provider has been selected and its timestamps, candle format, and price alignment have been validated against the Pocket Option chart.

## Commands

`/start`, `/dashboard`, `/scan`, `/signals`, `/forex`, `/otc`, `/demo`, `/real`, `/performance`, `/history`, `/pause`, `/resume`, `/help`.

## Next development milestones

1. Validate live Forex data and provider rate limits.
2. Add a verified OTC read-only adapter.
3. Add background scanning, duplicate-signal prevention, and Telegram alert routing.
4. Add outcome tracking against source candles, including expiry price and tie handling.
5. Run historical backtests and forward paper tests; publish performance with sample size and drawdown.
6. Add a web dashboard only after the signal engine is validated.

## Security

- Never commit `.env`.
- Never share your Telegram bot token.
- Keep the allowlist enabled.
- Do not paste Pocket Option passwords, OTPs, SSIDs, cookies, or session tokens into this project.
