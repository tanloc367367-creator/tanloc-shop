import os, telebot, sqlite3, random, string, time, threading, datetime
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

# ================= CẤU HÌNH =================
BOT_TOKEN = os.environ.get('BOT_TOKEN', '9268542841:AAHJvJtXD7oXLfTlNeUyaSanWH5yni12DhQ') # Thay Token vào đây
ADMIN_ID = int(os.environ.get('ADMIN_ID', 8240363472))       # Thay ID Admin vào đây
BANK_INFO = "MOMO - PMC2605614200000037 - CAFE LINH PHƯƠNG LIRO"

bot = telebot.TeleBot(BOT_TOKEN)
last_click = {}
PRODUCT_NAME = "Key 1H"
PRODUCTS = {
    "1": {"name": "Key 1H (Lẻ)", "price_ctv": 500, "price_guest": 700, "hours": 1, "status": "active"},
    "2": {"name": "Combo 30 Key", "price_ctv": 13000, "price_guest": 20000, "hours": 1, "amount": 30, "status": "out_of_stock"}
}

# ================= TIỆN ÍCH & DATABASE =================
def now(): return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
def today(): return datetime.datetime.now().strftime("%Y-%m-%d")

def db(q, p=(), f=0, c=0):
    with sqlite3.connect('shop.db') as conn:
        cur = conn.cursor(); cur.execute(q, p)
        r = cur.fetchone() if f == 1 else cur.fetchall() if f == 2 else None
        if c: conn.commit()
    return r

def get_u(uid):
    r = db("SELECT ctv_username FROM logged WHERE user_id=?", (uid,), 1)
    return r[0] if r else None

def get_bal(uid, u=None):
    if u: return db("SELECT balance FROM ctv WHERE username=?", (u,), 1)[0]
    return db("SELECT balance FROM guests WHERE user_id=?", (uid,), 1)[0]

def add_bal(uid, amt, u=None):
    if u: db("UPDATE ctv SET balance=balance+? WHERE username=?", (amt, u), c=1)
    else: db("UPDATE guests SET balance=balance+? WHERE user_id=?", (amt, uid), c=1)

def is_admin(m): return m.from_user.id == ADMIN_ID
def is_blocked(uid): return db("SELECT user_id FROM blacklist WHERE user_id=?", (uid,), 1) is not None
def is_maintenance(): return (db("SELECT value FROM settings WHERE key='maintenance'", f=1) or ['off'])[0] == 'on'

def guard(m=None, c=None):
    uid = (c or m).from_user.id
    if is_blocked(uid): 
        if c: bot.answer_callback_query(c.id, "🚫 Bạn đã bị chặn!", True)
        return True
    if is_maintenance() and uid != ADMIN_ID:
        if c: bot.answer_callback_query(c.id, "🛠 Hệ thống đang bảo trì!", True)
        else: bot.reply_to(m, "🛠 Hệ thống đang bảo trì!")
        return True
    return False

# Khởi tạo DB
for schema in [
    "CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)",
    "CREATE TABLE IF NOT EXISTS guests (user_id INTEGER PRIMARY KEY, username TEXT, password TEXT, balance INTEGER DEFAULT 0, spent INTEGER DEFAULT 0, join_date TEXT)",
    "CREATE TABLE IF NOT EXISTS ctv (username TEXT PRIMARY KEY, password TEXT, balance INTEGER DEFAULT 0, status TEXT DEFAULT 'active', chat_id INTEGER, spent INTEGER DEFAULT 0)",
    "CREATE TABLE IF NOT EXISTS logged (user_id INTEGER PRIMARY KEY, ctv_username TEXT)",
    "CREATE TABLE IF NOT EXISTS keys (key_code TEXT PRIMARY KEY, owner TEXT, product TEXT, expiry_date TEXT)",
    "CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY AUTOINCREMENT, ctv_username TEXT, owner TEXT, action TEXT, amount INTEGER, detail TEXT, time TEXT, date TEXT)",
    "CREATE TABLE IF NOT EXISTS stock (key_code TEXT PRIMARY KEY, product TEXT)",
    "CREATE TABLE IF NOT EXISTS gift (code TEXT PRIMARY KEY, amount INTEGER, max INTEGER, used TEXT DEFAULT '')",
    "CREATE TABLE IF NOT EXISTS discounts (code TEXT PRIMARY KEY, percent INTEGER)",
    "CREATE TABLE IF NOT EXISTS user_discounts (user_id INTEGER PRIMARY KEY, code TEXT)",
    "CREATE TABLE IF NOT EXISTS blacklist (user_id INTEGER PRIMARY KEY)"
]: db(schema)
if not db("SELECT value FROM settings WHERE key='maintenance'", f=1): db("INSERT INTO settings VALUES ('maintenance', 'off')", c=1)

