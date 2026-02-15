import logging
import sqlite3
import datetime
import os
import sys
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
    ConversationHandler,
    CallbackQueryHandler,
)

# ------ এনভায়রনমেন্ট ভেরিয়েবল থেকে তথ্য নেওয়া ------
# যদি লোকাল কম্পিউটারে রান করেন, তবে সরাসরি স্ট্রিং বসাতে পারেন, 
# কিন্তু Render এর জন্য os.getenv ব্যবহার করা নিরাপদ।
TOKEN = os.getenv("BOT_TOKEN", "8197657082:AAFhw5X3z78lW1xk9brm8XeqWSdyVnx-BKo")
CHANNEL_ID = os.getenv("CHANNEL_ID", "@TECH_BD_BY_MUSTAFIZUR")
ADMIN_ID = int(os.getenv("ADMIN_ID", "8253965718"))

# ------ ডাটাবেস সেটআপ ------
conn = sqlite3.connect('schedule_bot.db', check_same_thread=False)
c = conn.cursor()
c.execute('''CREATE TABLE IF NOT EXISTS posts
             (id INTEGER PRIMARY KEY AUTOINCREMENT, 
              photo_id TEXT, 
              caption TEXT, 
              btn_text TEXT, 
              btn_url TEXT, 
              schedule_time TEXT)''')
conn.commit()

# ------ স্টেপস ------
PHOTO, CAPTION, BUTTONS, TIME = range(4)

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

# ১. সুন্দর ক্যাপশন জেনারেটর (HTML Mode)
def beautify_text(text):
    return (
        "<b>🌟 NEW UPDATE PUBLISHED 🌟</b>\n"
        "▬▬▬▬▬▬▬▬▬▬▬▬▬▬\n\n"
        f"{text}\n\n"
        "▬▬▬▬▬▬▬▬▬▬▬▬▬▬\n"
        "🚀 <b>Join Our Official Channel:</b>\n"
        f"👉 {CHANNEL_ID}"
    )

# ২. মেইন মেনু
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user.id != ADMIN_ID:
        await update.message.reply_text("❌ Access Denied.")
        return

    buttons = [
        [KeyboardButton("📝 নতুন পোস্ট"), KeyboardButton("📋 পেন্ডিং লিস্ট")],
        [KeyboardButton("🗑️ সব ডিলিট"), KeyboardButton("👨‍💻 ডেভেলপার")]
    ]
    reply_markup = ReplyKeyboardMarkup(buttons, resize_keyboard=True)
    
    await update.message.reply_text(
        f"👋 হ্যালো **{user.first_name}**!\nবট অনলাইনে আছে (Render)।\nনিচের মেনু থেকে কাজ শুরু করুন:",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )

# ৩. পোস্ট প্রসেসিং শুরু
async def add_post_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("📸 **ধাপ ১/৪:**\nপোস্টের ছবি (Photo) পাঠান:", reply_markup=None)
    return PHOTO

async def receive_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.photo:
        context.user_data['photo'] = update.message.photo[-1].file_id
        await update.message.reply_text("✍️ **ধাপ ২/৪:**\nক্যাপশন লিখুন:")
        return CAPTION
    else:
        await update.message.reply_text("❌ দয়া করে একটি ছবি পাঠান।")
        return PHOTO

async def receive_caption(update: Update, context: ContextTypes.DEFAULT_TYPE):
    original_text = update.message.text
    styled_text = beautify_text(original_text)
    context.user_data['caption'] = styled_text
    
    await update.message.reply_text(
        "🔘 **ধাপ ৩/৪ (বাটন সেটআপ):**\n"
        "ফরম্যাট: `নাম - লিংক | নাম - লিংক`\n"
        "(বাটন না চাইলে `skip` লিখুন)",
        parse_mode='Markdown'
    )
    return BUTTONS

async def receive_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    if text.lower() == 'skip':
        context.user_data['buttons'] = None
    else:
        context.user_data['buttons'] = text
    
    await ask_time(update)
    return TIME

async def ask_time(update: Update):
    await update.message.reply_text(
        "⏰ **ধাপ ৪/৪:**\nসময় দিন (AM/PM সহ)\nউদাহরণ: `2026-02-15 04:30 PM`",
        parse_mode='Markdown'
    )

