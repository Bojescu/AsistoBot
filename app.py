import threading
import asyncio
import json
import telegram
from flask import Flask, request, jsonify, render_template
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters
from dotenv import load_dotenv
import os

load_dotenv()
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
print("TOKEN =", TOKEN)

import openai
import tiktoken
import paypalrestsdk

import tracemalloc
import warnings

tracemalloc.start()

from telegram import Bot
from telegram.request import HTTPXRequest

bot = Bot(token=TOKEN, request=HTTPXRequest())

# Load API key from .env
openai.api_key = os.getenv("OPENAI_API_KEY")

# PayPal configuration
paypalrestsdk.configure({
    "mode": "sandbox",  # Or "live" for production
    "client_id": os.getenv("PAYPAL_CLIENT_ID"),
    "client_secret": os.getenv("PAYPAL_SECRET")
})

#sync def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
#   await update.message.reply_text("Hello! I am your bot.")

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Comenzi disponibile: /start, /help")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    await update.message.reply_text(f"Ai spus: {text}")

    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

BOT_USERNAME = "AsistoChatBot"  # Înlocuiește cu username-ul botului tă

USERS_FILE = "users.json"
MAX_COST_LIMIT = 20.00  # Maximum allowed cost per user per month
PREMIUM_MSG_LIMIT = 800  # Limit for Premium plan messages

bot = telegram.Bot(token=TOKEN)
app = Flask(__name__)
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0

def load_users():
    if not os.path.exists(USERS_FILE):
        return {}
    with open(USERS_FILE, "r") as f:
        return json.load(f)

def save_users(users):
    with open(USERS_FILE, "w") as f:
        json.dump(users, f, indent=4)

def count_tokens(text, model="gpt-3.5-turbo"):
    try:
        enc = tiktoken.encoding_for_model(model)
    except KeyError:
        enc = tiktoken.get_encoding("cl100k_base")
    return len(enc.encode(text))

def calculate_cost(tokens_used, model="gpt-3.5-turbo"):
    if model == "gpt-4":
        return tokens_used / 1000 * 0.03
    else:
        return tokens_used / 1000 * 0.002

def chat_with_ai(user_message, plan):
    model = "gpt-4" if plan == "premium" else "gpt-3.5-turbo"
    system_prompt = (
        "You are a smart, helpful and friendly assistant named AsistoBot. "
        "You NEVER mention OpenAI, GPT, or ChatGPT. "
        "Respond casually and clearly like a real assistant."
    )

    tokens_input = count_tokens(user_message, model) + count_tokens(system_prompt, model)

    response = openai.chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": user_message}],
        temperature=0.7
    )

    reply = response.choices[0].message.content.strip()
    
    tokens_output = count_tokens(reply, model)
    total_tokens = tokens_input + tokens_output
    cost = calculate_cost(total_tokens, model)

    return reply, total_tokens, cost

def initialize_user(user_email):
    return {
        "plan": "usage",
        "tokens_used": 0,
        "cost_total": 0.0,
        "messages_used": 0,
        "free_questions": 10
    }

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json()
    user_email = data.get("user_email")
    user_message = data.get("message")

    if not user_email:
        return jsonify({"reply": "Email is required."}), 400

    users = load_users()
    user = users.get(user_email)

    if not user:
        user = initialize_user(user_email)
        users[user_email] = user
        save_users(users)
        
    # Verificare acces pe baza întrebărilor gratuite
    info_text = ""

    # Verificare acces pe baza întrebărilor gratuite
    if user.get("free_questions", 0) > 0:
        user["free_questions"] -= 1
        print(f"[{user_email}] {user['plan']} | free_questions={user.get('free_questions')} | messages_used={user.get('messages_used')} | cost_total={user.get('cost_total')}")
        save_users(users)
        info_text = f"🔓 Free question used. You have {user['free_questions']} free questions left."
        
    elif user.get("plan") not in ["usage", "premium"]:
        return jsonify({"reply": (
        "🔒 You’ve used all 10 free messages. To continue using AsistoBot, please subscribe:\n\n"
        "💳 *Standard Plan*:\n"
        "• Manual payment: https://www.paypal.com/ncp/payment/BBZRL4XLC84M4\n"
        "• Monthly subscription: https://www.paypal.com/checkoutnow?token=P-00X51642HP4682050M7TQ5XA\n\n"
        "💎 *Premium Plan*:\n"
        "• Manual payment: https://www.paypal.com/ncp/payment/7C5USLJ2V49AQ\n"
        "• Monthly subscription: https://www.paypal.com/checkoutnow?token=P-1W112785DU9522840M7TRFAA"
    )})

    # Blocare pentru plan 'usage' cu cost total prea mare
    if user.get("plan") == "usage" and user.get("cost_total", 0) >= MAX_COST_LIMIT:
        return jsonify({"reply": "🔒 You need to purchase a subscription to continue."})

    # Blocare pentru plan 'premium' cu prea multe mesaje
    if user.get("plan") == "premium" and user.get("messages_used", 0) >= PREMIUM_MSG_LIMIT:
        return jsonify({"reply": "⚠️ Premium limit reached: 800 messages this month. Please wait until next cycle or contact support."})

    try:
        reply, tokens, cost = chat_with_ai(user_message, user.get("plan", "usage"))

        # Actualizări cont
        user["tokens_used"] = user.get("tokens_used", 0) + tokens
        user["cost_total"] = round(user.get("cost_total", 0) + cost, 4)
        user["messages_used"] = user.get("messages_used", 0) + 1

        users[user_email] = user
        save_users(users)

        # Dacă este info despre întrebări gratuite, o adăugăm la răspuns
        if info_text:
            reply = f"{info_text}\n\n{reply}"

        return jsonify({"reply": reply})

    except Exception as e:
        return jsonify({"reply": f"Error: {str(e)}"}), 500
    
