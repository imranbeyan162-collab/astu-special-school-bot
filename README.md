# ASTU Special School - AI Assistant Web Application

A modern, responsive full-stack AI chatbot for **ASTU Special School** (Adama Science and Technology University Special School, Adama, Ethiopia), powered by **Groq High-Speed AI** and **Flask**.

---

## 🌟 Features

- **Campus Showcase**: Features the ASTU Special School building photograph with location tags and leadership directory.
- **ChatGPT-Style Chat**: High-speed conversational AI with typing indicators, markdown formatting, and quick question suggestion chips.
- **Verified Knowledge Base**: Answers questions about academic programs, leadership (Director Mr. Garedew Jima, Vice Director Mr. Mekonen Kebede), contact channels, and non-boarding school structure.
- **Direct Telegram Fallback**: Integrates developer contacts (`@GTRXBomerance` and `@Fear_NF`) so users can submit missing info directly.
- **Responsive Layout**: Seamless on mobile phones, tablets, and desktop displays.
- **Ready for Deployment**: Includes `Procfile` and `requirements.txt` for 1-click cloud deployment.

---

## 🚀 Quick Start (Running Locally)

### 1. Open the project folder
```bash
cd C:\Users\rjik\.gemini\antigravity\scratch\astu-special-school-bot
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Set your Groq API Key
Create a `.env` file in the project directory (or copy `.env.example` to `.env`):
```env
GROQ=gsk_your_groq_api_key_here
ADMIN_CODE=choose_your_own_passcode
PORT=5000
```
> *Tip: You can generate a free Groq API key at [console.groq.com/keys](https://console.groq.com/keys).*

### 4. Start the two websites
```bash
pnpm start
```
The student website opens at `http://localhost:5000`. In a second terminal:
```bash
pnpm admin
```
The admin website opens at `http://localhost:5001`.

### 5. Run the tests
```bash
pnpm test
```
This needs [uv](https://docs.astral.sh/uv/), which finds Python and the test tools for you. Run it after every change.

### Change what the bot knows
The school does this itself on the admin website, under **School information**: one open box for any text in English, Amharic or Afaan Oromo, and a small box with the director, phone, email and Telegram. The bot uses a change at once. With a `GEMINI_API_KEY`, every text is also translated into the other two languages, and the school can correct the translation.

The school can also connect its public Telegram channel there. The bot then knows the text of every post from the last 3 months (not words inside photos or PDF files), and the school can hide a post. New, changed and deleted posts are noticed by themselves: when someone opens the student website, it checks Telegram in the background, at most once every 15 minutes. If you want it to check without visitors too, let any timer send a POST request to `/api/refresh`.

The basic facts are in the code. The common questions are answered from `answers.py`, in English, Amharic and Afaan Oromo, without using the AI. Other facts for the AI are in `INFO` in `app.py`. After a change, run `pnpm test`.

### The two websites
This one project runs as two separate websites:

- **Student website:** the chat, "Submit a complaint" and "Check a reply". It has no admin page at all.
- **Admin website:** the school signs in with `ADMIN_CODE`, reads and answers complaints, and adds information for the bot. It starts when `SITE=admin`.

They are connected only through the Redis database, so both need the same `REDIS_URL`. Never write the passcode in the code or in a commit message, because this repository is public.

---

## 🌐 How to Publish Online for Free

1. In the student project on Vercel, open **Storage**, create an **Upstash for Redis** database (free plan, region Washington D.C. / `us-east-1`) and connect it. Vercel adds `REDIS_URL` by itself. Later connect the same database to the admin project. (Or create it on [Upstash](https://console.upstash.com) and add its `rediss://` address as `REDIS_URL` by hand.)
2. On [Vercel](https://vercel.com), import this GitHub repository **twice**, as two projects with different names.
3. Add these under **Settings → Environment Variables**, then redeploy:

| Setting | Student website | Admin website |
|---|---|---|
| `GROQ_API_KEY` | your Groq key | the same key |
| `GEMINI_API_KEY` | the same key | your free key from [Google AI Studio](https://aistudio.google.com/apikey), for translations |
| `REDIS_URL` | the `rediss://` address | the same address |
| `SITE` | leave it out | `admin` |
| `ADMIN_CODE` | leave it out | your passcode, at least 8 characters |

To check a website, open `/api/health`. It should say `"storage":"permanent"`, with `"site":"student"` or `"site":"admin"`.

---

## 👥 Credits & Contacts

- **School**: ASTU Special School, Adama, Ethiopia
- **Director**: Mr. Garedew Jima
- **Vice Director**: Mr. Mekonen Kebede
- **Developers**: Telegram: [@GTRXBomerance](https://t.me/GTRXBomerance) & [@Fear_NF](https://t.me/Fear_NF)
