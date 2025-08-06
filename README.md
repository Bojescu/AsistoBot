# 🤖 AsistoBot – Personal Chatbot for Web & Telegram

AsistoBot is an AI-powered personal assistant built with Python, Flask, and Telegram Bot API. It integrates OpenAI for conversation, supports PayPal subscriptions, and works both on web and Telegram with a secure user tracking system.

## 🔧 Features

- ✅ **10 free questions** for every new user
- 📁 **User tracking** using a simple `users.json` file
- 💬 **Telegram Bot integration** with webhook (no polling)
- 🌐 **Web interface** with modern HTML/CSS/JavaScript
- 💸 **Subscription system** with PayPal:
  - **Standard** – 100 messages/month
  - **Premium** – 1000 messages/month
  - **Pay-as-you-go** – pay per token with cost limits
- 🚫 **Access control**:
  - Blocks when limits are reached
  - Sends warnings as users approach their quota
- 📊 **Payment logs** stored in `paypal_subscription_logs.json`
- 🔐 **Security & logic** for usage caps and plan enforcement
