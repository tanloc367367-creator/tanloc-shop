import os, telebot, sqlite3, random, string, time, csv, io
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
PRODUCTS = {"1": {"name": "Key 1H (Lẻ)", "price": 600, "hours": 1, "amount": 1},
            "2": {"name": "Key 1H (SLL)", "price": 500, "hours": 1, "amount": 1},
            "3": {"name": "Combo 30 Key", "price": 15000, "hours": 1, "amount": 30},
            "4": {"name": "Combo 50 Key", "price": 25000, "hours": 1, "amount": 50}}

def now(): return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
def is_ad(m): return m.from_user.id == ADMIN_ID
def db(q, p=(), f=0, c=0):
    conn = sqlite3.connect('shop.db'); cur = conn.cursor(); cur.execute(q, p)
    r = cur.fetchone() if f==1 else cur.fetchall() if f==2 else None
    if c: conn.commit()
    conn.close(); return r
def get_u(uid): 
    r = db("SELECT ctv_username FROM logged WHERE user_id=?", (uid,), 1)
    return r[0] if r else None

# Khởi tạo DB
db('''CREATE TABLE IF NOT EXISTS ctv (username TEXT PRIMARY KEY, password TEXT, balance INTEGER DEFAULT 0, status TEXT DEFAULT 'active', chat_id INTEGER, spent INTEGER DEFAULT 0, ref_by TEXT)''')
db('''CREATE TABLE IF NOT EXISTS logged (user_id INTEGER PRIMARY KEY, ctv_username TEXT)''')
db('''CREATE TABLE IF NOT EXISTS keys (key_code TEXT PRIMARY KEY, ctv_username TEXT, product TEXT, expiry_date TEXT, status TEXT DEFAULT 'active')''')
db('''CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY AUTOINCREMENT, ctv_username TEXT, action TEXT, amount INTEGER, detail TEXT, time TEXT)''')
db('''CREATE TABLE IF NOT EXISTS stock (key_code TEXT PRIMARY KEY, product TEXT)''')
db('''CREATE TABLE IF NOT EXISTS gift (code TEXT PRIMARY KEY, amount INTEGER, max INTEGER, used TEXT DEFAULT '')''')
for col in ["chat_id INTEGER", "spent INTEGER DEFAULT 0", "ref_by TEXT"]:
    try: db(f"ALTER TABLE ctv ADD COLUMN {col}", c=1)
    except: pass

# ================= MENU =================
def get_menu():
    m = InlineKeyboardMarkup()
    m.row(InlineKeyboardButton("🛒 Mua Key", callback_data="m_mua"), InlineKeyboardButton("💰 Nạp Tiền", callback_data="m_nap"))
    m.row(InlineKeyboardButton("📜 Danh Sách Key", callback_data="m_list"), InlineKeyboardButton("🕒 Lịch Sử", callback_data="m_hist"))
    m.row(InlineKeyboardButton("💲 Bảng Giá", callback_data="m_gia"), InlineKeyboardButton("🏆 Top CTV", callback_data="m_top"))
    m.row(InlineKeyboardButton("🎁 Giftcode", callback_data="m_gift"), InlineKeyboardButton("🤝 Giới Thiệu", callback_data="m_daily"))
    m.row(InlineKeyboardButton("📖 Hướng Dẫn", callback_data="m_hd"), InlineKeyboardButton("🆘 Góp Ý", callback_data="m_gopy"))
    m.row(InlineKeyboardButton("🚪 Đăng Xuất", callback_data="m_out"))
    return m

@bot.message_handler(commands=['start'])
def start(msg):
    u = get_u(msg.from_user.id)
    args = msg.text.split()
    if len(args) > 1 and args[1].startswith('ref_'):
        ref_user = args[1].replace('ref_', '')
        if not u: 
            # Lưu ref tạm vào bộ nhớ (nếu cần) hoặc hướng dẫn họ đăng nhập
            bot.reply_to(msg, f"👋 Bạn được giới thiệu bởi <b>{ref_user}</b>. Hãy đăng nhập để nhận ưu đãi!\n/login [tk] [mk]", parse_mode='HTML')
            return
            
    if u: bot.reply_to(msg, f"👋 Chào CTV <b>{u}</b>!", parse_mode='HTML', reply_markup=get_menu())
    else: bot.reply_to(msg, "🔒 <b>YÊU CẦU ĐĂNG NHẬP</b>\n\nCú pháp: <code>/login [Tài_Khoản] [Mật_Khẩu]</code>", parse_mode='HTML')

