import os, telebot, sqlite3, random, string, time
from datetime import datetime, timedelta
from flask import Flask, request
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

BOT_TOKEN = os.environ.get('BOT_TOKEN', '9268542841:AAHJvJtXD7oXLfTlNeUyaSanWH5yni12DhQ')
ADMIN_ID = int(os.environ.get('ADMIN_ID', 8240363472))
ADMIN_USERNAME = os.environ.get('ADMIN_USERNAME', 'tanloc367')
BANK_INFO = os.environ.get('BANK_INFO', 'MB Bank - PMC2605614200000037 - CAFE LINH PHƯƠNG LIRO')

bot = telebot.TeleBot(BOT_TOKEN)
app = Flask(__name__)
last_click = {}

# Tên sản phẩm cố định để dễ quản lý kho
PRODUCT_NAME = "Key 1H (Lẻ)"
PRODUCTS = {
    "1": {"name": PRODUCT_NAME, "price_ctv": 500, "price_guest": 700, "hours": 1, "amount": 1, "status": "active"},
    "2": {"name": "Key 1H (SLL)", "price_ctv": 400, "price_guest": 600, "hours": 1, "amount": 1, "status": "out_of_stock"},
    "3": {"name": "Combo 30 Key", "price_ctv": 13000, "price_guest": 20000, "hours": 1, "amount": 30, "status": "out_of_stock"},
    "4": {"name": "Combo 50 Key", "price_ctv": 22000, "price_guest": 27000, "hours": 1, "amount": 50, "status": "out_of_stock"}
}

def now(): return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
def is_ad(m): return m.from_user.id == ADMIN_ID
def get_u(uid): 
    r = db("SELECT ctv_username FROM logged WHERE user_id=?", (uid,), 1)
    return r[0] if r else None

def db(q, p=(), f=0, c=0):
    conn = sqlite3.connect('shop.db'); cur = conn.cursor(); cur.execute(q, p)
    r = cur.fetchone() if f==1 else cur.fetchall() if f==2 else None
    if c: conn.commit()
    conn.close(); return r

def is_maintenance():
    return db("SELECT value FROM settings WHERE key='maintenance'", f=1)[0] == 'on'

# Khởi tạo Database
db('''CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)''')
db('''CREATE TABLE IF NOT EXISTS guests (user_id INTEGER PRIMARY KEY, username TEXT, password TEXT, balance INTEGER DEFAULT 0, spent INTEGER DEFAULT 0, join_date TEXT)''')
db('''CREATE TABLE IF NOT EXISTS ctv (username TEXT PRIMARY KEY, password TEXT, balance INTEGER DEFAULT 0, status TEXT DEFAULT 'active', chat_id INTEGER, spent INTEGER DEFAULT 0, warn_count INTEGER DEFAULT 0)''')
db('''CREATE TABLE IF NOT EXISTS logged (user_id INTEGER PRIMARY KEY, ctv_username TEXT)''')
db('''CREATE TABLE IF NOT EXISTS keys (key_code TEXT PRIMARY KEY, owner TEXT, product TEXT, expiry_date TEXT, status TEXT DEFAULT 'active')''')
db('''CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY AUTOINCREMENT, ctv_username TEXT, owner TEXT, action TEXT, amount INTEGER, detail TEXT, time TEXT)''')
db('''CREATE TABLE IF NOT EXISTS stock (key_code TEXT PRIMARY KEY, product TEXT)''')
db('''CREATE TABLE IF NOT EXISTS gift (code TEXT PRIMARY KEY, amount INTEGER, max INTEGER, used TEXT DEFAULT '')''')
for col in ["username TEXT", "password TEXT", "join_date TEXT"]:
    try: db(f"ALTER TABLE guests ADD COLUMN {col}", c=1)
    except: pass
if not db("SELECT value FROM settings WHERE key='maintenance'", f=1): db("INSERT INTO settings (key, value) VALUES ('maintenance', 'off')", c=1)