@app.route("/get-amount", methods=["POST"])
def get_amount():
    data = request.get_json()
    user_email = data.get("user_email")
    users = load_users()
    user = users.get(user_email, {})
    amount_due = round(user.get("cost_total", 0), 2)
    return jsonify({"amount": amount_due, "tokens": user.get("tokens_used", 0), "messages": user.get("messages_used", 0)})

# Webhook pentru confirmarea platilor simple (one-time)
@app.route("/paypal-webhook", methods=["GET", "POST"])
def paypal_webhook():
    if request.method == "GET":
        return jsonify({"status": "Webhook is active"}), 200

    data = request.get_json()
    print("Webhook received:", json.dumps(data, indent=4))

    process_paypal_payment(data)

    return jsonify({"status": "Webhook received and processed"}), 200


def process_paypal_payment(data):
    if "event_type" not in data or "resource" not in data:
        print("Invalid PayPal Webhook format!")
        return

    if data["event_type"] == "PAYMENT.CAPTURE.COMPLETED":
        resource = data["resource"]
        amount_paid = float(resource["amount"]["value"])

        payer_email = resource.get("payer", {}).get("email_address")
        if not payer_email:
            print("Payer email missing!")
            return

        users = load_users()

        if payer_email not in users:
            users[payer_email] = {
                "tokens_used": 0,
                "cost_total": 0.0,
                "messages_used": 0
            }

        if amount_paid == 5.00:
            users[payer_email]["plan"] = "standard"
            users[payer_email]["max_messages"] = 100
        elif amount_paid == 15.00:
            users[payer_email]["plan"] = "premium"
            users[payer_email]["max_messages"] = 800

        save_users(users)

# Webhook pentru abonamente lunare recurente
@app.route("/paypal-subscription-webhook", methods=["POST"])
def paypal_subscription_webhook():
    try:
        data = request.get_json()

        with open("paypal_subscription_logs.json", "a") as log:
            json.dump(data, log, indent=4)
            log.write("\n")

        event_type = data.get("event_type")
        if event_type != "BILLING.SUBSCRIPTION.ACTIVATED":
            return jsonify({"status": "Ignored event"}), 200

        subscription_id = data["resource"]["id"]
        payer_email = data["resource"]["subscriber"]["email_address"]
        plan_id = data["resource"]["plan_id"]

        users = load_users()

        if payer_email not in users:
            users[payer_email] = {
                "tokens_used": 0,
                "cost_total": 0.0,
                "messages_used": 0
            }

        if plan_id == "P-00X51642HP4682050M7TQ5XA":
            users[payer_email]["plan"] = "standard"
            users[payer_email]["max_messages"] = 100
        elif plan_id == "P-1W112785DU9522840M7TRFAA":
            users[payer_email]["plan"] = "premium"
            users[payer_email]["max_messages"] = 800

        save_users(users)

        return jsonify({"status": "Subscription activated."}), 200

    except Exception as e:
        return jsonify({"status": f"Error: {str(e)}"}), 500

@app.route("/check-plan", methods=["POST"])
def check_plan():
    data = request.get_json()
    payer_id = data.get("payer_id")  # Folosește payer_id în loc de email
    users = load_users()
    user = users.get(payer_id, {})
    return jsonify({"plan": user.get("plan", "free")})

@app.route("/activate-plan", methods=["POST"])
def activate_plan():
    data = request.get_json()
    user_email = data.get("user_email")
    plan = data.get("plan")

    if not user_email or plan not in ["standard", "premium"]:
        return jsonify({"status": "Missing or invalid data"}), 400

    users = load_users()

    if user_email not in users:
        users[user_email] = initialize_user(user_email)

    user = users[user_email]
    user["plan"] = plan
    user["tokens_used"] = 0
    user["cost_total"] = 0.0
    user["messages_used"] = 0
    user["free_questions"] = 0  # opțional, pentru claritate
    user["max_messages"] = 800 if plan == "premium" else 100

    save_users(users)
    print(f"[ACTIVATED] {user_email} → {plan.upper()}")

    return jsonify({"status": f"Plan '{plan}' activated for {user_email}."})

