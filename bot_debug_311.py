import logging
import csv
import os
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
    ContextTypes,
    ConversationHandler,
)

# Логирование
logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.DEBUG,
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

# Состояния
WALLET_TYPE, WALLET_ADDRESS, INTERESTS, TESTER_Q1, TESTER_Q2 = range(5)

# Данные
BOT_TOKEN = os.getenv("BOT_TOKEN")  # токен берём из переменных окружения
ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID", "8300496105")

USERS_FILE = "users.csv"

# Опции
WALLET_OPTIONS = ["MetaMask", "Trust Wallet", "Phantom", "Other"]
INTEREST_OPTIONS = ["DeFi", "NFT", "Airdrops", "Trading", "Other"]

# start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    keyboard = [
        [InlineKeyboardButton("🚀 Join Survey", callback_data="start_survey")],
        [InlineKeyboardButton("🧪 Become a Tester", callback_data="start_tester")]
    ]
    await update.message.reply_text(
        "🔥 <b>Welcome to the Crypto Squad</b> 🔥\n\n"
        "We are a <b>private community</b> of top builders working on insane projects "
        "and building our own platform.\n\n"
        "Choose an option:",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return ConversationHandler.END

# --- Survey flow ---
async def start_survey(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    keyboard = [[InlineKeyboardButton(w, callback_data=f"wallet_{w}")]
                for w in WALLET_OPTIONS]
    await query.edit_message_text(
        "💳 <b>Step 1/3: Wallet</b>\n\nWhich wallet do you use?",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return WALLET_TYPE

async def select_wallet_type(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    wallet_type = query.data.replace("wallet_", "")
    context.user_data["wallet_type"] = wallet_type
    context.user_data["user_id"] = query.from_user.id
    context.user_data["username"] = query.from_user.username or "No username"
    context.user_data["first_name"] = query.from_user.first_name or "No name"

    await query.edit_message_text(
        f"✅ Wallet: {wallet_type}\n\n"
        "🔗 <b>Step 2/3: Wallet Address</b>\n\nEnter your wallet address:",
        parse_mode="HTML"
    )
    return WALLET_ADDRESS

async def get_wallet_address(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    wallet_address = update.message.text.strip()
    context.user_data["wallet_address"] = wallet_address

    keyboard = [[InlineKeyboardButton(i, callback_data=f"interest_{i}")]
                for i in INTEREST_OPTIONS]
    await update.message.reply_text(
        f"✅ Address saved!\n\n"
        f"<code>{wallet_address[:10]}...{wallet_address[-6:]}</code>\n\n"
        "🎯 <b>Step 3/3: Interests</b>\n\nWhat are you interested in?",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return INTERESTS

async def select_interests(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    interest = query.data.replace("interest_", "")
    context.user_data["interests"] = interest

    user_data = context.user_data
    await save_user_data(user_data)
    await send_to_admin(context, user_data)

    await query.edit_message_text(
        f"🎉 <b>Survey completed!</b>\n\n"
        f"👤 Name: {user_data['first_name']}\n"
        f"💳 Wallet: {user_data['wallet_type']}\n"
        f"🎯 Interests: {interest}\n\n"
        "🔥 You will get exclusive recommendations soon!",
        parse_mode="HTML"
    )
    return ConversationHandler.END

# --- Tester flow ---
async def start_tester(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        "🧪 <b>Tester Application</b>\n\n"
        "Q1: What is your technical background?",
        parse_mode="HTML"
    )
    return TESTER_Q1

async def tester_q1(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["tester_q1"] = update.message.text.strip()
    await update.message.reply_text(
        "Q2: Why do you want to become a tester of our platform?",
        parse_mode="HTML"
    )
    return TESTER_Q2

async def tester_q2(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["tester_q2"] = update.message.text.strip()
    user_data = context.user_data

    await save_user_data(user_data, tester=True)
    await send_to_admin(context, user_data, tester=True)

    await update.message.reply_text(
        "🎉 Thank you for applying as a tester! Our team will review your answers.",
        parse_mode="HTML"
    )
    return ConversationHandler.END

# --- Helpers ---
async def save_user_data(user_data, tester=False):
    file_exists = os.path.isfile(USERS_FILE)
    with open(USERS_FILE, mode="a", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        if not file_exists:
            if tester:
                writer.writerow(["Timestamp", "UserID", "Username", "FirstName", "TesterQ1", "TesterQ2"])
            else:
                writer.writerow(["Timestamp", "UserID", "Username", "FirstName", "WalletType", "WalletAddress", "Interests"])
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        if tester:
            writer.writerow([
                timestamp, user_data["user_id"], user_data["username"], user_data["first_name"],
                user_data.get("tester_q1", ""), user_data.get("tester_q2", "")
            ])
        else:
            writer.writerow([
                timestamp, user_data["user_id"], user_data["username"], user_data["first_name"],
                user_data["wallet_type"], user_data["wallet_address"], user_data["interests"]
            ])

async def send_to_admin(context, user_data, tester=False):
    if tester:
        msg = (
            f"🧪 <b>New Tester Application</b>\n\n"
            f"👤 Name: {user_data['first_name']}\n"
            f"🆔 ID: {user_data['user_id']}\n"
            f"📱 Username: @{user_data['username']}\n"
            f"Q1: {user_data.get('tester_q1')}\n"
            f"Q2: {user_data.get('tester_q2')}"
        )
    else:
        msg = (
            f"🆕 <b>New User Survey</b>\n\n"
            f"👤 Name: {user_data['first_name']}\n"
            f"🆔 ID: {user_data['user_id']}\n"
            f"📱 Username: @{user_data['username']}\n"
            f"💳 Wallet: {user_data['wallet_type']}\n"
            f"🔗 Address: <code>{user_data['wallet_address'][:10]}...{user_data['wallet_address'][-6:]}</code>\n"
            f"🎯 Interests: {user_data['interests']}"
        )
    await context.bot.send_message(chat_id=ADMIN_CHAT_ID, text=msg, parse_mode="HTML")

# --- Cancel ---
async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("❌ Survey cancelled. Restart: /start", parse_mode="HTML")
    return ConversationHandler.END

# --- Main ---
def main():
    app = Application.builder().token(BOT_TOKEN).build()

    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            WALLET_TYPE: [CallbackQueryHandler(select_wallet_type, pattern="^wallet_")],
            WALLET_ADDRESS: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_wallet_address)],
            INTERESTS: [CallbackQueryHandler(select_interests, pattern="^interest_")],
            TESTER_Q1: [MessageHandler(filters.TEXT & ~filters.COMMAND, tester_q1)],
            TESTER_Q2: [MessageHandler(filters.TEXT & ~filters.COMMAND, tester_q2)],
        },
        fallbacks=[CommandHandler("cancel", cancel)]
    )

    app.add_handler(conv_handler)
    app.run_polling()

if __name__ == "__main__":
    main()
