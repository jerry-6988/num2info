import logging
import sqlite3
import random
import string
import requests
from datetime import datetime
from threading import Thread
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes, MessageHandler, filters
from flask import Flask

# Configure logging
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
BOT_TOKEN = "8561992352:AAH3D5oOtJ6nDNlSLop9fVLlzcMZoviBvxg"
ADMIN_ID = 5623359350  # Replace with your Telegram user ID
API_URL = "https://jerry-number-to-info-api.vercel.app/api/number-info"
API_KEY = "3f5e6b8a9c1d2e3f4f5a6b7c8d9e0f1g"

# Channels for force join
# For public channels: just use @username
# For private channels: use the channel ID (get it from @RawDataBot)
FORCE_JOIN_CHANNELS = [
    {"name": "@jerrybyte", "link": "https://t.me/jerrybyte", "id": "@jerrybyte", "type": "public"},
     {"name": "@jerrybytechats", "link": "https://t.me/jerrybytechats", "id": "@jerrybytechats", "type": "public"},
    {"name": "Who?!✯", "link": "https://t.me/+dBe99XKVQiEyODU0", "id": "-1002429697291", "type": "private"}
]

# Flask app for private channel checking
flask_app = Flask(__name__)

@flask_app.route('/chk_id=<int:chat_id>', methods=['GET'])
def check_private_channels(chat_id):
    """Check if user is member of all private channels"""
    for channel in FORCE_JOIN_CHANNELS:
        if channel["type"] == "private":
            url = f"https://api.telegram.org/bot{BOT_TOKEN}/getChatMember"
            params = {"chat_id": channel["id"], "user_id": chat_id}
            try:
                response = requests.get(url, params=params, timeout=5)
                data = response.json()
                if data["ok"]:
                    status = data["result"]["status"]
                    if status not in ["member", "administrator", "creator"]:
                        return "False"
                else:
                    return "False"
            except:
                return "False"
    return "True"

def run_flask():
    """Run Flask in a separate thread"""
    flask_app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False)