# ================= MENU =================
def get_menu_main(uid):
    u = get_u(uid)
    m = InlineKeyboardMarkup()
    m.row(InlineKeyboardButton("🛒 Mua Key", callback_data="m_mua"), InlineKeyboardButton("💰 Nạp Tiền", callback_data="m_nap"))
    m.row(InlineKeyboardButton("📜 Key Của Tôi", callback_data="m_list"), InlineKeyboardButton("💲 Bảng Giá", callback_data="m_gia"))
    m.row(InlineKeyboardButton("🏆 Top Nạp", callback_data="m_topnap"), InlineKeyboardButton("🎁 Giftcode", callback_data="m_gift"))
    if u: m.row(InlineKeyboardButton("🕒 Lịch Sử", callback_data="m_hist"), InlineKeyboardButton("🚪 Đăng Xuất", callback_data="m_out"))
    m.row(InlineKeyboardButton("🎮 Game (Tài Xỉu)", callback_data="m_game"), InlineKeyboardButton("🆘 Hỗ trợ", callback_data="m_support"))
    return m

@bot.message_handler(commands=['start', 'menu'])
def start(m):
    if guard(m): return
    uid = m.from_user.id
    if not get_u(uid) and not db("SELECT user_id FROM guests WHERE user_id=?", (uid,), 1):
        pw = ''.join(random.choices(string.ascii_letters + string.digits, k=6))
        db("INSERT INTO guests (user_id, username, password, join_date) VALUES (?, ?, ?, ?)", (uid, f"User_{uid}", pw, now()), c=1)
    u = get_u(uid)
    bot.reply_to(m, f"👋 Chào <b>{u or m.from_user.first_name}</b>!\n👇 Chọn chức năng:", parse_mode='HTML', reply_markup=get_menu_main(uid))