@app.route("/get-quota", methods=["POST"])
def get_quota():
    data = request.get_json()
    user_email = data.get("user_email")
    users = load_users()
    user = users.get(user_email, {})
    return jsonify({
        "free_questions": user.get("free_questions", 0),
        "plan": user.get("plan", "usage"),
        "messages": user.get("messages_used", 0),
        "tokens": user.get("tokens_used", 0),
        "cost": user.get("cost_total", 0.0)
    })

# PayPal payment endpoint
@app.route("/pay", methods=["POST"])
def pay():
    data = request.get_json()
    user_email = data.get("email")
    plan = data.get("plan")

    if plan not in ["standard", "premium"]:
        return jsonify({"status": "Invalid plan"}), 400

    # Use PayPal API to create a payment request
    payment = paypalrestsdk.Payment({
        "intent": "sale",
        "payer": {"payment_method": "paypal"},
        "transactions": [{
            "amount": {"total": "5.00" if plan == "standard" else "15.00", "currency": "EUR"},
            "description": f"Subscription for {plan} plan."
        }],
        "redirect_urls": {
            "return_url": "http://localhost:5000/return",
            "cancel_url": "http://localhost:5000/cancel"
        }
    })

    if payment.create():
        approval_url = next(link.href for link in payment.links if link.rel == "approval_url")
        return jsonify({"approval_url": approval_url})

    return jsonify({"status": "Payment failed."}), 500

@app.route("/return", methods=["GET"])
def return_payment():
    payment_id = request.args.get("paymentId")
    payer_id = request.args.get("PayerID")

    payment = paypalrestsdk.Payment.find(payment_id)

    if payment.execute({"payer_id": payer_id}):
        return jsonify({"status": "Payment successful."})
    return jsonify({"status": "Payment failed."}), 500

# Funcție pentru a primi mesaje de la utilizatori
@app.route("/webhook", methods=["POST"])
def telegram_webhook():
    data = request.get_json()

    print("JSON primit:", json.dumps(data, indent=2))

    if "message" not in data:
        return jsonify({"status": "ignored"}), 200

    # Procesare efectivă
    process_message(data)

    return jsonify({"status": "ok"}), 200

def process_message(data):
    update = Update.de_json(data, bot)
    print("UPDATE:", update)

    if not update.message or not update.message.text:
        print("Update fără mesaj text (poate e sticker, foto sau altceva)")
        return
        
    chat_id = update.message.chat.id
    user_message = update.message.text
    user_email = str(chat_id)  # Folosim chat_id drept identificator unic
    
    print(f"Mesaj de la {chat_id}: {user_message}")
        
    # Încarcă toți utilizatorii
    users = load_users()
    user = users.get(user_email)

    # Dacă utilizatorul este nou
    if not user:
        user = {
            "plan": "usage",
            "tokens_used": 0,
            "cost_total": 0.0,
            "messages_used": 0,
            "free_questions": 10
        }
        users[user_email] = user
        save_users(users)
        
        # Mesaj de bun venit
        asyncio.run(bot.send_message(
            chat_id=chat_id,
            text="Hello! I’m your personal assistant. How can I help you today?"
        ))
        return

    # Verifică dacă utilizatorul are întrebări gratuite rămase
    if user.get("free_questions", 0) > 0:
        user["free_questions"] -= 1
        save_users(users)
        
        asyncio.run(bot.send_message(
            chat_id=chat_id,
            text=f"🔓 Free question used. You have {user['free_questions']} free questions left."
        ))
          
    elif user["plan"] == "usage":
        asyncio.run(bot.send_message(
            chat_id=chat_id,
            text=(
                "🔒 Access restricted.\n\n"
                "To continue using AsistoBot, please purchase a subscription:\n\n"
                "💳 *Standard Plan* :\n"
                "• Manual payment: https://www.paypal.com/ncp/payment/BBZRL4XLC84M4\n"
                "• Monthly subscription: https://www.paypal.com/checkoutnow?token=P-00X51642HP4682050M7TQ5XA\n\n"
                "💎 *Premium Plan* :\n"
                "• Manual payment: https://www.paypal.com/ncp/payment/7C5USLJ2V49AQ\n"
                "• Monthly subscription: https://www.paypal.com/checkoutnow?token=P-1W112785DU9522840M7TRFAA"
            ),
            parse_mode="Markdown"
        ))
        return
    
    reply, tokens, cost = chat_with_ai(user_message, user["plan"])
         
    # Actualizează statistici utilizator
    user["tokens_used"] += tokens
    user["cost_total"] = round(user["cost_total"] + cost, 4)
    user["messages_used"] += 1
    users[user_email] = user
    save_users(users)
    
    asyncio.run(bot.send_message(chat_id=chat_id, text=reply))
    
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)







    


 