@bot.message_handler(commands=['login'])
def login(msg):
    p = msg.text.split()
    if len(p) < 3: return bot.reply_to(msg, "❌ Cú pháp: /login [tk] [mk]")
    acc = db("SELECT password, status FROM ctv WHERE username=?", (p[1],), 1)
    if not acc or acc[0] != p[2]: return bot.reply_to(msg, "❌ Sai tài khoản hoặc mật khẩu!")
    if acc[1] == 'locked': return bot.reply_to(msg, "🚫 Tài khoản đã bị khóa!")
    db("DELETE FROM logged WHERE user_id=?", (msg.from_user.id,), c=1)
    db("INSERT INTO logged (user_id, ctv_username) VALUES (?, ?)", (msg.from_user.id, p[1]), c=1)
    db("UPDATE ctv SET chat_id=? WHERE username=?", (msg.from_user.id, p[1]), c=1)
    bot.reply_to(msg, f"✅ Đăng nhập thành công <b>{p[1]}</b>!", parse_mode='HTML', reply_markup=get_menu())

# ================= CALLBACK MENU =================
@bot.callback_query_handler(func=lambda c: c.data.startswith('m_'))
def menu_cb(c):
    u = get_u(c.from_user.id)
    if not u and c.data != 'm_out': return bot.answer_callback_query(c.id, "❌ Vui lòng đăng nhập!", True)
    if time.time() - last_click.get(c.from_user.id, 0) < 1.5: return bot.answer_callback_query(c.id, "⏳ Thao tác quá nhanh!")
    last_click[c.from_user.id] = time.time()
    
    bot.answer_callback_query(c.id)
    a = c.data.split('_')[1]
    cid, mid = c.message.chat.id, c.message.message_id

    if a == "out": db("DELETE FROM logged WHERE user_id=?", (c.from_user.id,), c=1); return bot.edit_message_text("🚪 Đã đăng xuất.", cid, mid)
    if a == "main": return bot.edit_message_text("👇 Chọn chức năng:", cid, mid, reply_markup=get_menu())
    
    bal = db("SELECT balance FROM ctv WHERE username=?", (u,), 1)[0]
    m = InlineKeyboardMarkup().add(InlineKeyboardButton("🔙 Quay lại", callback_data="m_main"))

    if a == "mua":
        for k, v in PRODUCTS.items(): m.add(InlineKeyboardButton(f"{v['name']} - {v['price']:,}đ", callback_data=f"buy_{k}"))
        bot.edit_message_text("🛒 <b>CỬA HÀNG KEY</b>\nChọn sản phẩm:", cid, mid, parse_mode='HTML', reply_markup=m)
    elif a == "nap":
        m.add(InlineKeyboardButton("💳 Tạo Lệnh Nạp", callback_data="nap_create"))
        bot.edit_message_text(f"💰 <b>SỐ DƯ:</b> <code>{bal:,}đ</code>", cid, mid, parse_mode='HTML', reply_markup=m)
    elif a == "list":
        ks = db("SELECT key_code, product, expiry_date, status FROM keys WHERE ctv_username=?", (u,), 2)
        if not ks: return bot.edit_message_text("📭 Bạn chưa có Key nào!", cid, mid, reply_markup=m)
        txt = "📜 <b>DANH SÁCH KEY</b>\n\n"
        for k in ks:
            txt += f"🟢 <code>{k[0]}</code> | {k[1]}\n📅 {k[2]}\n"
            if k[3]=='active': m.add(InlineKeyboardButton(f"Gia hạn {k[0]}", callback_data=f"ext_{k[0]}"))
        bot.edit_message_text(txt, cid, mid, parse_mode='HTML', reply_markup=m)
    elif a == "hist":
        h = db("SELECT action, amount, detail, time FROM history WHERE ctv_username=? ORDER BY id DESC LIMIT 10", (u,), 2)
        if not h: return bot.edit_message_text("📭 Lịch sử trống!", cid, mid, reply_markup=m)
        txt = "🕒 <b>LỊCH SỬ GIAO DỊCH</b>\n\n" + "".join([f"🔹 {x[0]}: <b>{x[1]:,}đ</b> - {x[2]}\n⏰ {x[3]}\n" for x in h])
        m.add(InlineKeyboardButton("🗑 Xóa Lịch Sử", callback_data="hist_del"))
        bot.edit_message_text(txt, cid, mid, parse_mode='HTML', reply_markup=m)
    elif a == "gia":
        txt = "⚡ <b>TÂN LỘC SHOP</b> ⚡\n👑 <b>BẢNG GIÁ KEY</b>\n\n- Key 1H (Lẻ): 600Đ\n- Key 1H (SLL): 500Đ\n- Combo 30 Key: 15K\n- Combo 50 Key: 25K\n\n🔥 <b>GIÁ TỐT - HỖ TRỢ TẬN TÂM!</b> 🔥"
        bot.edit_message_text(txt, cid, mid, parse_mode='HTML', reply_markup=m)
    elif a == "top":
        top = db("SELECT username, spent FROM ctv ORDER BY spent DESC LIMIT 3", f=2)
        txt = "🏆 <b>TOP 3 CTV MUA NHIỀU NHẤT</b> 🏆\n\n" + "".join([f"{i+1}. {x[0]} - {x[1]:,}đ\n" for i, x in enumerate(top)])
        bot.edit_message_text(txt, cid, mid, parse_mode='HTML', reply_markup=m)
    elif a == "gift":
        bot.edit_message_text("🎁 Nhập lệnh: <code>/gift [Mã]</code> để nhận quà.", cid, mid, parse_mode='HTML', reply_markup=m)
    elif a == "daily":
        bot_me = bot.get_me().username
        txt = f"🤝 <b>GIỚI THIỆU BẠN BÈ</b>\n\nLink mời của bạn:\n<code>https://t.me/{bot_me}?start=ref_{u}</code>\n\n(Khi bạn bè đăng nhập bằng link này, cả 2 sẽ nhận 10.000đ vào ví!)"
        bot.edit_message_text(txt, cid, mid, parse_mode='HTML', reply_markup=m)
    elif a == "hd":
        bot.edit_message_text("📖 Nhập /doipass, /sodu, /gopy, /hotro để sử dụng tiện ích.", cid, mid, parse_mode='HTML', reply_markup=m)
    elif a == "gopy":
        bot.edit_message_text("🆘 Gõ: <code>/gopy [Nội dung]</code> để gửi ý kiến.", cid, mid, parse_mode='HTML', reply_markup=m)

