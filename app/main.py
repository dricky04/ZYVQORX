import asyncio
import logging
from datetime import datetime, timezone
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from app import config, storage
from app.providers.twelve_data import TwelveDataProvider
from app.strategy import evaluate

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("pocket-option-ai")

paused = False
account_mode = "DEMO"
last_signals: dict[str, datetime] = {}  # symbol -> last signal time (dedup)

def authorized(update: Update) -> bool:
    return bool(
        update.effective_user
        and config.ALLOWED_USER_ID
        and update.effective_user.id == config.ALLOWED_USER_ID
    )

async def deny(update: Update):
    if update.message:
        await update.message.reply_text("⛔ Accès refusé. Ce bot est privé.")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update):
        return await deny(update)
    await update.message.reply_text(
        "🤖 <b>POCKET OPTION AI</b> — Bot de signaux\n\n"
        f"Mode alerte : <b>{account_mode}</b>\n"
        "Marchés : Forex (OTC désactivé)\n\n"
        "<b>Commandes :</b>\n"
        "/dashboard — état\n"
        "/scan — analyse manuelle\n"
        "/signals — derniers signaux\n"
        "/performance — stats\n"
        "/pause /resume — contrôle\n"
        "/demo /real — étiquette d'alerte\n"
        "/help",
        parse_mode="HTML",
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update):
        return await deny(update)
    await update.message.reply_text(
        "/dashboard — état du bot\n"
        "/scan — forcer une analyse\n"
        "/signals — derniers signaux\n"
        "/performance — statistiques\n"
        "/history — historique\n"
        "/pause — suspendre les scans auto\n"
        "/resume — reprendre\n"
        "/demo — mode alerte DEMO\n"
        "/real — mode alerte REAL\n"
        "/forex — symboles configurés\n"
        "/otc — statut OTC"
    )

async def dashboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update):
        return await deny(update)
    await update.message.reply_text(
        f"📊 <b>POCKET OPTION AI</b>\n"
        f"Surveillance : <b>{'PAUSE' if paused else 'ACTIVE'}</b>\n"
        f"Mode alerte : <b>{account_mode}</b>\n"
        f"Source : <code>{config.MARKET_DATA_PROVIDER}</code>\n"
        f"Symboles : {', '.join(config.FOREX_SYMBOLS)}\n"
        f"Intervalle scan : {config.SCAN_INTERVAL_SECONDS}s\n"
        f"Score min : {config.MIN_SIGNAL_SCORE}\n"
        "Exécution de trades : <b>DÉSACTIVÉE</b>",
        parse_mode="HTML",
    )

async def _do_scan(context: ContextTypes.DEFAULT_TYPE | None = None, reply_to=None):
    """Core scan logic used by both manual /scan and background job."""
    global last_signals
    if paused:
        if reply_to:
            await reply_to.reply_text("⏸️ Surveillance en pause. Utilise /resume.")
        return

    if config.MARKET_DATA_PROVIDER != "twelve_data" or not config.TWELVE_DATA_API_KEY:
        msg = "Aucune source de prix configurée (Twelve Data)."
        if reply_to:
            await reply_to.reply_text(msg)
        return

    provider = TwelveDataProvider()
    found = []
    errors = []

    for symbol in config.FOREX_SYMBOLS:
        try:
            m1, m5 = await asyncio.gather(
                provider.candles(symbol, "1min"),
                provider.candles(symbol, "5min"),
            )
            sig = evaluate(symbol, "FOREX", m1, m5, config.MIN_SIGNAL_SCORE)
            if not sig:
                continue

            # Deduplication: skip if same symbol signaled in last 10 minutes
            now = datetime.now(timezone.utc)
            last = last_signals.get(symbol)
            if last and (now - last).total_seconds() < 600:
                continue

            row = {
                "symbol": sig.symbol,
                "market": sig.market,
                "direction": sig.direction,
                "score": sig.score,
                "timeframe": sig.timeframe,
                "expiry_minutes": sig.expiry_minutes,
                "entry_price": sig.entry_price,
            }
            sid = storage.save_signal(row)
            last_signals[symbol] = now
            found.append((sid, sig))
        except Exception as exc:
            log.exception("Scan failed for %s", symbol)
            errors.append(f"{symbol}: {str(exc)[:100]}")

    if found:
        for sid, sig in found:
            text = (
                f"🔔 <b>SIGNAL #{sid} — {sig.direction}</b>\n"
                f"Actif : <code>{sig.symbol}</code> (FOREX)\n"
                f"Score : <b>{sig.score}/100</b>\n"
                f"Prix source : {sig.entry_price:.5f}\n"
                f"Timeframe : {sig.timeframe}\n"
                f"Expiration test : {sig.expiry_minutes} min\n"
                f"Mode : {account_mode}\n"
                f"Confirmations : {', '.join(sig.reasons)}\n\n"
                "⚠️ Signal indicatif. Vérifie le graphique Pocket Option avant toute décision."
            )
            if reply_to:
                await reply_to.reply_text(text, parse_mode="HTML")
            else:
                # Background: send to allowed user
                if config.ALLOWED_USER_ID:
                    await context.bot.send_message(
                        chat_id=config.ALLOWED_USER_ID, text=text, parse_mode="HTML"
                    )
    elif reply_to:
        msg = "Aucun signal ne satisfait les filtres pour le moment."
        if errors:
            msg += "\n\nErreurs : " + "; ".join(errors)
        await reply_to.reply_text(msg)