@bot.callback_query_handler(func=lambda c: c.data.startswith('m_'))
def menu_cb(c):
    if guard(c=c): return
    uid = c.from_user.id
    if time.time() - last_click.get(uid, 0) < 1.5: return bot.answer_callback_query(c.id, "⏳ Đợi 1 giây!", True)
    last_click[uid] = time.time()
    bot.answer_callback_query(c.id)
    
    u = get_u(uid)
    a, cid, mid = c.data.split('_')[1], c.message.chat.id, c.message.message_id
    m = InlineKeyboardMarkup().add(InlineKeyboardButton("🔙 Quay lại", callback_data="m_main"))
    
    if a == "main": bot.edit_message_text("👇 Chọn chức năng:", cid, mid, reply_markup=get_menu_main(uid))
    elif a == "out": 
        db("DELETE FROM logged WHERE user_id=?", (uid,), c=1)
        bot.edit_message_text("🚪 Đã đăng xuất.", cid, mid)
    elif a == "mua":
        for k, v in PRODUCTS.items():
            price = v['price_ctv'] if u else v['price_guest']
            m.add(InlineKeyboardButton(f"{v['name']} - {price:,}đ" + (" (Hết)" if v['status']=='out_of_stock' else ""), callback_data=f"buy_{k}"))
        bot.edit_message_text("🛒 <b>CỬA HÀNG</b>", cid, mid, parse_mode='HTML', reply_markup=m)
    elif a == "nap":
        m.add(InlineKeyboardButton("💳 Tạo Lệnh Nạp", callback_data="nap_create"))
        bot.edit_message_text(f"💰 <b>SỐ DƯ:</b> <code>{get_bal(uid, u):,}đ</code>", cid, mid, parse_mode='HTML', reply_markup=m)
    elif a == "gia":
        txt = "⚡ <b>BẢNG GIÁ</b> ⚡\n\n- Key 1H (Lẻ): 700Đ (CTV: 500Đ)\n- Combo 30 Key: 20K (CTV: 13K)"
        bot.edit_message_text(txt, cid, mid, parse_mode='HTML', reply_markup=m)
    elif a == "topnap":
        top = db("SELECT owner, SUM(amount) FROM history WHERE action='Nạp Tiền' GROUP BY owner ORDER BY SUM(amount) DESC LIMIT 5", f=2)
        txt = "🏆 <b>TOP NẠP</b>\n\n" + "".join([f"- {x[0]}: {x[1]:,}đ\n" for x in top]) if top else "Chưa có ai nạp."
        bot.edit_message_text(txt, cid, mid, parse_mode='HTML', reply_markup=m)
    elif a == "list":
        ks = db("SELECT key_code, product, expiry_date FROM keys WHERE owner=?", (u if u else str(uid),), 2)
        txt = "📜 <b>KEY CỦA BẠN</b>\n\n" + "".join([f"🟢 <code>{k[0]}</code> | {k[1]}\n📅 {k[2]}\n" for k in ks]) if ks else "📭 Bạn chưa có key!"
        bot.edit_message_text(txt, cid, mid, parse_mode='HTML', reply_markup=m)
    elif a == "hist" and u:
        h = db("SELECT action, amount, detail, time FROM history WHERE ctv_username=? ORDER BY id DESC LIMIT 5", (u,), 2)
        txt = "🕒 <b>LỊCH SỬ</b>\n\n" + "".join([f"🔹 {x[0]}: {x[1]:,}đ - {x[2]}\n⏰ {x[3]}\n" for x in h]) if h else "📭 Trống!"
        bot.edit_message_text(txt, cid, mid, parse_mode='HTML', reply_markup=m)
    elif a == "game":
        txt = "🎮 <b>GAME ĐỔI THƯỞNG</b>\nGõ lệnh để chơi:\n/taixiu [Số_Xu]\n/doanso [Số_Xu] (1-50)\n/keobuabao [Số_Xu]\n/dovui [Số_Xu]"
        bot.edit_message_text(txt, cid, mid, parse_mode='HTML', reply_markup=m)
    elif a == "support":
        bot.edit_message_text("🆘 Gõ lệnh: <code>/hotro [Nội dung]</code>", cid, mid, parse_mode='HTML', reply_markup=m)