# ================= XỬ LÝ MUA KEY & NẠP =================
@bot.callback_query_handler(func=lambda c: c.data.startswith('buy_') or c.data.startswith('ext_') or c.data.startswith('nap_') or c.data.startswith('hist_'))
def process(c):
    u = get_u(c.from_user.id)
    if not u: return
    if time.time() - last_click.get(c.from_user.id, 0) < 1.5: return bot.answer_callback_query(c.id, "⏳ Thao tác quá nhanh!")
    last_click[c.from_user.id] = time.time()
    
    cid, mid, uid = c.message.chat.id, c.message.message_id, c.from_user.id
    
    if c.data.startswith('buy_'):
        pid = c.data.split('_')[1]; p = PRODUCTS[pid]
        bal = db("SELECT balance FROM ctv WHERE username=?", (u,), 1)[0]
        if bal < p['price']: return bot.answer_callback_query(c.id, f"❌ Cần {p['price']:,}đ!", True)
        
        db("UPDATE ctv SET balance=balance-?, spent=spent+? WHERE username=?", (p['price'], p['price'], u), c=1)
        db("INSERT INTO history (ctv_username, action, amount, detail, time) VALUES (?, 'Mua Key', ?, ?, ?)", (u, p['price'], p['name'], now()), c=1)
        
        # Lấy từ kho, nếu kho trống thì tự tạo
        stock = db("SELECT key_code FROM stock WHERE product=? LIMIT ?", (p['name'], p['amount']), 2)
        keys = [x[0] for x in stock] if len(stock) == p['amount'] else []
        if not keys:
            keys = ["KEY-"+''.join(random.choices(string.ascii_uppercase+string.digits, k=8)) for _ in range(p['amount'])]
            db("DELETE FROM stock WHERE product=? LIMIT ?", (p['name'], p['amount']), c=1)
        else:
            for k in keys: db("DELETE FROM stock WHERE key_code=?", (k,), c=1)
            
        for k in keys: db("INSERT INTO keys (key_code, ctv_username, product, expiry_date) VALUES (?, ?, ?, ?)", (k, u, p['name'], (datetime.now()+timedelta(hours=p['hours'])).strftime("%Y-%m-%d %H:%M")), c=1)
        
        txt = f"🎉 <b>MUA THÀNH CÔNG!</b>\n📦 {p['name']}\n💰 Còn: {bal-p['price']:,}đ\n\n"
        txt += "".join([f"<code>{k}</code>\n" for k in keys[:5]]) + ("..." if len(keys)>5 else "")
        bot.edit_message_text(txt, cid, mid, parse_mode='HTML', reply_markup=InlineKeyboardMarkup().add(InlineKeyboardButton("Xem Key", callback_data="m_list")))
        
    elif c.data.startswith('ext_'):
        k = c.data.split('_')[1]; price = PRODUCTS["1"]["price"]
        bal = db("SELECT balance FROM ctv WHERE username=?", (u,), 1)[0]
        if bal < price: return bot.answer_callback_query(c.id, f"❌ Cần {price:,}đ!", True)
        old = db("SELECT expiry_date FROM keys WHERE key_code=?", (k,), 1)[0]
        new = (datetime.strptime(old, "%Y-%m-%d %H:%M")+timedelta(hours=1)).strftime("%Y-%m-%d %H:%M")
        db("UPDATE ctv SET balance=balance-? WHERE username=?", (price, u), c=1)
        db("UPDATE keys SET expiry_date=? WHERE key_code=?", (new, k), c=1)
        bot.answer_callback_query(c.id, f"✅ Gia hạn đến {new}!", True)
        c.data = "m_list"; menu_cb(c)
        
    elif c.data == "nap_create":
        txt = f"💳 <b>NẠP TIỀN</b>\n<code>{BANK_INFO}</code>\nCú pháp: <code>NAP {u}</code>\nSau khi CK, bấm nút dưới."
        m = InlineKeyboardMarkup().row(InlineKeyboardButton("✅ Tôi Đã CK", callback_data="nap_done"), InlineKeyboardButton("🔙 Hủy", callback_data="m_nap"))
        bot.edit_message_text(txt, cid, mid, parse_mode='HTML', reply_markup=m)
    elif c.data == "nap_done":
        bot.edit_message_text(f"✅ Đã ghi nhận. Liên hệ <b>@{ADMIN_USERNAME}</b> gửi bill để cộng tiền.", cid, mid, parse_mode='HTML', reply_markup=InlineKeyboardMarkup().add(InlineKeyboardButton("🏠 Menu", callback_data="m_main")))
        try: bot.send_message(ADMIN_ID, f"🔔 <b>NẠP TIỀN</b>\nUser: <code>{u}</code>\nID: <code>{uid}</code>\nDuyệt: <code>/congtien {u} [Số_tiền]</code>", parse_mode='HTML')
        except: pass
    elif c.data == "hist_del": db("DELETE FROM history WHERE ctv_username=?", (u,), c=1); c.data="m_hist"; menu_cb(c)

