import telegram
import os
import requests
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
bot = telegram.Bot(token=TOKEN)

WEBHOOK_URL = "https://asistobot.online/webhook"
print("Setting webhook to:", WEBHOOK_URL)

bot.setWebhook(WEBHOOK_URL)

response = requests.post(
    f"https://api.telegram.org/bot{TOKEN}/setWebhook",
    data={"url": WEBHOOK_URL}
)

if response.ok:
    print("Webhook set successfully!")
else:
    print("Failed to set webhook:")
    print(response.json())

