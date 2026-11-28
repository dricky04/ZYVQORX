import asyncio
import logging
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from app import config, storage
from app.providers.twelve_data import TwelveDataProvider

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("pocket-option-ai")
paused = False
account_mode = "DEMO"

def authorized(update: Update) -> bool:
    return bool(update.effective_user and config.ALLOWED_USER_ID and
                update.effective_user.id == config.ALLOWED_USER_ID)

async def deny(update: Update):
    if update.message:
        await update.message.reply_text("Accès refusé. Ce bot est privé.")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update): return await deny(update)
    await update.message.reply_text(
        "🤖 POCKET OPTION AI — Bot de signaux\n\n"
        "Mode : DEMO (étiquetage des alertes uniquement)\n"
        "Marchés : Forex + OTC (OTC désactivé sans flux de données fiable)\n\n"
        "Commandes : /dashboard /scan /signals /forex /otc /demo /real "
        "/performance /history /pause /resume /help"
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update): return await deny(update)
    await update.message.reply_text(
        "/dashboard — état du bot\n/scan — analyse Forex si une source est configurée\n"
        "/signals — derniers signaux\n/forex — état Forex\n/otc — état OTC\n"
        "/demo — étiqueter les alertes DEMO\n/real — étiqueter les alertes REAL\n"
        "/performance — statistiques enregistrées\n/history — historique\n"
        "/pause — suspendre les scans\n/resume — reprendre"
    )

async def dashboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update): return await deny(update)
    source = config.MARKET_DATA_PROVIDER
    await update.message.reply_text(
        f"📊 POCKET OPTION AI\nSurveillance : {'PAUSE' if paused else 'ACTIVE'}\n"
        f"Mode d'alerte : {account_mode}\nSource de données : {source}\n"
        f"Forex : {', '.join(config.FOREX_SYMBOLS)}\n"
        f"OTC : {'ACTIVÉ' if config.ENABLE_OTC else 'DÉSACTIVÉ — flux non configuré'}\n"
        "Exécution de transactions : DÉSACTIVÉE"
    )

async def scan(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update): return await deny(update)
    if paused:
        return await update.message.reply_text("Surveillance en pause. Utilise /resume.")
    if config.MARKET_DATA_PROVIDER != "twelve_data":
        return await update.message.reply_text(
            "Aucune source de prix configurée. Configure un fournisseur de données en lecture seule. "
            "Aucun signal ne sera inventé."
        )
    provider = TwelveDataProvider()
    found = []
    errors = []
    for symbol in config.FOREX_SYMBOLS:
        try:
            m1, m5 = await asyncio.gather(provider.candles(symbol, "1min"),
                                          provider.candles(symbol, "5min"))
            from app.strategy import evaluate
            sig = evaluate(symbol, "FOREX", m1, m5, config.MIN_SIGNAL_SCORE)
            if sig:
                row = {"symbol": sig.symbol, "market": sig.market, "direction": sig.direction,
                       "score": sig.score, "timeframe": sig.timeframe,
                       "expiry_minutes": sig.expiry_minutes, "entry_price": sig.entry_price}
                sid = storage.save_signal(row)
                found.append((sid, sig))
        except Exception as exc:
            log.exception("Scan failed for %s", symbol)
            errors.append(f"{symbol}: {str(exc)[:120]}")
    if found:
        for sid, sig in found:
            await update.message.reply_text(
                f"🔔 SIGNAL #{sid} — {sig.direction}\n"
                f"Actif : {sig.symbol} (FOREX)\nScore technique : {sig.score}/100\n"
                f"Prix source : {sig.entry_price}\nTimeframe : {sig.timeframe}\n"
                f"Expiration de test : {sig.expiry_minutes} min\n"
                f"Mode d'alerte : {account_mode}\n"
                f"Confirmations : {', '.join(sig.reasons)}\n\n"
                "Signal indicatif, vérifie le graphique et le prix Pocket Option avant toute décision."
            )
    else:
        msg = "Aucun signal ne satisfait les filtres pour le moment."
        if errors: msg += "\nErreurs de données : " + "; ".join(errors)
        await update.message.reply_text(msg)

async def signals(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update): return await deny(update)
    rows = storage.recent_signals(10)
    if not rows: return await update.message.reply_text("Aucun signal enregistré.")
    lines = [f"#{r['id']} {r['symbol']} {r['direction']} — {r['score']}/100 — {r['status']}" for r in rows]
    await update.message.reply_text("📌 DERNIERS SIGNAUX\n" + "\n".join(lines))

async def history(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await signals(update, context)

async def performance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update): return await deny(update)
    s = storage.stats()
    await update.message.reply_text(
        f"📈 STATISTIQUES\nSignaux évalués : {s['total'] or 0}\n"
        f"Gagnants confirmés : {s['wins'] or 0}\nPerdants confirmés : {s['losses'] or 0}\n"
        "Les résultats ne sont pas encore automatiquement vérifiés. Pas de taux de réussite calculé."
    )

async def set_demo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global account_mode
    if not authorized(update): return await deny(update)
    account_mode = "DEMO"
    await update.message.reply_text("Mode DEMO sélectionné. Alertes uniquement.")

async def set_real(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global account_mode
    if not authorized(update): return await deny(update)
    account_mode = "REAL"
    await update.message.reply_text(
        "Mode REAL sélectionné : les alertes sont étiquetées pour ton compte réel. "
        "Aucune connexion au compte ni transaction n'est effectuée. Vérifie chaque signal toi-même."
    )

async def pause(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global paused
    if not authorized(update): return await deny(update)
    paused = True
    await update.message.reply_text("Surveillance suspendue.")

async def resume(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global paused
    if not authorized(update): return await deny(update)
    paused = False
    await update.message.reply_text("Surveillance reprise.")

async def forex(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update): return await deny(update)
    await update.message.reply_text(f"Forex configuré : {', '.join(config.FOREX_SYMBOLS)}. Source : {config.MARKET_DATA_PROVIDER}.")

async def otc(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update): return await deny(update)
    await update.message.reply_text(
        "OTC : intégration en attente d'un fournisseur de données OTC en lecture seule. "
        "Le bot ne produira pas de faux signaux OTC."
    )

def main():
    if not config.BOT_TOKEN:
        raise SystemExit("Missing TELEGRAM_BOT_TOKEN. Copy .env.example to .env and configure it.")
    if not config.ALLOWED_USER_ID:
        raise SystemExit("Missing TELEGRAM_ALLOWED_USER_ID. Configure your numeric Telegram user ID.")
    storage.init_db()
    app = Application.builder().token(config.BOT_TOKEN).build()
    handlers = [
        ("start", start), ("help", help_cmd), ("dashboard", dashboard),
        ("scan", scan), ("signals", signals), ("history", history),
        ("performance", performance), ("demo", set_demo), ("real", set_real),
        ("pause", pause), ("resume", resume), ("forex", forex), ("otc", otc)
    ]
    for command, callback in handlers:
        app.add_handler(CommandHandler(command, callback))
    log.info("Pocket Option AI Telegram Bot starting in polling mode")
    app.run_polling()

if __name__ == "__main__":
    main()