# ================= LỆNH CTV =================
@bot.message_handler(commands=['sodu'])
def sodu(m): 
    u = get_u(m.from_user.id)
    if u: bot.reply_to(m, f"💰 Số dư: <b>{db('SELECT balance FROM ctv WHERE username=?', (u,), 1)[0]:,}đ</b>", parse_mode='HTML')

@bot.message_handler(commands=['doipass'])
def doipass(m):
    u = get_u(m.from_user.id)
    if not u: return
    p = m.text.split()
    if len(p) < 3: return bot.reply_to(m, "❌ /doipass [cũ] [mới]")
    if db("SELECT password FROM ctv WHERE username=?", (u,), 1)[0] != p[1]: return bot.reply_to(m, "❌ Sai pass cũ!")
    db("UPDATE ctv SET password=? WHERE username=?", (p[2], u), c=1); bot.reply_to(m, "✅ Đã đổi pass!")

@bot.message_handler(commands=['gopy', 'hotro'])
def gopy(m):
    u = get_u(m.from_user.id)
    if not u or len(m.text.split()) < 2: return bot.reply_to(m, "❌ /gopy [Nội dung]")
    bot.reply_to(m, "✅ Đã gửi Admin!")
    try: bot.send_message(ADMIN_ID, f"🆘 <b>TỪ CTV</b>\nUser: <code>{u}</code>\nID: <code>{m.from_user.id}</code>\nNội dung: {m.text.split(maxsplit=1)[1]}")
    except: pass