# ================= MENU =================
def get_menu_main(uid):
    u = get_u(uid)
    m = InlineKeyboardMarkup()
    m.row(InlineKeyboardButton("🛒 Mua Key", callback_data="m_mua"), InlineKeyboardButton("💰 Nạp Tiền", callback_data="m_nap"))
    m.row(InlineKeyboardButton("📜 Key Của Tôi", callback_data="m_list"), InlineKeyboardButton("💲 Bảng Giá", callback_data="m_gia"))
    m.row(InlineKeyboardButton("🏆 Top Nạp", callback_data="m_topnap"), InlineKeyboardButton("🎁 Giftcode", callback_data="m_gift"))
    if u: m.row(InlineKeyboardButton("🕒 Lịch Sử", callback_data="m_hist"), InlineKeyboardButton("🚪 Đăng Xuất", callback_data="m_out"))
    m.row(InlineKeyboardButton("🆘 Hỗ trợ", callback_data="m_support"))
    return m

@bot.message_handler(commands=['start'])
def start(msg):
    # Đã sửa: Chặn tất cả mọi người kể cả Admin khi bảo trì
    if is_maintenance(): 
        return bot.reply_to(msg, "🛠 Hệ thống đang bảo trì, vui lòng quay lại sau!")
    
    u = get_u(msg.from_user.id)
    if not u and not db("SELECT user_id FROM guests WHERE user_id=?", (msg.from_user.id,), 1):
        un = f"@{msg.from_user.username}" if msg.from_user.username else f"User_{msg.from_user.id}"
        pw = ''.join(random.choices(string.ascii_letters + string.digits, k=6))
        db("INSERT INTO guests (user_id, username, password, join_date) VALUES (?, ?, ?, ?)", (msg.from_user.id, un, pw, now()), c=1)
        
    bot.reply_to(msg, f"👋 Chào <b>{u if u else msg.from_user.first_name}</b>!\n👇 Chọn chức năng:", parse_mode='HTML', reply_markup=get_menu_main(msg.from_user.id))

@bot.message_handler(commands=['login'])
def login(msg):
    if is_maintenance(): return bot.reply_to(msg, "🛠 Hệ thống đang bảo trì!")
    p = msg.text.split()
    if len(p) < 3: return bot.reply_to(msg, "❌ /login [tk] [mk]")
    acc = db("SELECT password, status FROM ctv WHERE username=?", (p[1],), 1)
    if not acc or acc[0] != p[2]: return bot.reply_to(msg, "❌ Sai tk/mk!")
    if acc[1] == 'locked': return bot.reply_to(msg, "🚫 Đã bị khóa!")
    
    db("DELETE FROM logged WHERE user_id=?", (msg.from_user.id,), c=1)
    db("INSERT INTO logged (user_id, ctv_username) VALUES (?, ?)", (msg.from_user.id, p[1]), c=1)
    db("UPDATE ctv SET chat_id=? WHERE username=?", (msg.from_user.id, p[1]), c=1)
    bot.reply_to(msg, f"✅ Đăng nhập CTV <b>{p[1]}</b>!", parse_mode='HTML', reply_markup=get_menu_main(msg.from_user.id))

