import os
import time
import sqlite3
import threading
from flask import Flask
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, ContextTypes

BOT_TOKEN = os.environ.get("BOT_TOKEN")
DB = "sahara.db"
MINING_TIME = 4 * 60 * 60
MIN_WITHDRAW = 500
REF_BONUS = 100

# سيرفر صغير باش Render ما يطفيش البوت
app_flask = Flask(__name__)
@app_flask.route('/')
def home():
    return "Sahara Miner Bot is Running!"

def run_flask():
    port = int(os.environ.get("PORT", 10000))
    app_flask.run(host="0.0.0.0", port=port)

def get_db():
    conn = sqlite3.connect(DB)
    conn.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, username TEXT, balance REAL DEFAULT 0, total_mined REAL DEFAULT 0, referrals INTEGER DEFAULT 0, last_mine INTEGER DEFAULT 0, referrer INTEGER)")
    return conn

def get_user(user_id, username=""):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
    row = cur.fetchone()
    if not row:
        cur.execute("INSERT INTO users (user_id, username, balance, last_mine) VALUES (?,?,0,0)", (user_id, username))
        conn.commit()
        row = (user_id, username, 0, 0, 0, 0, None)
    conn.close()
    return row

def get_level(referrals):
    if referrals >= 50: return "أسطورة الصحراء 🏆", 30
    if referrals >= 20: return "خبير ⛏️", 20
    if referrals >= 5: return "حفار 🪨", 15
    return "مبتدئ 🌱", 12

def main_menu():
    kb = [
        [InlineKeyboardButton("⛏️ ابدأ التعدين", callback_data="mine")],
        [InlineKeyboardButton("💰 رصيدي", callback_data="balance"), InlineKeyboardButton("👥 الإحالات", callback_data="referral")],
        [InlineKeyboardButton("📋 المهام", callback_data="tasks"), InlineKeyboardButton("🏆 الليفيل", callback_data="level")],
        [InlineKeyboardButton("💸 سحب", callback_data="withdraw")],
    ]
    return InlineKeyboardMarkup(kb)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    get_user(user.id, user.username or "")
    if context.args:
        try:
            ref_id = int(context.args[0])
            if ref_id != user.id:
                conn = get_db()
                cur = conn.cursor()
                cur.execute("SELECT referrer FROM users WHERE user_id=?", (user.id,))
                r = cur.fetchone()
                if r and r[0] is None:
                    cur.execute("UPDATE users SET referrer=? WHERE user_id=?", (ref_id, user.id))
                    cur.execute("UPDATE users SET balance=balance+?, referrals=referrals+1 WHERE user_id=?", (REF_BONUS, ref_id))
                    conn.commit()
                conn.close()
        except: pass
    text = "🏜️ **أهلاً بك في SAHARA MINER**\n\nفي قلب الصحراء المغربية، اكتشفنا منجم ذهب رقمي.\nكل 4 ساعات، تقدر تحفر وتجمع **$SAH**.\n\n⛏️ التعدين: 12 $SAH كل 4 ساعات\n👥 الإحالة: 100 $SAH + 10% من تعدين صحابك\n💸 الحد الأدنى للسحب: 500 $SAH\n\nأول 10,000 معدن غادي يكونو هما الأغنياء ديال المشروع."
    await update.message.reply_text(text, reply_markup=main_menu(), parse_mode="Markdown")

async def button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    user = q.from_user
    u = get_user(user.id, user.username or "")
    user_id, username, balance, total_mined, referrals, last_mine, referrer = u
    level_name, reward = get_level(referrals)
    if q.data == "mine":
        now = int(time.time())
        if now - last_mine < MINING_TIME:
            left = MINING_TIME - (now - last_mine)
            h = left // 3600
            m = (left % 3600) // 60
            await q.edit_message_text(f"⏳ مازال خاصك تسنى {h} ساعة و {m} دقيقة.\nرصيدك: {balance:.1f} $SAH", reply_markup=main_menu())
            return
        conn = get_db()
        cur = conn.cursor()
        cur.execute("UPDATE users SET balance=balance+?, total_mined=total_mined+?, last_mine=? WHERE user_id=?", (reward, reward, now, user_id))
        if referrer:
            cur.execute("UPDATE users SET balance=balance+? WHERE user_id=?", (reward*0.10, referrer))
        conn.commit()
        conn.close()
        await q.edit_message_text(f"🎉 مبروك! حفرتي ولقيتي **{reward} $SAH**\n\n🏜️ الليفيل: {level_name}\n💰 رصيدك: {balance+reward:.1f} $SAH", reply_markup=main_menu(), parse_mode="Markdown")
    elif q.data == "balance":
        await q.edit_message_text(f"💰 **رصيدك**\n\n💰 الرصيد: {balance:.1f} $SAH\n⛏️ مجموع التعدين: {total_mined:.1f} $SAH\n👥 الإحالات: {referrals}\n🏆 الليفيل: {level_name}", reply_markup=main_menu(), parse_mode="Markdown")
    elif q.data == "referral":
        link = f"https://t.me/SaharaMinerBot?start={user_id}"
        await q.edit_message_text(f"👥 **الإحالات**\n\n🔗 الرابط ديالك:\n`{link}`\n\nصيفطو لصحابك وربح 100 $SAH على كل واحد!", reply_markup=main_menu(), parse_mode="Markdown")
    elif q.data == "tasks":
        kb = [[InlineKeyboardButton("✅ Check-in +5 SAH", callback_data="task_checkin")],[InlineKeyboardButton("🔙 رجوع", callback_data="back")]]
        await q.edit_message_text("📋 **المهام اليومية**", reply_markup=InlineKeyboardMarkup(kb))
    elif q.data == "task_checkin":
        conn = get_db()
        cur = conn.cursor()
        cur.execute("UPDATE users SET balance=balance+5 WHERE user_id=?", (user_id,))
        conn.commit()
        conn.close()
        await q.edit_message_text(f"✅ خديتي 5 $SAH!\nرصيدك: {balance+5:.1f} $SAH", reply_markup=main_menu())
    elif q.data == "level":
        await q.edit_message_text(f"🏆 **{level_name}**\n\n🌱 مبتدئ: 12 SAH (0 إحالة)\n🪨 حفار: 15 SAH (5)\n⛏️ خبير: 20 SAH (20)\n🏆 أسطورة: 30 SAH (50)\n\nعندك: {referrals} إحالة", reply_markup=main_menu())
    elif q.data == "withdraw":
        if balance < MIN_WITHDRAW:
            await q.edit_message_text(f"❌ مازال ما وصلتيش.\nرصيدك: {balance:.1f} $SAH\nالحد الأدنى: {MIN_WITHDRAW} $SAH", reply_markup=main_menu())
        else:
            await q.edit_message_text(f"💸 **السحب قريباً!**\nرصيدك: {balance:.1f} $SAH\nالتوكن $SAH غادي يتطلق قريباً!", reply_markup=main_menu())
    elif q.data == "back":
        await q.edit_message_text("🏜️ SAHARA MINER", reply_markup=main_menu())

if __name__ == "__main__":
    threading.Thread(target=run_flask, daemon=True).start()
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button))
    print("Bot is running...")
    app.run_polling()