@bot.message_handler(commands=['gift'])
def gift(m):
    u = get_u(m.from_user.id)
    if not u or len(m.text.split()) < 2: return
    code = m.text.split()[1].upper()
    g = db("SELECT amount, max, used FROM gift WHERE code=?", (code,), 1)
    if not g: return bot.reply_to(m, "❌ Mã không tồn tại!")
    if u in g[2].split(','): return bot.reply_to(m, "❌ Bạn đã dùng mã này rồi!")
    if len(g[2].split(',')) > g[1] - 1 and g[2]: return bot.reply_to(m, "❌ Mã đã hết lượt!")
    
    used = g[2] + f",{u}" if g[2] else u
    db("UPDATE gift SET used=? WHERE code=?", (used, code), c=1)
    db("UPDATE ctv SET balance=balance+? WHERE username=?", (g[0], u), c=1)
    bot.reply_to(m, f"🎁 Nhận thành công <b>{g[0]:,}đ</b>!", parse_mode='HTML')

# ================= ADMIN =================
@bot.message_handler(commands=['themctv', 'congtien', 'trutien', 'khoactv', 'mokhoactv', 'xemctv', 'thongke', 'themkho', 'taogift', 'suagia', 'timkiem', 'xuatfile', 'thongbao'])
def admin(m):
    if not is_ad(m): return
    p = m.text.split(); cmd = p[0].replace('/', '')
    try:
        if cmd == 'themctv':
            db("INSERT INTO ctv (username, password) VALUES (?, ?)", (p[1], p[2]), c=1); bot.reply_to(m, f"✅ Tạo TK {p[1]} thành công!")
        elif cmd in ['congtien', 'trutien']:
            amt = int(p[2]) * (1 if cmd == 'congtien' else -1)
            db("UPDATE ctv SET balance=balance+? WHERE username=?", (amt, p[1]), c=1)
            db("INSERT INTO history (ctv_username, action, amount, detail, time) VALUES (?, ?, ?, ?, ?)", (p[1], "Admin", amt, cmd, now()), c=1)
            bot.reply_to(m, f"✅ Đã cập nhật {amt:,}đ cho {p[1]}")
            uid = db("SELECT chat_id FROM ctv WHERE username=?", (p[1],), 1)
            if uid and uid[0]: 
                try: bot.send_message(uid[0], f"💰 Tài khoản đã {'cộng' if amt>0 else 'trừ'} {abs(amt):,}đ!")
                except: pass
        elif cmd in ['khoactv', 'mokhoactv']:
            st = 'locked' if cmd == 'khoactv' else 'active'
            db("UPDATE ctv SET status=? WHERE username=?", (st, p[1]), c=1)
            if st == 'locked': db("DELETE FROM logged WHERE ctv_username=?", (p[1],), c=1)
            bot.reply_to(m, f"✅ Đã {st} {p[1]}")
        elif cmd == 'xemctv':
            res = db("SELECT username, balance, status FROM ctv", f=2)
            bot.reply_to(m, "👥 <b>DANH SÁCH CTV</b>\n" + "".join([f"{'🟢' if x[2]=='active' else '🔴'} {x[0]} - {x[1]:,}đ\n" for x in res]), parse_mode='HTML')
        elif cmd == 'thongke':
            t = db("SELECT COUNT(*), SUM(spent) FROM ctv", 1)
            bot.reply_to(m, f"📊 <b>THỐNG KÊ</b>\n👥 CTV: {t[0]}\n💰 Doanh thu: {t[1] or 0:,}đ", parse_mode='HTML')
        elif cmd == 'themkho':
            keys = p[2].split(','); name = PRODUCTS[p[1]]['name']
            for k in keys: db("INSERT INTO stock (key_code, product) VALUES (?, ?)", (k.strip(), name), c=1)
            bot.reply_to(m, f"✅ Đã thêm {len(keys)} key vào kho {name}")
        elif cmd == 'taogift':
            db("INSERT INTO gift (code, amount, max) VALUES (?, ?, ?)", (p[1].upper(), int(p[2]), int(p[3])), c=1)
            bot.reply_to(m, f"✅ Tạo mã {p[1].upper()} trị giá {int(p[2]):,}đ (Tối đa {p[3]} người)")
        elif cmd == 'suagia':
            pid, new_price = p[1], int(p[2]); PRODUCTS[pid]['price'] = new_price
            bot.reply_to(m, f"✅ Đã đổi giá {PRODUCTS[pid]['name']} thành {new_price:,}đ")
        elif cmd == 'timkiem':
            r = db("SELECT balance, status, spent FROM ctv WHERE username=?", (p[1],), 1)
            if r: bot.reply_to(m, f"🔍 <b>{p[1]}</b>\n💰 Số dư: {r[0]:,}đ\n📊 Đã mua: {r[2]:,}đ\n📌 Trạng thái: {r[1]}", parse_mode='HTML')
            else: bot.reply_to(m, "❌ Không tìm thấy!")
        elif cmd == 'xuatfile':
            res = db("SELECT username, balance, spent, status FROM ctv", f=2)
            si = io.StringIO(); si.write('\ufeff'); w = csv.writer(si)
            w.writerow(["Tai Khoan", "So Du", "Da Mua", "Trang Thai"]); w.writerows(res)
            bio = io.BytesIO(si.getvalue().encode('utf-8')); bio.name = "ctv_data.csv"
            bot.send_document(m.chat.id, bio, caption="📁 File danh sách CTV")
        elif cmd == 'thongbao':
            txt = m.text.replace('/thongbao', '').strip()
            ids = db("SELECT chat_id FROM ctv WHERE chat_id IS NOT NULL", f=2)
            c = 0
            for i in ids:
                try: bot.send_message(i[0], f"📢 <b>THÔNG BÁO</b>\n\n{txt}", parse_mode='HTML'); c+=1
                except: pass
            bot.reply_to(m, f"✅ Đã gửi đến {c} CTV.")
    except Exception as e: bot.reply_to(m, f"❌ Lỗi cú pháp: {e}")

# ================= WEBHOOK =================
@app.route('/' + BOT_TOKEN, methods=['POST'])
def getMessage(): bot.process_new_updates([telebot.types.Update.de_json(request.get_data().decode('utf-8'))]); return "!", 200
@app.route("/")
def webhook(): return "Bot Shop đang chạy!", 200

if __name__ == "__main__":
    bot.remove_webhook()
    if os.environ.get('RENDER_EXTERNAL_URL'): bot.set_webhook(url=f"{os.environ.get('RENDER_EXTERNAL_URL')}/{BOT_TOKEN}")
    app.run(host="0.0.0.0", port=int(os.environ.get('PORT', 5000)))