# ================= CALLBACK MENU =================
@bot.callback_query_handler(func=lambda c: c.data.startswith('m_'))
def menu_cb(c):
    if is_maintenance(): return bot.answer_callback_query(c.id, "🛠 Hệ thống đang bảo trì!", show_alert=True)
    uid, u = c.from_user.id, get_u(c.from_user.id)
    if time.time() - last_click.get(uid, 0) < 1: return bot.answer_callback_query(c.id, "⏳ Từ từ thôi!")
    last_click[uid] = time.time(); bot.answer_callback_query(c.id)
    a, cid, mid = c.data.split('_')[1], c.message.chat.id, c.message.message_id
    m = InlineKeyboardMarkup().add(InlineKeyboardButton("🔙 Quay lại", callback_data="m_main"))

    if a == "main": bot.edit_message_text("👇 Chọn chức năng:", cid, mid, reply_markup=get_menu_main(uid))
    elif a == "out": db("DELETE FROM logged WHERE user_id=?", (uid,), c=1); bot.edit_message_text("🚪 Đã đăng xuất.", cid, mid)
    
    elif a == "mua":
        for k, v in PRODUCTS.items():
            price = v['price_ctv'] if u else v['price_guest']
            btn_txt = f"{v['name']} - {price:,}đ"
            if v['status'] == 'out_of_stock': btn_txt += " (Hết Key)"
            m.add(InlineKeyboardButton(btn_txt, callback_data=f"buy_{k}"))
        bot.edit_message_text("🛒 <b>CỬA HÀNG KEY</b>\nChọn sản phẩm:", cid, mid, parse_mode='HTML', reply_markup=m)
        
    elif a == "nap":
        bal = db("SELECT balance FROM ctv WHERE username=?", (u,), 1)[0] if u else db("SELECT balance FROM guests WHERE user_id=?", (uid,), 1)[0]
        m.add(InlineKeyboardButton("💳 Tạo Lệnh Nạp", callback_data="nap_create"))
        bot.edit_message_text(f"💰 <b>SỐ DƯ CỦA BẠN:</b> <code>{bal:,}đ</code>", cid, mid, parse_mode='HTML', reply_markup=m)
        
    elif a == "gia":
        if u: 
            txt = ("⚡ <b>TÂN LỘC SHOP</b> ⚡\n"
                   "👑 <b>BẢNG GIÁ KEY CTV</b> 👑\n\n"
                   "💙 <b>ll. BẢNG GIÁ KEY (STK)</b>\n\n"
                   "- Key 1H (Lẻ): 500Đ\n"
                   "- Key 1H (SLL): 400Đ\n\n"
                   "👑 <b>llll. BẢNG GIÁ KEY SLL (STK)</b>\n\n"
                   "- KEY 1H 30KEY: 13K\n"
                   "- KEY 1H 50KEY: 22K\n\n"
                   "🔥 <b>TÂN LỘC SHOP – GIÁ TỐT, HỖ TRỢ TẬN TÂM!</b> 🔥")
        else:
            txt = ("⚡ <b>TÂN LỘC SHOP</b> ⚡\n"
                   "👑 <b>BẢNG GIÁ KEY STK</b> 👑\n\n"
                   "💙 <b>ll. BẢNG GIÁ KEY (STK)</b>\n\n"
                   "- Key 1H (Lẻ): 700Đ\n"
                   "- Key 1H (SLL): 600Đ\n\n"
                   "👑 <b>llll. BẢNG GIÁ KEY SLL (STK)</b>\n\n"
                   "- KEY 1H 30KEY: 20K\n"
                   "- KEY 1H 50KEY: 27K\n\n"
                   "🔥 <b>TÂN LỘC SHOP – GIÁ TỐT, HỖ TRỢ TẬN TÂM!</b> 🔥")
        bot.edit_message_text(txt, cid, mid, parse_mode='HTML', reply_markup=m)
        
    elif a == "topnap":
        top_c = db("SELECT ctv_username, SUM(amount) FROM history WHERE action='Nạp Tiền' AND ctv_username IS NOT NULL GROUP BY ctv_username ORDER BY SUM(amount) DESC LIMIT 3", f=2)
        top_g = db("SELECT owner, SUM(amount) FROM history WHERE action='Nạp Tiền' AND ctv_username IS NULL GROUP BY owner ORDER BY SUM(amount) DESC LIMIT 3", f=2)
        txt = "🏆 <b>TOP NẠP</b>\n"
        if top_c: txt += "\n👑 <b>CTV:</b>\n" + "".join([f"- {x[0]}: {x[1]:,}đ\n" for x in top_c])
        if top_g: txt += "\n👤 <b>Khách:</b>\n" + "".join([f"- {x[0]}: {x[1]:,}đ\n" for x in top_g])
        if not top_c and not top_g: txt += "\nChưa có ai nạp tiền."
        bot.edit_message_text(txt, cid, mid, parse_mode='HTML', reply_markup=m)
        
    elif a == "list":
        ks = db("SELECT key_code, product, expiry_date FROM keys WHERE owner=?", (u if u else uid,), 2)
        txt = "📜 <b>KEY CỦA BẠN</b>\n\n" + "".join([f"🟢 <code>{k[0]}</code> | {k[1]}\n📅 {k[2]}\n" for k in ks]) if ks else "📭 Bạn chưa có key!"
        bot.edit_message_text(txt, cid, mid, parse_mode='HTML', reply_markup=m)
        
    elif a == "hist" and u:
        h = db("SELECT action, amount, detail, time FROM history WHERE ctv_username=? ORDER BY id DESC LIMIT 5", (u,), 2)
        txt = "🕒 <b>LỊCH SỬ</b>\n\n" + "".join([f"🔹 {x[0]}: {x[1]:,}đ - {x[2]}\n⏰ {x[3]}\n" for x in h]) if h else "📭 Trống!"
        bot.edit_message_text(txt, cid, mid, parse_mode='HTML', reply_markup=m)
        
    elif a == "support": bot.edit_message_text("🆘 Gõ lệnh: <code>/hotro [Nội dung]</code> để gửi Admin.", cid, mid, parse_mode='HTML', reply_markup=m)

