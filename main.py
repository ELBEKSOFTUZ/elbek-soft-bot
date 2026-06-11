import logging
import sqlite3
from aiogram import Bot, Dispatcher, executor, types
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from aiogram.dispatcher.filters.state import State, StatesGroup
from aiogram.dispatcher import FSMContext
from aiogram.contrib.fsm_storage.memory import MemoryStorage

# --- SOZLAMALAR (SETTINGS) ---
API_TOKEN = '8833376973:AAGYe5gvjO1xPTFzBWybOlG532r2fxc606o'
ADMIN_ID = 8958302600 

# Aynan sizning @ELBEKSOFTUZ kanalingiz ma'lumotlar bazasi sifatida ulandi!
CHANNEL_ID = -1003966562310  

# MemoryStorage - Foydalanuvchilar siz bilan bog'lanish holatini eslab qolishi uchun kerak
storage = MemoryStorage()
bot = Bot(token=API_TOKEN)
dp = Dispatcher(bot, storage=storage)
logging.basicConfig(level=logging.INFO)

# --- BAZANI SOZLANISHI (DATABASE SETUP) ---
# 'elbeksoft.db' nomli SQLite baza fayli bilan ko'prik o'rnatiladi
conn = sqlite3.connect('elbeksoft.db', check_same_thread=False)
cursor = conn.cursor()

# Kanaldan tushadigan fayllar ombori jadvali
cursor.execute('''CREATE TABLE IF NOT EXISTS files 
                  (id INTEGER PRIMARY KEY, file_id TEXT UNIQUE, category TEXT, game_name TEXT, caption TEXT)''')

# Botga kirgan foydalanuvchilar bazasi jadvali
cursor.execute('''CREATE TABLE IF NOT EXISTS users 
                  (user_id INTEGER PRIMARY KEY, username TEXT, fullname TEXT)''')
conn.commit()

# --- STATUSLAR (STATES) ---
class FeedbackState(StatesGroup):
    waiting_for_message = State()

# --- ASOSIY MENYU (REPLY KEYBOARD) ---
def get_main_menu():
    markup = ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add("💻 Windows", "⚙️ Drivers", "📦 Soft", "🎮 Games", "📥 Torrent")
    # Bog'lanish uchun siz so'ragan yangi maxsus tugma
    markup.add("✍️ Contact Admin")
    return markup

# Standart bo'limlar uchun inline sahifalash tugmalari
def get_file_markup(cat, offset, total):
    markup = InlineKeyboardMarkup()
    if offset > 0:
        markup.insert(InlineKeyboardButton("⬅️", callback_data=f"page_{cat}_{offset-5}"))
    if offset + 5 < total:
        markup.insert(InlineKeyboardButton("➡️", callback_data=f"page_{cat}_{offset+5}"))
    return markup

# O'yinlar bo'limi uchun ichki inline sahifalash tugmalari
def get_game_markup(game_name, offset, total):
    markup = InlineKeyboardMarkup()
    if offset > 0:
        markup.insert(InlineKeyboardButton("⬅️", callback_data=f"gpage_{game_name}_{offset-5}"))
    if offset + 5 < total:
        markup.insert(InlineKeyboardButton("➡️", callback_data=f"gpage_{game_name}_{offset+5}"))
    return markup

# --- KANALGA TUSHGAN FAYLLARNI BAZAGA AVTOMATIK KO'CHIRISH ---
@dp.channel_post_handler(content_types=['document', 'video', 'photo'])
async def auto_save(message: types.Message):
    # Faqat belgilangan @ELBEKSOFTUZ kanalidan kelgan xabarlarni tekshiradi
    if message.chat.id != CHANNEL_ID: 
        return
    
    caption = (message.caption or "").lower()
    tags = [word.replace('#', '') for word in caption.split() if word.startswith('#')]
    
    cat_map = {
        "windows": "Windows", 
        "drivers": "Drivers", "drayverlar": "Drivers",
        "soft": "Soft", 
        "games": "Games", "o'yinlar": "Games",
        "torrent": "Torrent"
    }
    
    category = "Other"
    for tag in tags:
        if tag in cat_map:
            category = cat_map[tag]
            break
            
    game_name = "None"
    if category == "Games":
        # #games heshtegidan tashqari yozilgan ikkinchi heshtegni o'yin nomi qilib oladi (masalan: #gta_v)
        game_name = next((tag for tag in tags if tag not in ["games", "o'yinlar"]), "other")

    if message.document:
        file_id = message.document.file_id
    elif message.video:
        file_id = message.video.file_id
    elif message.photo:
        file_id = message.photo[-1].file_id
    else:
        return
    
    try:
        cursor.execute("INSERT OR IGNORE INTO files (file_id, category, game_name, caption) VALUES (?, ?, ?, ?)", 
                       (file_id, category, game_name, caption))
        conn.commit()
        logging.info(f"✅ Fayl muvaffaqiyatli saqlandi! Kategoriya: {category}, O'yin: {game_name}")
    except Exception as e: 
        logging.error(f"Baza xatoligi: {e}")