# ================= XỬ LÝ MUA & NẠP =================
@bot.callback_query_handler(func=lambda c: c.data.startswith(('buy_', 'nap_')))
def process(c):
    if guard(c=c): return
    uid, u, cid, mid = c.from_user.id, get_u(c.from_user.id), c.message.chat.id, c.message.message_id
    
    if c.data.startswith('buy_'):
        pid = c.data.split('_')[1]
        if pid != "1": return bot.answer_callback_query(c.id, "❌ Sản phẩm này đã HẾT HÀNG!", True)
        p = PRODUCTS[pid]
        price = p['price_ctv'] if u else p['price_guest']
        
        # Check mã giảm giá
        disc = db("SELECT code FROM user_discounts WHERE user_id=?", (uid,), 1)
        if disc:
            percent = db("SELECT percent FROM discounts WHERE code=?", (disc[0],), 1)
            if percent:
                price = int(price * (100 - percent[0]) / 100)
                db("DELETE FROM user_discounts WHERE user_id=?", (uid,), c=1)
                bot.send_message(cid, f"🎟 Đã áp dụng mã giảm giá {percent[0]}%!")

        if get_bal(uid, u) < price: return bot.answer_callback_query(c.id, "❌ Số dư không đủ! Vui lòng nạp thêm.", True)
        
        stock = db("SELECT key_code FROM stock WHERE product=? LIMIT 1", (PRODUCT_NAME,), 1)
        if not stock: return bot.answer_callback_query(c.id, "❌ Kho đã HẾT KEY! Liên hệ Admin.", True)
        
        add_bal(uid, -price, u)
        db("DELETE FROM stock WHERE key_code=?", (stock[0],), c=1)
        exp = (datetime.datetime.now()+datetime.timedelta(hours=p['hours'])).strftime("%Y-%m-%d %H:%M")
        db("INSERT INTO keys (key_code, owner, product, expiry_date) VALUES (?, ?, ?, ?)", (stock[0], u if u else str(uid), p['name'], exp), c=1)
        db("INSERT INTO history (ctv_username, owner, action, amount, detail, time, date) VALUES (?, ?, 'Mua Key', ?, ?, ?, ?)", (u, u if u else str(uid), price, p['name'], now(), today()), c=1)
        
        bot.edit_message_text(f"🎉 <b>MUA THÀNH CÔNG!</b>\n💰 Còn lại: {get_bal(uid, u):,}đ\n\n🔑 Key: <code>{stock[0]}</code>", cid, mid, parse_mode='HTML', reply_markup=InlineKeyboardMarkup().add(InlineKeyboardButton("📜 Xem Key", callback_data="m_list")))
        
        if len(db("SELECT key_code FROM stock", f=2)) < 5:
            try: bot.send_message(ADMIN_ID, f"⚠️ <b>CẢNH BÁO:</b> Kho chỉ còn dưới 5 Key! Hãy nhập thêm bằng /themkho")
            except: pass

    elif c.data == "nap_create":
        bot.edit_message_text(f"💳 <b>NẠP TIỀN</b>\n<code>{BANK_INFO}</code>\nCú pháp: <code>NAP {u if u else uid}</code>\n\nSau khi CK, bấm nút dưới.", cid, mid, parse_mode='HTML', reply_markup=InlineKeyboardMarkup().row(InlineKeyboardButton("✅ Đã CK", callback_data="nap_done"), InlineKeyboardButton("🔙 Hủy", callback_data="m_nap")))
    elif c.data == "nap_done":
        bot.edit_message_text("✅ Đã ghi nhận. Đợi Admin duyệt.", cid, mid, reply_markup=InlineKeyboardMarkup().add(InlineKeyboardButton("🏠 Menu", callback_data="m_main")))
        try: bot.send_message(ADMIN_ID, f"🔔 <b>YÊU CẦU NẠP</b>\nUser: <code>{u if u else uid}</code>\n(ID: <code>{uid}</code>)\n👉 Duyệt: <code>/congtien</code>", parse_mode='HTML')
        except: pass

# ================= LỆNH KHÁCH HÀNG & GAME =================
@bot.message_handler(commands=['hotro', 'gift', 'giamgia', 'tangkey', 'logout'])
def user_cmds(m):
    if guard(m): return
    uid, u, cmd, p = m.from_user.id, get_u(uid := m.from_user.id), m.text.split()[0][1:], m.text.split()
    
    if cmd == 'logout':
        db("DELETE FROM logged WHERE user_id=?", (uid,), c=1)
        return bot.reply_to(m, "🚪 Đã đăng xuất.")
        
    if len(p) < 2: return bot.reply_to(m, f"❌ Thiếu thông tin cho lệnh /{cmd}!")
    
    if cmd == 'hotro':
        bot.reply_to(m, "✅ Đã gửi Admin!")
        try: bot.send_message(ADMIN_ID, f"🆘 <b>HỖ TRỢ</b>\nTừ: <code>{u if u else uid}</code>\nND: {m.text.split(maxsplit=1)[1]}")
        except: pass
        
    elif cmd == 'gift':
        code = p[1].upper()
        g = db("SELECT amount, max, used FROM gift WHERE code=?", (code,), 1)
        if not g: return bot.reply_to(m, "❌ Mã sai!")
        if str(u if u else uid) in g[2].split(','): return bot.reply_to(m, "❌ Đã dùng rồi!")
        if len(g[2].split(',')) >= g[1] and g[2]: return bot.reply_to(m, "❌ Hết lượt!")
        db("UPDATE gift SET used=? WHERE code=?", (f"{g[2]},{u if u else uid}" if g[2] else str(u if u else uid), code), c=1)
        add_bal(uid, g[0], u)
        bot.reply_to(m, f"🎁 Nhận <b>{g[0]:,}đ</b>!", parse_mode='HTML')
        
    elif cmd == 'giamgia':
        d = db("SELECT percent FROM discounts WHERE code=?", (p[1].upper(),), 1)
        if not d: return bot.reply_to(m, "❌ Mã không tồn tại!")
        db("INSERT OR REPLACE INTO user_discounts (user_id, code) VALUES (?, ?)", (u if u else uid, p[1].upper()), c=1)
        bot.reply_to(m, f"✅ Đã áp dụng mã giảm <b>{d[0]}%</b> cho lần mua tới!", parse_mode='HTML')
        
    elif cmd == 'tangkey':
        if len(p) < 3: return bot.reply_to(m, "❌ /tangkey [Mã_Key] [ID/Tên]")
        k = db("SELECT owner FROM keys WHERE key_code=?", (p[1],), 1)
        if not k or str(k[0]) != str(u if u else uid): return bot.reply_to(m, "❌ Key không tồn tại hoặc không phải của bạn!")
        t_id = db("SELECT user_id FROM guests WHERE user_id=? OR username=?", (int(p[2]), p[2]) if p[2].isdigit() else (0, p[2]), 1)
        if not t_id: return bot.reply_to(m, "❌ Không tìm thấy người nhận!")
        db("UPDATE keys SET owner=? WHERE key_code=?", (str(t_id[0]), p[1]), c=1)
        bot.reply_to(m, "🎁 Đã tặng Key!")
        try: bot.send_message(t_id[0], f"🎁 Bạn nhận được Key: <code>{p[1]}</code>", parse_mode='HTML')
        except: pass