# ================= XỬ LÝ MUA & NẠP =================
@bot.callback_query_handler(func=lambda c: c.data.startswith(('buy_', 'nap_', 'ext_')))
def process(c):
    if is_maintenance(): return bot.answer_callback_query(c.id, "🛠 Hệ thống đang bảo trì!", show_alert=True)
    uid, u = c.from_user.id, get_u(c.from_user.id)
    cid, mid = c.message.chat.id, c.message.message_id
    
    if c.data.startswith('buy_'):
        pid = c.data.split('_')[1] 
        if pid != "1":
            return bot.answer_callback_query(c.id, "❌ Sản phẩm này đã HẾT KEY! Vui lòng chọn gói Key 1H.", show_alert=True)
            
        p = PRODUCTS[pid]
        price = p['price_ctv'] if u else p['price_guest']
        bal = db("SELECT balance FROM ctv WHERE username=?", (u,), 1)[0] if u else db("SELECT balance FROM guests WHERE user_id=?", (uid,), 1)[0]
        
        if bal < price: return bot.answer_callback_query(c.id, "❌ Số dư không đủ! Vui lòng nạp thêm.", True)
        
        # KIỂM TRA KHO KEY: Lấy 1 key từ kho
        stock_key = db("SELECT key_code FROM stock WHERE product=? LIMIT 1", (PRODUCT_NAME,), 1)
        if not stock_key:
            return bot.answer_callback_query(c.id, "❌ Kho đã HẾT KEY 1H! Vui lòng liên hệ Admin để nhập thêm.", True)
        
        real_key = stock_key[0]
        
        # Trừ tiền
        if u: db("UPDATE ctv SET balance=balance-?, spent=spent+? WHERE username=?", (price, price, u), c=1)
        else: db("UPDATE guests SET balance=balance-?, spent=spent+? WHERE user_id=?", (price, price, uid), c=1)
        
        db("INSERT INTO history (ctv_username, owner, action, amount, detail, time) VALUES (?, ?, 'Mua Key', ?, ?, ?)", (u, u if u else uid, price, p['name'], now()), c=1)
        
        # Xóa key khỏi kho và thêm vào danh sách key của người mua
        db("DELETE FROM stock WHERE key_code=?", (real_key,), c=1)
        expiry = (datetime.now()+timedelta(hours=p['hours'])).strftime("%Y-%m-%d %H:%M")
        db("INSERT INTO keys (key_code, owner, product, expiry_date) VALUES (?, ?, ?, ?)", (real_key, u if u else uid, p['name'], expiry), c=1)
            
        txt = (f"🎉 <b>MUA THÀNH CÔNG!</b>\n"
               f"📦 Sản phẩm: {p['name']}\n"
               f"💰 Số dư còn lại: {bal-price:,}đ\n\n"
               f"🔑 <b>Key của bạn là:</b>\n"
               f"<code>{real_key}</code>")
               
        bot.edit_message_text(txt, cid, mid, parse_mode='HTML', reply_markup=InlineKeyboardMarkup().add(InlineKeyboardButton("📜 Xem Key Của Tôi", callback_data="m_list")))
        
    elif c.data == "nap_create":
        bot.edit_message_text(f"💳 <b>NẠP TIỀN</b>\n<code>{BANK_INFO}</code>\nCú pháp: <code>NAP {u if u else uid}</code>\n\nSau khi chuyển khoản, bấm nút bên dưới.", cid, mid, parse_mode='HTML', reply_markup=InlineKeyboardMarkup().row(InlineKeyboardButton("✅ Đã CK", callback_data="nap_done"), InlineKeyboardButton("🔙 Hủy", callback_data="m_nap")))
        
    elif c.data == "nap_done":
        bot.edit_message_text(f"✅ Liên hệ <b>@{ADMIN_USERNAME}</b> gửi bill để duyệt.", cid, mid, parse_mode='HTML', reply_markup=InlineKeyboardMarkup().add(InlineKeyboardButton("🏠 Menu", callback_data="m_main")))
        try: bot.send_message(ADMIN_ID, f"🔔 <b>YÊU CẦU NẠP TIỀN</b>\nUser: <code>{u if u else uid}</code>\nDuyệt: <code>/congtien {u if u else uid} [Số_tiền]</code>", parse_mode='HTML')
        except: pass