# --- ✍️ ADMIN BILAN BOG'LANISH TIZIMI ---
@dp.message_handler(lambda m: m.text == "✍️ Contact Admin")
async def contact_admin_start(message: types.Message):
    await message.answer("📝 Please write your message, question, or suggestion below.\n"
                         "I will deliver it directly to the administrator!",
                         reply_markup=types.ReplyKeyboardRemove())
    await FeedbackState.waiting_for_message.set()

@dp.message_handler(state=FeedbackState.waiting_for_message, content_types=types.ContentTypes.ANY)
async def forward_to_admin(message: types.Message, state: FSMContext):
    await state.finish()
    
    # Adminga foydalanuvchi ma'lumotlarini chiroyli qilib yuborish
    user_info = f"📩 New Message!\n\nFrom: {message.from_user.full_name}\nID: {message.from_user.id}\nUsername: @{message.from_user.username or 'No_Username'}\n\nMessage:\n"
    
    try:
        await bot.send_message(chat_id=ADMIN_ID, text=user_info)
        await message.forward(chat_id=ADMIN_ID) # xabarni adminga forward qilish
        await message.answer("✅ Your message has been sent successfully! The admin will reply to you soon.", reply_markup=get_main_menu())
    except Exception as e:
        await message.answer("❌ Error sending message. Please try again later.", reply_markup=get_main_menu())

# --- 📥 ADMINNING FOYDALANUVCHIGA JAVOB QAYTARISHI ---
@dp.message_handler(lambda m: m.reply_to_message and m.chat.id == ADMIN_ID, content_types=types.ContentTypes.ANY)
async def admin_reply_handler(message: types.Message):
    try:
        if message.reply_to_message.forward_from:
            target_user_id = message.reply_to_message.forward_from.id
        else:
            text = message.reply_to_message.text or ""
            lines = text.split("\n")
            target_user_id = None
            for line in lines:
                if line.startswith("ID: "):
                    target_user_id = int(line.replace("ID: ", "").strip())
                    break
        
        if target_user_id:
            await bot.send_message(chat_id=target_user_id, text=f"💬 Message from Admin:\n\n{message.text}")
            await message.reply("✅ Your reply has been delivered to the user!")
        else:
            await message.reply("❌ Could not determine User ID. Make sure you are replying to the forward block.")
    except Exception as e:
        await message.reply(f"❌ Failed to send reply: {e}")

# --- 🎮 O'YINLAR (GAMES) BO'LIMI HANDLERI ---
@dp.message_handler(lambda m: m.text == "🎮 Games")
async def games_menu(message: types.Message):
    cursor.execute("SELECT DISTINCT game_name FROM files WHERE category = ? AND game_name != ?", ("Games", "other"))
    games = cursor.fetchall()
    
    if not games:
        await message.answer("🎮 The Games section is currently empty.\n\nUpload a file to the channel with `#games #gta_v` hashtags!")
        return
        
    markup = InlineKeyboardMarkup(row_width=2)
    for game in games:
        markup.insert(InlineKeyboardButton(game[0].upper().replace('_', ' '), callback_data=f"game_{game[0]}_0"))
    await message.answer("🎮 Select the game you want:", reply_markup=markup)

@dp.callback_query_handler(lambda c: c.data.startswith('game_') or c.data.startswith('gpage_'))
async def show_game_parts(call: types.CallbackQuery):
    data = call.data.split('_')
    game_name = data[1]
    offset = int(data[2])
    
    cursor.execute("SELECT file_id, caption FROM files WHERE game_name = ? LIMIT 5 OFFSET ?", (game_name, offset))
    results = cursor.fetchall()
    cursor.execute("SELECT COUNT(*) FROM files WHERE game_name = ?", (game_name,))
    total = cursor.fetchone()[0]
    
    if not results:
        await call.answer("❌ Files not found.", show_alert=True)
        return
        
    text = f"📁 {game_name.upper().replace('_', ' ')} (Total: {total} parts, Page: {offset//5 + 1})"
    
    try:
        await call.message.edit_text(text, reply_markup=get_game_markup(game_name, offset, total))
    except:
        pass
        
    # Chat ID har doim to'g'ri aniqlanib, foydalanuvchiga shaxsiy chatiga xavfsiz yuboriladi
    chat_id = call.message.chat.id
    for file in results:
        try:
            await bot.send_document(chat_id=chat_id, document=file[0], caption=file[1][:100])
        except Exception as e: 
            logging.error(f"Fayl yuborishda xato (Games): {e}")
            continue