@bot.message_handler(commands=['taixiu', 'doanso', 'keobuabao', 'dovui'])
def game_cmds(m):
    if guard(m): return
    uid, u = m.from_user.id, get_u(m.from_user.id)
    p = m.text.split()
    if len(p) < 2 or not p[1].isdigit() or int(p[1]) < 100: return bot.reply_to(m, "❌ Cú pháp: /[tên_game] [Số_Xu] (Tối thiểu 100)")
    
    bet = int(p[1])
    if get_bal(uid, u) < bet: return bot.reply_to(m, "❌ Số dư không đủ!")
    
    cmd = p[0][1:]
    win, msg = False, ""
    
    if cmd == 'taixiu':
        d1, d2, d3 = random.randint(1,6), random.randint(1,6), random.randint(1,6)
        total = d1 + d2 + d3
        win = total >= 11 # Tài
        msg = f"🎲 Xúc xắc: {d1}-{d2}-{d3} (Tổng {total}) -> <b>{'TÀI' if win else 'XỈU'}</b>"
    elif cmd == 'doanso':
        bot_num = random.randint(1, 50)
        win = bot_num == random.randint(1, 50) # Tỉ lệ ngẫu nhiên 1/50
        msg = f"🔢 Bot ra số: <b>{bot_num}</b>"
    elif cmd == 'keobuabao':
        bot_choice = random.choice(["Búa", "Kéo", "Bao"])
        win = random.choice([True, False])
        msg = f"✊ Bot chọn: <b>{bot_choice}</b>"
    elif cmd == 'dovui':
        win = random.choice([True, False])
        msg = "🎰 Quay số may mắn..."

    if win:
        add_bal(uid, bet, u) # Thắng nhận lại vốn + tiền thưởng
        bot.reply_to(m, f"{msg}\n🎉 Bạn đã THẮNG và nhận được <b>{bet*2:,}đ</b>!", parse_mode='HTML')
    else:
        add_bal(uid, -bet, u)
        bot.reply_to(m, f"{msg}\n😢 Bạn đã THUA và mất <b>{bet:,}đ</b>!", parse_mode='HTML')