# ================= LỆNH KHÁCH HÀNG =================
@bot.message_handler(commands=['hotro'])
def hotro(m):
    if is_maintenance(): return
    u = get_u(m.from_user.id) or m.from_user.id
    if len(m.text.split()) < 2: return bot.reply_to(m, "❌ /hotro [Nội dung]")
    bot.reply_to(m, "✅ Đã gửi Admin!")
    try: bot.send_message(ADMIN_ID, f"🆘 <b>HỖ TRỢ</b>\nTừ: <code>{u}</code>\nNội dung: {m.text.split(maxsplit=1)[1]}")
    except: pass

@bot.message_handler(commands=['gift'])
def gift(m):
    if is_maintenance(): return
    u = get_u(m.from_user.id) or m.from_user.id
    if len(m.text.split()) < 2: return
    code = m.text.split()[1].upper()
    g = db("SELECT amount, max, used FROM gift WHERE code=?", (code,), 1)
    if not g: return bot.reply_to(m, "❌ Mã sai!")
    if str(u) in g[2].split(','): return bot.reply_to(m, "❌ Đã dùng rồi!")
    if len(g[2].split(',')) >= g[1] and g[2]: return bot.reply_to(m, "❌ Hết lượt!")
    used = f"{g[2]},{u}" if g[2] else str(u)
    db("UPDATE gift SET used=? WHERE code=?", (used, code), c=1)
    if get_u(m.from_user.id): db("UPDATE ctv SET balance=balance+? WHERE username=?", (g[0], u), c=1)
    else: db("UPDATE guests SET balance=balance+? WHERE user_id=?", (g[0], u), c=1)
    bot.reply_to(m, f"🎁 Nhận <b>{g[0]:,}đ</b>!", parse_mode='HTML')

# ================= ADMIN COMMANDS =================
@bot.message_handler(commands=['checktkkhach'])
def check_tk(m):
    if not is_ad(m): return
    p = m.text.split()
    if len(p) < 2: return bot.reply_to(m, "❌ /checktkkhach [ID hoặc Tên]")
    target = p[1]
    g = db("SELECT user_id, username, password, balance, join_date FROM guests WHERE user_id=?", (int(target),), 1) if target.isdigit() else db("SELECT user_id, username, password, balance, join_date FROM guests WHERE username=?", (target,), 1)
    if not g: return bot.reply_to(m, "❌ Không tìm thấy khách hàng!")
    
    nap = db("SELECT SUM(amount) FROM history WHERE owner=? AND action='Nạp Tiền'", (str(g[0]),), 1)[0] or 0
    top = db("SELECT COUNT(*) FROM (SELECT owner, SUM(amount) as t FROM history WHERE action='Nạp Tiền' GROUP BY owner) WHERE t > ?", (nap,), 1)[0] + 1
    
    txt = (f"👤 <b>THÔNG TIN KHÁCH HÀNG</b>\n"
           f"🆔 ID: <code>{g[0]}</code>\n📛 Tên: {g[1]}\n🔑 Pass: <code>{g[2]}</code>\n"
           f"📅 Ngày tạo: {g[4]}\n💰 Số dư: <b>{g[3]:,}đ</b>\n"
           f"📥 Đã nạp: <b>{nap:,}đ</b>\n🏆 Top Nạp: <b>#{top}</b>")
    bot.reply_to(m, txt, parse_mode='HTML')

@bot.message_handler(commands=['themkho'])
def them_kho(m):
    if not is_ad(m): return
    p = m.text.split()
    if len(p) < 2: return bot.reply_to(m, "❌ Cú pháp: /themkho [Key1, Key2, Key3...]")
    
    keys = p[1].split(',')
    count = 0
    for k in keys:
        k = k.strip()
        if k:
            db("INSERT OR IGNORE INTO stock (key_code, product) VALUES (?, ?)", (k, PRODUCT_NAME), c=1)
            count += 1
    bot.reply_to(m, f"✅ Đã thêm {count} Key vào kho thành công!\n(Để xem kho, dùng lệnh /checkkho)")