async def receive_time(update: Update, context: ContextTypes.DEFAULT_TYPE):
    time_str = update.message.text.strip().upper()
    try:
        dt_obj = datetime.datetime.strptime(time_str, '%Y-%m-%d %I:%M %p')
        db_time = dt_obj.strftime('%Y-%m-%d %H:%M')
        
        d = context.user_data
        btn_data = d.get('buttons')
        
        c.execute("INSERT INTO posts (photo_id, caption, btn_text, btn_url, schedule_time) VALUES (?, ?, ?, ?, ?)",
                  (d['photo'], d['caption'], btn_data, "multi_mode", db_time))
        conn.commit()
        
        buttons = [
            [KeyboardButton("📝 নতুন পোস্ট"), KeyboardButton("📋 পেন্ডিং লিস্ট")],
            [KeyboardButton("🗑️ সব ডিলিট"), KeyboardButton("👨‍💻 ডেভেলপার")]
        ]
        markup = ReplyKeyboardMarkup(buttons, resize_keyboard=True)
        
        await update.message.reply_text(f"✅ **সফল হয়েছে!**\nপোস্ট শিডিউল: `{time_str}`", reply_markup=markup, parse_mode='Markdown')
        return ConversationHandler.END
    except ValueError:
        await update.message.reply_text("❌ ফরম্যাট ভুল! আবার দিন (YYYY-MM-DD HH:MM AM/PM):")
        return TIME

# ৪. অটোমেটিক পোস্ট চেকার
async def check_posts(context: ContextTypes.DEFAULT_TYPE):
    utc_now = datetime.datetime.utcnow()
    bd_time = utc_now + datetime.timedelta(hours=6)
    now_str = bd_time.strftime('%Y-%m-%d %H:%M')
    
    print(f"Checking Schedule: {now_str}")

    c.execute("SELECT * FROM posts WHERE schedule_time <= ?", (now_str,))
    posts = c.fetchall()
    
    for post in posts:
        pid, photo, caption, btn_data, btn_mode, t = post
        
        reply_markup = None
        if btn_data and btn_data.lower() != 'skip':
            keyboard = []
            raw_buttons = btn_data.split('|')
            for raw_btn in raw_buttons:
                if '-' in raw_btn:
                    parts = raw_btn.split('-', 1)
                    b_text = parts[0].strip()
                    b_url = parts[1].strip()
                    keyboard.append([InlineKeyboardButton(b_text, url=b_url)])
            
            if keyboard:
                reply_markup = InlineKeyboardMarkup(keyboard)
        
        try:
            await context.bot.send_photo(chat_id=CHANNEL_ID, photo=photo, caption=caption, reply_markup=reply_markup, parse_mode='HTML')
            c.execute("DELETE FROM posts WHERE id=?", (pid,))
            conn.commit()
            print(f"✅ Post {pid} Sent!")
        except Exception as e:
            logging.error(f"Post Error: {e}")

async def list_posts(update: Update, context: ContextTypes.DEFAULT_TYPE):
    c.execute("SELECT id, schedule_time FROM posts")
    posts = c.fetchall()
    if not posts:
        await update.message.reply_text("📭 পেন্ডিং লিস্ট খালি।")
        return
    msg = "📋 **Pending List:**\n"
    for p in posts:
        try:
            dt = datetime.datetime.strptime(p[1], '%Y-%m-%d %H:%M')
            show_time = dt.strftime('%Y-%m-%d %I:%M %p')
        except: show_time = p[1]
        msg += f"🆔 `{p[0]}` | ⏰ `{show_time}`\n"
    await update.message.reply_text(msg, parse_mode='Markdown')

async def clear_all(update: Update, context: ContextTypes.DEFAULT_TYPE):
    c.execute("DELETE FROM posts")
    conn.commit()
    await update.message.reply_text("🗑️ সব ডিলিট করা হয়েছে!")

async def developer_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"👨‍💻 **Admin ID:** `{ADMIN_ID}`", parse_mode='Markdown')

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("❌ বাতিল।")
    return ConversationHandler.END

def main():
    print("Bot is starting on Server...")
    # টোকেন যদি না পাওয়া যায় তবে এরর দেবে
    if not TOKEN:
        print("Error: BOT_TOKEN not found!")
        sys.exit(1)

    app = Application.builder().token(TOKEN).build()

    conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("^📝 নতুন পোস্ট$"), add_post_start)],
        states={
            PHOTO: [MessageHandler(filters.PHOTO, receive_photo)],
            CAPTION: [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_caption)],
            BUTTONS: [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_buttons)],
            TIME: [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_time)],
        },
        fallbacks=[CommandHandler('cancel', cancel)]
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(conv)
    app.add_handler(MessageHandler(filters.Regex("^📋 পেন্ডিং লিস্ট$"), list_posts))
    app.add_handler(MessageHandler(filters.Regex("^🗑️ সব ডিলিট$"), clear_all))
    app.add_handler(MessageHandler(filters.Regex("^👨‍💻 ডেভেলপার$"), developer_info))

    if app.job_queue:
        app.job_queue.run_repeating(check_posts, interval=60, first=10)
    
    app.run_polling()

if __name__ == '__main__':
    main()