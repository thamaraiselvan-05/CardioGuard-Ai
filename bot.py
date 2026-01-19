import re
import requests
from telegram.ext import Updater, CommandHandler, MessageHandler, Filters, ConversationHandler
from dotenv import load_dotenv
load_dotenv()

import os
TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
    raise ValueError("BOT_TOKEN environment variable not set")

# API endpoints
BACKEND_URL = os.getenv("BACKEND_URL")

ADD_PATIENT_URL = f"{BACKEND_URL}/api/add-patient"
PREDICT_URL = f"{BACKEND_URL}/api/predict"

AGE, BP, CHOL, SUGAR, HR, LIFE, FAMILY = range(7)

# ---------------- UTILITY FUNCTIONS ----------------
def extract_number(text):
    text = text.strip()
    if text.isdigit():
        return int(text)
    return None


def extract_systolic_bp(text):
    text = text.strip()

    # Format: 120/80
    match = re.fullmatch(r"(\d{2,3})\s*/\s*\d{2,3}", text)
    if match:
        return int(match.group(1))

    # Format: 120
    if re.fullmatch(r"\d{2,3}", text):
        return int(text)

    return None


# ---------------- START ----------------
def start(update, context):
    context.user_data.clear()
    update.message.reply_text(
        "🫀 *Welcome to CardioGuard AI*\n\n"
        "Please enter your age (example: 22):",
        parse_mode="Markdown"
    )
    return AGE


# ---------------- AGE ----------------
def age(update, context):
    value = extract_number(update.message.text)
    if value is None or value < 1 or value > 120:
        update.message.reply_text("❌ Please enter a valid age (numbers only).")
        return AGE

    context.user_data["age"] = value
    update.message.reply_text(
        "Enter your blood pressure (example: 120/80 or 120).\n"
        "⚠️ Only systolic value will be used."
    )
    return BP


# ---------------- BP ----------------
def bp(update, context):
    value = extract_systolic_bp(update.message.text)
    if value is None:
        update.message.reply_text(
            "❌ Invalid blood pressure format.\n\n"
            "Please enter like:\n"
            "• 120/80\n"
            "• 115/70\n"
            "• 120\n\n"
            "⚠️ Only systolic value will be used."
        )
        return BP

    context.user_data["blood_pressure"] = value
    update.message.reply_text("Enter your cholesterol level (example: 180):")
    return CHOL


# ---------------- CHOLESTEROL ----------------
def chol(update, context):
    value = extract_number(update.message.text)
    if value is None:
        update.message.reply_text("❌ Please enter cholesterol as numbers only.")
        return CHOL

    context.user_data["cholesterol"] = value
    update.message.reply_text("Enter your fasting blood sugar (example: 90):")
    return SUGAR


# ---------------- BLOOD SUGAR ----------------
def sugar(update, context):
    value = extract_number(update.message.text)
    if value is None:
        update.message.reply_text("❌ Please enter blood sugar as numbers only.")
        return SUGAR

    context.user_data["blood_sugar"] = value
    update.message.reply_text("Enter your resting heart rate (example: 72):")
    return HR


# ---------------- HEART RATE ----------------
def hr(update, context):
    value = extract_number(update.message.text)
    if value is None:
        update.message.reply_text("❌ Please enter heart rate as numbers only.")
        return HR

    context.user_data["heart_rate"] = value
    update.message.reply_text(
        "Enter your physical activity level:\n"
        "• Sedentary\n"
        "• Moderate\n"
        "• Active"
    )
    return LIFE


# ---------------- LIFESTYLE ----------------
def life(update, context):
    value = update.message.text.lower()
    if value not in ["sedentary", "moderate", "active"]:
        update.message.reply_text("❌ Please type: Sedentary, Moderate, or Active.")
        return LIFE

    context.user_data["lifestyle"] = value
    update.message.reply_text("Family history of heart disease? (Yes / No)")
    return FAMILY


# ---------------- FAMILY HISTORY (FINAL STEP) ----------------
def family(update, context):
    value = update.message.text.lower()
    if value not in ["yes", "no"]:
        update.message.reply_text("❌ Please reply with Yes or No.")
        return FAMILY

    context.user_data["family_history"] = value
    context.user_data["result"] = 0  # placeholder label

    # 1️⃣ Save patient data to database
    save_response = requests.post(
        ADD_PATIENT_URL,
        json=context.user_data
    )

    if save_response.status_code != 200:
        update.message.reply_text("❌ Error saving data to server.")
        return ConversationHandler.END

    # 2️⃣ Get ML prediction
    prediction = requests.post(
        PREDICT_URL,
        json=context.user_data
    ).json()

    # 3️⃣ Send result to user
    update.message.reply_text(
        f"🫀 *Heart Risk Assessment*\n\n"
        f"Risk Level: *{prediction['risk']}*\n"
        f"Probability: *{prediction['probability']}*\n\n"
        f"{'⚠️ Please consult a cardiologist.' if prediction['risk']=='HIGH' else '✅ Keep maintaining a healthy lifestyle.'}",
        parse_mode="Markdown"
    )

    context.user_data.clear()
    return ConversationHandler.END


# ---------------- CANCEL ----------------
def cancel(update, context):
    update.message.reply_text("❌ Assessment cancelled.")
    context.user_data.clear()
    return ConversationHandler.END


# ---------------- BOT SETUP ----------------
updater = Updater(TOKEN, use_context=True)
dp = updater.dispatcher

conv = ConversationHandler(
    entry_points=[CommandHandler("start", start)],
    states={
        AGE: [MessageHandler(Filters.text & ~Filters.command, age)],
        BP: [MessageHandler(Filters.text & ~Filters.command, bp)],
        CHOL: [MessageHandler(Filters.text & ~Filters.command, chol)],
        SUGAR: [MessageHandler(Filters.text & ~Filters.command, sugar)],
        HR: [MessageHandler(Filters.text & ~Filters.command, hr)],
        LIFE: [MessageHandler(Filters.text & ~Filters.command, life)],
        FAMILY: [MessageHandler(Filters.text & ~Filters.command, family)],
    },
    fallbacks=[CommandHandler("cancel", cancel)]
)

dp.add_handler(conv)

updater.start_polling()
updater.idle()