# ================= LỆNH ADMIN =================
@bot.message_handler(commands=['congtien', 'trutien', 'themctv', 'checktkkhach', 'khoactv', 'mokhoactv', 'themkho', 'checkkho', 'taogiamgia', 'taogift', 'doanhthu', 'thongke', 'thongbao', 'tuchoi', 'block', 'unblock', 'baotri', 'backup'])
def admin_cmds(m):
    if not is_admin(m): return
    cmd, p = m.text.split()[0][1:], m.text.split()

    if cmd == 'themkho' and len(p) > 1:
        keys = p[1].split(',')
        for k in keys: db("INSERT OR IGNORE INTO stock (key_code, product) VALUES (?, ?)", (k.strip(), PRODUCT_NAME), c=1)
        bot.reply_to(m, f"✅ Đã thêm {len(keys)} Key vào kho.")
    elif cmd == 'checkkho':
        stock = db("SELECT key_code FROM stock", f=2)
        bot.reply_to(m, f"📦 Kho có {len(stock)} Key:\n" + "\n".join([f"- {s[0]}" for s in stock]))
    elif cmd == 'taogift' and len(p) > 3:
        db("INSERT OR REPLACE INTO gift VALUES (?, ?, ?, '')", (p[1].upper(), int(p[2]), int(p[3])), c=1)
        bot.reply_to(m, "✅ Đã tạo Giftcode.")
    elif cmd == 'taogiamgia' and len(p) > 2:
        db("INSERT OR REPLACE INTO discounts VALUES (?, ?)", (p[1].upper(), int(p[2])), c=1)
        bot.reply_to(m, "✅ Đã tạo mã giảm giá.")
    elif cmd == 'themctv' and len(p) > 2:
        db("INSERT OR IGNORE INTO ctv (username, password) VALUES (?, ?)", (p[1], p[2]), c=1)
        bot.reply_to(m, "✅ Đã tạo TK CTV.")
    elif cmd == 'baotri' and len(p) > 1:
        db("UPDATE settings SET value=? WHERE key='maintenance'", (p[1],), c=1)
        bot.reply_to(m, f"✅ Bảo trì: {p[1]}")
    elif cmd == 'doanhthu':
        rev = db("SELECT SUM(amount) FROM history WHERE action='Mua Key' AND date=?", (today(),), 1)[0] or 0
        bot.reply_to(m, f"📊 Doanh thu hôm nay: {rev:,}đ")
    elif cmd == 'thongke':
        g_cnt = db("SELECT COUNT(*) FROM guests", f=1)[0]
        c_cnt = db("SELECT COUNT(*) FROM ctv", f=1)[0]
        bot.reply_to(m, f"📈 Khách: {g_cnt} | CTV: {c_cnt}")
    elif cmd == 'thongbao' and len(p) > 1:
        msg = m.text.split(maxsplit=1)[1]
        users = [r[0] for r in db("SELECT user_id FROM guests", f=2)] + [r[0] for r in db("SELECT chat_id FROM ctv WHERE chat_id IS NOT NULL", f=2)]
        for u in set(users):
            try: bot.send_message(u, f"📢 <b>THÔNG BÁO:</b>\n{msg}", parse_mode='HTML')
            except: pass
        bot.reply_to(m, "✅ Đã gửi thông báo.")
    elif cmd == 'block' and len(p) > 1:
        db("INSERT OR IGNORE INTO blacklist VALUES (?)", (int(p[1]),), c=1)
        bot.reply_to(m, "🚫 Đã block.")
    elif cmd == 'unblock' and len(p) > 1:
        db("DELETE FROM blacklist WHERE user_id=?", (int(p[1]),), c=1)
        bot.reply_to(m, "✅ Đã unblock.")

# ================= CHẠY NGẦM & BÁO CÁO =================
def auto_report():
    while True:
        now_time = datetime.datetime.now()
        # Chạy báo cáo vào đúng 23:59
        if now_time.hour == 23 and now_time.minute == 59:
            rev = db("SELECT SUM(amount) FROM history WHERE action='Mua Key' AND date=?", (today(),), 1)[0] or 0
            try: 
                bot.send_message(ADMIN_ID, f"📊 <b>BÁO CÁO CUỐI NGÀY</b>\nDoanh thu hôm nay: {rev:,}đ", parse_mode='HTML')
            except: 
                pass
            time.sleep(60) # Ngủ 60s để tránh gửi trùng lặp trong cùng 1 phút
        time.sleep(30)

# Khởi chạy luồng chạy ngầm
threading.Thread(target=auto_report, daemon=True).start()

print("Bot đang chạy...")
bot.infinity_polling()