@bot.message_handler(commands=['checkkho'])
def check_kho(m):
    if not is_ad(m): return
    stock = db("SELECT key_code FROM stock WHERE product=?", (PRODUCT_NAME,), 2)
    if not stock: return bot.reply_to(m, "📭 Kho đang trống! Hãy dùng /themkho để nhập thêm.")
    
    txt = f"📦 <b>KHO KEY ({len(stock)} key)</b>:\n\n"
    for s in stock: txt += f"- <code>{s[0]}</code>\n"
    bot.reply_to(m, txt, parse_mode='HTML')

@bot.message_handler(commands=['themctv', 'congtien', 'trutien', 'khoactv', 'mokhoactv', 'thongke', 'taogift', 'backup', 'thongbao', 'baotri'])
def admin(m):
    if not is_ad(m): return
    p = m.text.split(); cmd = p[0].replace('/', '')
    try:
        if cmd == 'themctv': 
            db("INSERT INTO ctv (username, password) VALUES (?, ?)", (p[1], p[2]), c=1); bot.reply_to(m, f"✅ Tạo TK {p[1]}!")
            
        elif cmd in ['congtien', 'trutien']:
            amt = int(p[2]) * (1 if cmd == 'congtien' else -1); tk = p[1]
            if tk.isdigit(): db("UPDATE guests SET balance=balance+? WHERE user_id=?", (amt, int(tk)), c=1)
            else: db("UPDATE ctv SET balance=balance+? WHERE username=?", (amt, tk), c=1)
            db("INSERT INTO history (ctv_username, owner, action, amount, detail, time) VALUES (?, ?, 'Nạp Tiền', ?, ?, ?)", (tk if not tk.isdigit() else None, tk, amt, "Admin duyệt", now()), c=1)
            bot.reply_to(m, f"✅ Cập nhật {amt:,}đ cho {tk}")
            
        elif cmd in ['khoactv', 'mokhoactv']:
            db("UPDATE ctv SET status=? WHERE username=?", ('locked' if cmd=='khoactv' else 'active', p[1]), c=1); bot.reply_to(m, "✅ Đã đổi trạng thái!")
            
        elif cmd == 'thongke':
            t = db("SELECT COUNT(*), SUM(spent) FROM ctv", f=1); g = db("SELECT COUNT(*), SUM(spent) FROM guests", f=1)
            bot.reply_to(m, f"📊 <b>THỐNG KÊ</b>\n👥 CTV: {t[0]} (Thu: {t[1] or 0:,}đ)\n👤 Khách: {g[0]} (Thu: {g[1] or 0:,}đ)", parse_mode='HTML')
            
        elif cmd == 'taogift': 
            db("INSERT INTO gift (code, amount, max) VALUES (?, ?, ?)", (p[1].upper(), int(p[2]), int(p[3])), c=1); bot.reply_to(m, "✅ Đã tạo Gift!")
            
        elif cmd == 'backup':
            with open('shop.db', 'rb') as f: bot.send_document(m.chat.id, f, caption="📁 File Backup Database")
            
        elif cmd == 'thongbao':
            ids = db("SELECT chat_id FROM ctv WHERE chat_id IS NOT NULL UNION SELECT user_id FROM guests", f=2)
            c = 0
            for i in ids:
                try: bot.send_message(i[0], f"📢 <b>THÔNG BÁO</b>\n\n{m.text.replace('/thongbao', '').strip()}", parse_mode='HTML'); c+=1
                except: pass
            bot.reply_to(m, f"✅ Đã gửi {c} người.")
            
        elif cmd == 'baotri':
            st = 'on' if p[1].lower() == 'on' else 'off'
            db("UPDATE settings SET value=? WHERE key='maintenance'", (st,), c=1); bot.reply_to(m, f"✅ Bảo trì: {st.upper()}")
    except Exception as e: bot.reply_to(m, f"❌ Lỗi: {e}")

# ================= WEBHOOK (RENDER) =================
@app.route('/' + BOT_TOKEN, methods=['POST'])
def getMessage(): 
    bot.process_new_updates([telebot.types.Update.de_json(request.get_data().decode('utf-8'))])
    return "!", 200

@app.route("/")
def webhook(): return "Bot Shop đang chạy!", 200

if __name__ == "__main__":
    bot.remove_webhook()
    if os.environ.get('RENDER_EXTERNAL_URL'):
        bot.set_webhook(url=f"{os.environ.get('RENDER_EXTERNAL_URL')}/{BOT_TOKEN}")
    app.run(host="0.0.0.0", port=int(os.environ.get('PORT', 5000)))