# Database setup
def init_db():
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    
    # Users table
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (user_id INTEGER PRIMARY KEY, username TEXT, 
                  credits INTEGER DEFAULT 5, joined_date TEXT, 
                  searches_used INTEGER DEFAULT 0)''')
    
    # Redeem codes table
    c.execute('''CREATE TABLE IF NOT EXISTS redeem_codes
                 (code TEXT PRIMARY KEY, total_boxes INTEGER, 
                  credits_per_box INTEGER, boxes_left INTEGER, 
                  created_date TEXT)''')
    
    # Redeemed codes tracking
    c.execute('''CREATE TABLE IF NOT EXISTS redeemed_history
                 (user_id INTEGER, code TEXT, redeemed_date TEXT)''')
    
    conn.commit()
    conn.close()

init_db()

# Database helper functions
def add_user(user_id, username):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    try:
        c.execute("INSERT INTO users (user_id, username, joined_date) VALUES (?, ?, ?)",
                  (user_id, username or "Unknown", datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        conn.commit()
    except sqlite3.IntegrityError:
        pass
    conn.close()

def get_user_credits(user_id):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("SELECT credits FROM users WHERE user_id = ?", (user_id,))
    result = c.fetchone()
    conn.close()
    return result[0] if result else 0

def update_credits(user_id, credits):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("UPDATE users SET credits = credits + ? WHERE user_id = ?", (credits, user_id))
    conn.commit()
    conn.close()

def use_credit(user_id):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("UPDATE users SET credits = credits - 1, searches_used = searches_used + 1 WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()

def get_all_users():
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("SELECT user_id, username, joined_date FROM users")
    result = c.fetchall()
    conn.close()
    return result

def get_total_users():
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM users")
    result = c.fetchone()[0]
    conn.close()
    return result

# Check if user is subscribed to all channels
async def check_subscription(user_id, context):
    for channel in FORCE_JOIN_CHANNELS:
        try:
            if channel["type"] == "public":
                # Check public channel directly
                member = await context.bot.get_chat_member(channel["id"], user_id)
                if member.status not in ['member', 'administrator', 'creator']:
                    return False
            else:
                # Check private channel using local Flask endpoint
                response = requests.get(f"http://localhost:5000/chk_id={user_id}", timeout=5)
                is_member = response.text.strip() == "True"
                if not is_member:
                    return False
        except Exception as e:
            logger.error(f"Error checking subscription: {e}")
            return False
    return True

# Start command with funny welcome
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id
    username = user.username
    
    add_user(user_id, username)
    
    # Check subscription
    if not await check_subscription(user_id, context):
        keyboard = []
        for channel in FORCE_JOIN_CHANNELS:
            keyboard.append([InlineKeyboardButton(f"🔔 Join {channel['name']}", url=channel["link"])])
        keyboard.append([InlineKeyboardButton("✅ I Joined!", callback_data="check_subscription")])
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            "🚨 *HOLD UP!* 🚨\n\n"
            "You're trying to sneak in without joining our channels? 😏\n"
            "That's like showing up to a party without bringing snacks! 🍕\n\n"
            "👇 Join these channels first, then come back:",
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
        return
    
    welcome_messages = [
        f"🎉 Yo {user.first_name}! Welcome to the FBI... I mean, Number Info Bot! 🕵️\n\n"
        "We don't judge your stalking needs 😂\n"
        "Just here to help you find what you're looking for! 📱",
        
        f"🚀 Hey {user.first_name}! You just unlocked the Matrix! 🔓\n\n"
        "Time to become a digital detective! 🔍\n"
        "Your first 5 searches are on the house! 🎁",
        
        f"🎭 Welcome {user.first_name}! You've entered the Info-verse! 🌍\n\n"
        "Where numbers reveal secrets... legally, of course! 😉\n"
        "Type /help to see what magic tricks I can do! ✨"
    ]
    
    welcome = random.choice(welcome_messages)
    credits = get_user_credits(user_id)
    
    keyboard = [
        [InlineKeyboardButton("🔍 Search Number", callback_data="search_help")],
        [InlineKeyboardButton("💎 My Credits", callback_data="show_credits")],
        [InlineKeyboardButton("💰 Buy Credits", callback_data="buy_credits")],
        [InlineKeyboardButton("🎁 Redeem Code", callback_data="redeem_help")],
        [InlineKeyboardButton("ℹ️ Help", callback_data="help")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        f"{welcome}\n\n"
        f"💳 *Your Credits:* {credits}\n"
        f"🎯 *Status:* {'🔥 Premium User' if credits > 0 else '😢 Out of Credits'}\n\n"
        "What would you like to do?",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )

# Callback query handler
async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    
    await query.answer()
    
    if query.data == "check_subscription":
        if await check_subscription(user_id, context):
            await query.edit_message_text("✅ Awesome! You're in! Now use /start to begin! 🎉")
        else:
            await query.answer("❌ You still haven't joined all channels! Do it now! 😤", show_alert=True)
    
    elif query.data == "show_credits":
        credits = get_user_credits(user_id)
        await query.edit_message_text(
            f"💎 *Your Credits Dashboard*\n\n"
            f"💰 Available Credits: *{credits}*\n"
            f"🔍 Each search costs: *1 credit*\n\n"
            f"{'🎉 You have enough credits!' if credits > 0 else '😢 Time to recharge!'}",
            parse_mode='Markdown'
        )
    
    elif query.data == "buy_credits":
        keyboard = [
            [InlineKeyboardButton("💎 5 Credits - ₹20", callback_data="buy_5")],
            [InlineKeyboardButton("💎 15 Credits - ₹50", callback_data="buy_15")],
            [InlineKeyboardButton("💎 40 Credits - ₹100", callback_data="buy_40")],
            [InlineKeyboardButton("💎 100 Credits - ₹200", callback_data="buy_100")],
            [InlineKeyboardButton("🔙 Back", callback_data="back_home")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await query.edit_message_text(
            "💰 *Credit Packages* 💰\n\n"
            "Choose your power-up! 🚀\n\n"
            "After payment, send screenshot to admin\n"
            f"Contact: @YourPaymentUsername",
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
    
    elif query.data.startswith("buy_"):
        packages = {"buy_5": (5, 20), "buy_15": (15, 50), "buy_40": (40, 100), "buy_100": (100, 200)}
        credits, price = packages[query.data]
        await query.edit_message_text(
            f"💳 *Payment Details*\n\n"
            f"Package: {credits} Credits\n"
            f"Price: ₹{price}\n\n"
            f"📱 UPI ID: your-upi@bank\n"
            f"💰 QR Code: [Add your payment link]\n\n"
            f"After payment:\n"
            f"1️⃣ Take screenshot\n"
            f"2️⃣ Send to admin with your user ID: `{user_id}`\n"
            f"3️⃣ Get credits within 5 minutes!\n\n"
            f"Admin: @YourUsername",
            parse_mode='Markdown'
        )
    
    elif query.data == "help":
        help_text = await get_help_text(user_id)
        await query.edit_message_text(help_text, parse_mode='Markdown')
    
    elif query.data == "search_help":
        await query.edit_message_text(
            "🔍 *How to Search*\n\n"
            "Simply type:\n"
            "`/num 1234567890`\n\n"
            "Replace with any 10-digit number!\n"
            "Each search costs 1 credit 💎",
            parse_mode='Markdown'
        )
    
    elif query.data == "redeem_help":
        await query.edit_message_text(
            "🎁 *Redeem Gift Code*\n\n"
            "Got a code? Type:\n"
            "`/redeem YOUR_CODE`\n\n"
            "Example: `/redeem ABC123XYZ`\n\n"
            "💡 Codes are available during special events! 🎉",
            parse_mode='Markdown'
        )

async def get_help_text(user_id):
    is_admin = user_id == ADMIN_ID
    
    help_text = (
        "🤖 *Bot Commands* 🤖\n\n"
        "👤 *User Commands:*\n"
        "/start - Wake me up! 🌅\n"
        "/num <number> - Stalk a number 🔍\n"
        "/credits - Check your balance 💎\n"
        "/redeem <code> - Use gift code 🎁\n"
        "/help - Show this menu 📖\n"
    )
    
    if is_admin:
        help_text += (
            "\n👑 *Admin Commands:*\n"
            "/broadcast <message> - Message everyone 📢\n"
            "/stats - Bot statistics 📊\n"
            "/members - User list 👥\n"
            "/makeredeem - Create gift codes 🎁\n"
            "/addcredits <user_id> <amount> - Add credits ➕\n"
        )
    
    return help_text

# Help command
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    help_text = await get_help_text(user_id)
    await update.message.reply_text(help_text, parse_mode='Markdown')

# Number search command
async def search_number(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if not await check_subscription(user_id, context):
        await update.message.reply_text("❌ Please join all channels first! Use /start")
        return
    
    if not context.args:
        await update.message.reply_text("❌ Usage: `/num 1234567890`", parse_mode='Markdown')
        return
    
    number = context.args[0].strip()
    
    if not number.isdigit() or len(number) != 10:
        await update.message.reply_text("❌ Please provide a valid 10-digit number!")
        return
    
    credits = get_user_credits(user_id)
    
    if credits <= 0:
        keyboard = [[InlineKeyboardButton("💰 Buy Credits", callback_data="buy_credits")]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(
            "😢 *Oops! No credits left!*\n\n"
            "Time to refuel! 🚀\n"
            "Buy some credits to continue searching!",
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
        return
    
    searching_msg = await update.message.reply_text("🔍 Hacking into the mainframe... 💻\n⏳ Please wait...")
    
    try:
        response = requests.get(f"{API_URL}?number={number}&key={API_KEY}", timeout=10)
        data = response.json()
        
        if data.get('status') == 'success' and data.get('data', {}).get('result'):
            use_credit(user_id)
            result = data['data']['result'][0]
            
            info_text = (
                f"✅ *Information Found!*\n\n"
                f"📱 *Number:* `{result.get('mobile', 'N/A')}`\n"
                f"👤 *Name:* {result.get('name', 'N/A')}\n"
                f"👨 *Father:* {result.get('father_name', 'N/A')}\n"
                f"🆔 *ID:* `{result.get('id_number', 'N/A')}`\n"
                f"📧 *Email:* {result.get('email', 'N/A') or 'Not Available'}\n"
                f"📍 *Address:* {result.get('address', 'N/A')}\n"
                f"🌐 *Circle:* {result.get('circle', 'N/A')}\n"
                f"📞 *Alt Mobile:* {result.get('alt_mobile', 'N/A') or 'Not Available'}\n\n"
                f"💎 Credits Left: *{get_user_credits(user_id)}*"
            )
            
            await searching_msg.edit_text(info_text, parse_mode='Markdown')
        else:
            await searching_msg.edit_text(
                "❌ *No information found!*\n\n"
                "This number might be:\n"
                "• Not registered\n"
                "• Private\n"
                "• Invalid\n\n"
                "🔄 Try another number!\n"
                f"💎 Credits: {credits} (not deducted)"
            )
    except Exception as e:
        logger.error(f"Error searching number: {e}")
        await searching_msg.edit_text("⚠️ Something went wrong! Please try again later.")

# Credits command
async def credits_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    credits = get_user_credits(user_id)
    
    keyboard = [[InlineKeyboardButton("💰 Buy More Credits", callback_data="buy_credits")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        f"💎 *Your Credit Balance*\n\n"
        f"💰 Available: *{credits}* credits\n"
        f"🔍 Each search: *1 credit*\n\n"
        f"{'🎉 Keep searching!' if credits > 5 else '⚠️ Running low! Recharge soon!' if credits > 0 else '😢 Out of credits!'}",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )

# Redeem command
async def redeem_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if not context.args:
        await update.message.reply_text("❌ Usage: `/redeem YOUR_CODE`", parse_mode='Markdown')
        return
    
    code = context.args[0].upper()
    
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    
    # Check if code exists and has boxes left
    c.execute("SELECT credits_per_box, boxes_left FROM redeem_codes WHERE code = ?", (code,))
    result = c.fetchone()
    
    if not result:
        conn.close()
        await update.message.reply_text("❌ Invalid code! Check and try again.")
        return
    
    credits_per_box, boxes_left = result
    
    if boxes_left <= 0:
        conn.close()
        await update.message.reply_text("😢 This code has been fully redeemed! All boxes are gone!")
        return
    
    # Check if user already redeemed this code
    c.execute("SELECT * FROM redeemed_history WHERE user_id = ? AND code = ?", (user_id, code))
    if c.fetchone():
        conn.close()
        await update.message.reply_text("❌ You've already redeemed this code!")
        return
    
    # Redeem the code
    c.execute("UPDATE redeem_codes SET boxes_left = boxes_left - 1 WHERE code = ?", (code,))
    c.execute("INSERT INTO redeemed_history VALUES (?, ?, ?)", 
              (user_id, code, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    conn.close()
    
    update_credits(user_id, credits_per_box)
    
    await update.message.reply_text(
        f"🎉 *Congratulations!*\n\n"
        f"✅ Code redeemed successfully!\n"
        f"💎 You received: *{credits_per_box}* credits\n"
        f"💰 New balance: *{get_user_credits(user_id)}* credits\n\n"
        f"Happy searching! 🔍",
        parse_mode='Markdown'
    )

# Admin: Broadcast
async def broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if user_id != ADMIN_ID:
        await update.message.reply_text("❌ Admin only!")
        return
    
    if not context.args:
        await update.message.reply_text("Usage: `/broadcast Your message here`", parse_mode='Markdown')
        return
    
    message = ' '.join(context.args)
    users = get_all_users()
    success = 0
    failed = 0
    
    status_msg = await update.message.reply_text(f"📢 Broadcasting to {len(users)} users...")
    
    for user in users:
        try:
            await context.bot.send_message(user[0], f"📢 *Broadcast Message*\n\n{message}", parse_mode='Markdown')
            success += 1
        except:
            failed += 1
    
    await status_msg.edit_text(
        f"✅ *Broadcast Complete!*\n\n"
        f"✅ Sent: {success}\n"
        f"❌ Failed: {failed}",
        parse_mode='Markdown'
    )

# Admin: Stats
async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if user_id != ADMIN_ID:
        await update.message.reply_text("❌ Admin only!")
        return
    
    total_users = get_total_users()
    
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("SELECT SUM(searches_used) FROM users")
    total_searches = c.fetchone()[0] or 0
    c.execute("SELECT SUM(credits) FROM users")
    total_credits = c.fetchone()[0] or 0
    conn.close()
    
    await update.message.reply_text(
        f"📊 *Bot Statistics*\n\n"
        f"👥 Total Users: *{total_users}*\n"
        f"🔍 Total Searches: *{total_searches}*\n"
        f"💎 Total Credits: *{total_credits}*\n"
        f"📅 Date: {datetime.now().strftime('%Y-%m-%d')}",
        parse_mode='Markdown'
    )

# Admin: Members
async def members(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if user_id != ADMIN_ID:
        await update.message.reply_text("❌ Admin only!")
        return
    
    users = get_all_users()
    
    if not users:
        await update.message.reply_text("No users yet!")
        return
    
    member_list = "👥 *Member List*\n\n"
    for user in users[:50]:  # Show first 50
        member_list += f"• @{user[1] or 'Unknown'} | ID: `{user[0]}` | Joined: {user[2]}\n"
    
    if len(users) > 50:
        member_list += f"\n... and {len(users) - 50} more!"
    
    await update.message.reply_text(member_list, parse_mode='Markdown')

# Admin: Create redeem code
async def makeredeem(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if user_id != ADMIN_ID:
        await update.message.reply_text("❌ Admin only!")
        return
    
    if len(context.args) != 2:
        await update.message.reply_text(
            "Usage: `/makeredeem <total_boxes> <credits_per_box>`\n"
            "Example: `/makeredeem 100 2`",
            parse_mode='Markdown'
        )
        return
    
    try:
        total_boxes = int(context.args[0])
        credits_per_box = int(context.args[1])
    except:
        await update.message.reply_text("❌ Please provide valid numbers!")
        return
    
    code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
    total_amount = total_boxes * credits_per_box * 4  # Assuming ₹4 per credit
    
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("INSERT INTO redeem_codes VALUES (?, ?, ?, ?, ?)",
              (code, total_boxes, credits_per_box, total_boxes, 
               datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    conn.close()
    
    await update.message.reply_text(
        f"✅ *Code Created Successfully!*\n\n"
        f"🎁 Code: `{code}`\n"
        f"📦 Total Boxes: {total_boxes}\n"
        f"💎 Per Box: {credits_per_box} credits\n"
        f"💰 Total Value: ₹{total_amount}\n"
        f"📝 Command: `/redeem {code}`",
        parse_mode='Markdown'
    )

# Admin: Add credits to user
async def addcredits(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if user_id != ADMIN_ID:
        await update.message.reply_text("❌ Admin only!")
        return
    
    if len(context.args) != 2:
        await update.message.reply_text(
            "Usage: `/addcredits <user_id> <amount>`\n"
            "Example: `/addcredits 123456789 50`",
            parse_mode='Markdown'
        )
        return
    
    try:
        target_user = int(context.args[0])
        amount = int(context.args[1])
    except:
        await update.message.reply_text("❌ Please provide valid numbers!")
        return
    
    update_credits(target_user, amount)
    
    await update.message.reply_text(
        f"✅ *Credits Added!*\n\n"
        f"👤 User ID: `{target_user}`\n"
        f"💎 Added: {amount} credits\n"
        f"💰 New Balance: {get_user_credits(target_user)} credits",
        parse_mode='Markdown'
    )
    
    try:
        await context.bot.send_message(
            target_user,
            f"🎉 *Good News!*\n\n"
            f"You received {amount} credits!\n"
            f"💰 New balance: {get_user_credits(target_user)} credits\n\n"
            f"Thank you for your payment! 💖",
            parse_mode='Markdown'
        )
    except:
        pass

def main():
    # Start Flask server in background thread for private channel checking
    flask_thread = Thread(target=run_flask, daemon=True)
    flask_thread.start()
    logger.info("🌐 Flask server started for private channel checks")
    
    # Start Telegram bot
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("num", search_number))
    application.add_handler(CommandHandler("credits", credits_command))
    application.add_handler(CommandHandler("redeem", redeem_command))
    application.add_handler(CommandHandler("broadcast", broadcast))
    application.add_handler(CommandHandler("stats", stats))
    application.add_handler(CommandHandler("members", members))
    application.add_handler(CommandHandler("makeredeem", makeredeem))
    application.add_handler(CommandHandler("addcredits", addcredits))
    application.add_handler(CallbackQueryHandler(button_callback))
    
    # Start bot
    logger.info("🤖 Bot is running...")
    application.run_polling()

if __name__ == '__main__':
    main()