async def scan(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update):
        return await deny(update)
    await update.message.reply_text("🔍 Analyse en cours...")
    await _do_scan(context, update.message)

async def signals(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update):
        return await deny(update)
    rows = storage.recent_signals(10)
    if not rows:
        return await update.message.reply_text("Aucun signal enregistré.")
    lines = [
        f"#{r['id']} {r['symbol']} {r['direction']} — {r['score']}/100 — {r['status']}"
        for r in rows
    ]
    await update.message.reply_text("📌 <b>DERNIERS SIGNAUX</b>\n" + "\n".join(lines), parse_mode="HTML")

async def history(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await signals(update, context)

async def performance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update):
        return await deny(update)
    s = storage.stats()
    total = s.get("total") or 0
    wins = s.get("wins") or 0
    losses = s.get("losses") or 0
    rate = f"{(wins / total * 100):.1f}%" if total else "N/A"
    await update.message.reply_text(
        f"📈 <b>STATISTIQUES</b>\n"
        f"Signaux évalués : {total}\n"
        f"Gagnants : {wins}\n"
        f"Perdants : {losses}\n"
        f"Taux : {rate}\n\n"
        "Les résultats ne sont pas encore automatiquement vérifiés.",
        parse_mode="HTML",
    )

async def set_demo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global account_mode
    if not authorized(update):
        return await deny(update)
    account_mode = "DEMO"
    await update.message.reply_text("✅ Mode DEMO sélectionné. Alertes uniquement.")


async def win_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update):
        return await deny(update)
    if not context.args:
        return await update.message.reply_text("Usage : /win <id_signal>")
    try:
        sid = int(context.args[0])
        ok = storage.mark_outcome(sid, "WIN")
        if ok:
            await update.message.reply_text(f"✅ Signal #{sid} marqué WIN")
        else:
            await update.message.reply_text("Signal introuvable.")
    except Exception as e:
        await update.message.reply_text(f"Erreur : {e}")

async def loss_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update):
        return await deny(update)
    if not context.args:
        return await update.message.reply_text("Usage : /loss <id_signal>")
    try:
        sid = int(context.args[0])
        ok = storage.mark_outcome(sid, "LOSS")
        if ok:
            await update.message.reply_text(f"❌ Signal #{sid} marqué LOSS")
        else:
            await update.message.reply_text("Signal introuvable.")
    except Exception as e:
        await update.message.reply_text(f"Erreur : {e}")

async def set_real(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global account_mode
    if not authorized(update):
        return await deny(update)
    account_mode = "REAL"
    await update.message.reply_text(
        "⚠️ Mode REAL sélectionné.\n"
        "Les alertes sont étiquetées pour ton compte réel.\n"
        "Aucune connexion ni transaction n'est effectuée. Vérifie chaque signal toi-même."
    )

async def pause(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global paused
    if not authorized(update):
        return await deny(update)
    paused = True
    await update.message.reply_text("⏸️ Surveillance suspendue.")

async def resume(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global paused
    if not authorized(update):
        return await deny(update)
    paused = False
    await update.message.reply_text("▶️ Surveillance reprise.")

async def forex(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update):
        return await deny(update)
    await update.message.reply_text(
        f"Forex : {', '.join(config.FOREX_SYMBOLS)}\nSource : {config.MARKET_DATA_PROVIDER}"
    )

async def otc(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update):
        return await deny(update)
    await update.message.reply_text(
        "OTC : désactivé (aucun fournisseur de données OTC fiable configuré)."
    )

async def background_scan(context: ContextTypes.DEFAULT_TYPE):
    """Job périodique de scan automatique."""
    if not paused:
        log.info("Background scan started")
        await _do_scan(context)

def main():
    if not config.BOT_TOKEN:
        raise SystemExit("Missing TELEGRAM_BOT_TOKEN. Configure .env")
    if not config.ALLOWED_USER_ID:
        raise SystemExit("Missing TELEGRAM_ALLOWED_USER_ID. Configure .env")

    storage.init_db()

    app = Application.builder().token(config.BOT_TOKEN).build()

    handlers = [
        ("start", start),
        ("help", help_cmd),
        ("dashboard", dashboard),
        ("scan", scan),
        ("signals", signals),
        ("history", history),
        ("performance", performance),
        ("demo", set_demo),
        ("real", set_real),
        ("pause", pause),
        ("resume", resume),
        ("forex", forex),
        ("otc", otc),
    ]
    for command, callback in handlers:
        app.add_handler(CommandHandler(command, callback))

    # Scan automatique en arrière-plan
    if config.MARKET_DATA_PROVIDER == "twelve_data":
        app.job_queue.run_repeating(
            background_scan,
            interval=config.SCAN_INTERVAL_SECONDS,
            first=10,
            name="auto_scan",
        )
        log.info("Auto-scan scheduled every %ss", config.SCAN_INTERVAL_SECONDS)

    log.info("Pocket Option AI Telegram Bot starting in polling mode")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