# --- 💻 STANDART KATEGORIYALARNI BOSHQARISH (Windows, Soft, Drivers, Torrent) ---
async def show_category_page(msg_or_call, cat, offset):
    cursor.execute("SELECT file_id, caption FROM files WHERE category = ? LIMIT 5 OFFSET ?", (cat, offset))
    results = cursor.fetchall()
    cursor.execute("SELECT COUNT(*) FROM files WHERE category = ?", (cat,))
    total = cursor.fetchone()[0]

    # Chat ID xatoligini to'liq bartaraf etuvchi toza qism
    if isinstance(msg_or_call, types.Message):
        chat_id = msg_or_call.chat.id
    else:
        chat_id = msg_or_call.message.chat.id

    if not results:
        if isinstance(msg_or_call, types.Message):
            await msg_or_call.answer("❌ There are no files in this section yet.")
        else:
            await msg_or_call.answer("❌ No more files found.", show_alert=True)
        return

    text = f"📁 {cat} Section (Total: {total} files, Page: {offset//5 + 1})"
    
    if isinstance(msg_or_call, types.Message):
        await msg_or_call.answer(text, reply_markup=get_file_markup(cat, offset, total))
    else:
        try:
            await msg_or_call.message.edit_text(text, reply_markup=get_file_markup(cat, offset, total))
        except:
            pass
    
    # Tsikl orqali fayllarni chatga chiqarish
    for file in results:
        try:
            await bot.send_document(chat_id=chat_id, document=file[0], caption=file[1][:100])
        except Exception as e: 
            logging.error(f"Fayl yuborishda xato ({cat}): {e}")
            continue

@dp.message_handler(lambda m: m.text in ["💻 Windows", "⚙️ Drivers", "📦 Soft", "📥 Torrent"])
async def category_handler(message: types.Message):
    mapping = {"💻 Windows": "Windows", "⚙️ Drivers": "Drivers", "📦 Soft": "Soft", "📥 Torrent": "Torrent"}
    cat = mapping.get(message.text)
    await show_category_page(message, cat, 0)

@dp.callback_query_handler(lambda c: c.data.startswith('page_'))
async def pagination_handler(call: types.CallbackQuery):
    _, cat, offset = call.data.split('_')
    await show_category_page(call, cat, int(offset))

# --- 🎛 MA'MURIYAT PANELI VA REAL VAQTDAGI STATISTIKA ---
@dp.message_handler(commands=['admin', 'stats'], user_id=ADMIN_ID)
async def admin_panel(message: types.Message):
    cursor.execute("SELECT COUNT(*) FROM files")
    total_files = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM users")
    total_users = cursor.fetchone()[0]
    
    admin_text = (
        "⚙️ **WELCOME TO THE ADMIN PANEL** ⚙️\n\n"
        f"📊 **Total Registered Users:** {total_users}\n"
        f"📁 **Total Files in Database:** {total_files}\n\n"
        "💡 *Tip: To reply to any user message, simply use Telegram's standard 'Reply' feature on their forwarded message.*"
    )
    await message.answer(admin_text, parse_mode="Markdown")

# --- START COMMAND (FOYDALANUVCHINI BAZAGA YIG'ISH TIZIMI) ---
@dp.message_handler(commands=['start'])
async def start_cmd(message: types.Message):
    try:
        # Kirgan odamni takrorlamasdan 'users' jadvaliga yozadi
        cursor.execute("INSERT OR IGNORE INTO users (user_id, username, fullname) VALUES (?, ?, ?)",
                       (message.from_user.id, message.from_user.username, message.from_user.full_name))
        conn.commit()
    except Exception as e:
        logging.error(f"Foydalanuvchini saqlashda xato: {e}")

    await message.answer("Welcome! Please select the section you need:", reply_markup=get_main_menu())

if __name__ == '__main__':
    executor.start_polling(dp, skip_updates=True)
