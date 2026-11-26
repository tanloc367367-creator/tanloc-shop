import os, telebot, sqlite3, random, string, time
from datetime import datetime, timedelta
from flask import Flask, request
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

# ================= CẤU HÌNH =================
BOT_TOKEN = os.environ.get('ADMIN_TOKEN', '9268542841:AAHJvJtXD7oXLfTlNeUyaSanWH5yni12DhQ')
ADMIN_ID = int(os.environ.get('ADMIN_ID', 8240363472))
ADMIN_USERNAME = os.environ.get('ADMIN_USERNAME', 'tanloc367')
BANK_INFO = os.environ.get('BANK_INFO', 'MOMO: MB Bank\nSTK: PMC2605614200000037\nChủ thẻ: CAFE LINH PHƯƠNG LIRO')

bot = telebot.TeleBot(BOT_TOKEN)
app = Flask(__name__)

def get_today(): return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
def is_admin(msg): return msg.from_user.id == ADMIN_ID

def db(query, params=(), f=None, c=False):
    conn = sqlite3.connect('shop_data.db')
    cur = conn.cursor(); cur.execute(query, params)
    res = cur.fetchone() if f == 'one' else cur.fetchall() if f == 'all' else None
    if c: conn.commit()
    conn.close(); return res

# Khởi tạo Database
db('''CREATE TABLE IF NOT EXISTS ctv_accounts (username TEXT PRIMARY KEY, password TEXT, balance INTEGER DEFAULT 0, status TEXT DEFAULT 'active')''')
db('''CREATE TABLE IF NOT EXISTS logged_users (user_id INTEGER PRIMARY KEY, ctv_username TEXT)''')
db('''CREATE TABLE IF NOT EXISTS keys (key_code TEXT PRIMARY KEY, ctv_username TEXT, product TEXT, expiry_date TEXT, status TEXT DEFAULT 'active')''')
db('''CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY AUTOINCREMENT, ctv_username TEXT, action TEXT, amount INTEGER, detail TEXT, time TEXT)''')

# Danh sách sản phẩm
PRODUCTS = {
    "1": {"name": "Key 1H (Lẻ)", "price": 600, "hours": 1, "amount": 1},
    "2": {"name": "Key 1H (SLL)", "price": 500, "hours": 1, "amount": 1},
    "3": {"name": "Combo 30 Key 1H", "price": 15000, "hours": 1, "amount": 30},
    "4": {"name": "Combo 50 Key 1H", "price": 25000, "hours": 1, "amount": 50}
}

def get_ctv_login(user_id):
    res = db("SELECT ctv_username FROM logged_users WHERE user_id=?", (user_id,), f='one')
    return res[0] if res else None

# ================= MENU =================
def get_main_menu():
    m = InlineKeyboardMarkup()
    m.row(InlineKeyboardButton("🛒 Mua Key", callback_data="shop_mua"), InlineKeyboardButton("💰 Số Dư & Nạp", callback_data="shop_nap"))
    m.row(InlineKeyboardButton("📜 Danh Sách Key", callback_data="shop_listkey"), InlineKeyboardButton("🕒 Lịch Sử", callback_data="shop_history"))
    m.row(InlineKeyboardButton("💲 Bảng Giá CTV", callback_data="shop_banggia"), InlineKeyboardButton("📖 Hướng Dẫn", callback_data="shop_huongdan"))
    m.row(InlineKeyboardButton("🚪 Đăng Xuất", callback_data="shop_logout"))
    return m

# ================= LỆNH CƠ BẢN & ĐĂNG NHẬP =================
@bot.message_handler(commands=['start'])
def send_welcome(msg):
    ctv_name = get_ctv_login(msg.from_user.id)
    if ctv_name:
        txt = f"👋 Chào mừng CTV <b>{ctv_name}</b> trở lại!\n👇 Vui lòng chọn chức năng:"
        bot.reply_to(msg, txt, parse_mode='HTML', reply_markup=get_main_menu())
    else:
        txt = ("🔒 <b>YÊU CẦU ĐĂNG NHẬP</b>\n\n"
               "Chào bạn, đây là Bot dành riêng cho Cộng Tác Viên.\n"
               "Vui lòng đăng nhập bằng cú pháp:\n"
               "<code>/login [Tài_Khoản] [Mật_Khẩu]</code>\n\n"
               "Nếu chưa có tài khoản, hãy liên hệ Admin để được cấp.")
        bot.reply_to(msg, txt, parse_mode='HTML')

@bot.message_handler(commands=['login'])
def login(msg):
    parts = msg.text.split()
    if len(parts) < 3: return bot.reply_to(msg, "❌ Cú pháp: /login [Tài_Khoản] [Mật_Khẩu]")
    
    tk, mk = parts[1], parts[2]
    acc = db("SELECT password, status FROM ctv_accounts WHERE username=?", (tk,), f='one')
    
    if not acc: return bot.reply_to(msg, "❌ Tài khoản không tồn tại!")
    if acc[0] != mk: return bot.reply_to(msg, "❌ Sai mật khẩu!")
    if acc[1] == 'locked': return bot.reply_to(msg, "🚫 Tài khoản của bạn đã bị Admin khóa. Vui lòng liên hệ Admin!")
    
    db("DELETE FROM logged_users WHERE user_id=?", (msg.from_user.id,), c=True)
    db("INSERT INTO logged_users (user_id, ctv_username) VALUES (?, ?)", (msg.from_user.id, tk), c=True)
    
    bot.reply_to(msg, f"✅ Đăng nhập thành công tài khoản <b>{tk}</b>!", parse_mode='HTML', reply_markup=get_main_menu())

@bot.message_handler(commands=['logout'])
def logout(msg):
    db("DELETE FROM logged_users WHERE user_id=?", (msg.from_user.id,), c=True)
    bot.reply_to(msg, "🚪 Đã đăng xuất. Gõ /start để đăng nhập lại.")

# ================= LỆNH TIỆN ÍCH CHO CTV =================
@bot.message_handler(commands=['doipass'])
def change_pass(msg):
    ctv_name = get_ctv_login(msg.from_user.id)
    if not ctv_name: return bot.reply_to(msg, "❌ Vui lòng đăng nhập trước!")
    
    parts = msg.text.split()
    if len(parts) < 3: return bot.reply_to(msg, "❌ Cú pháp: /doipass [Mật_khẩu_cũ] [Mật_khẩu_mới]")
    old_p, new_p = parts[1], parts[2]
    
    acc = db("SELECT password FROM ctv_accounts WHERE username=?", (ctv_name,), f='one')
    if acc[0] != old_p: return bot.reply_to(msg, "❌ Mật khẩu cũ không chính xác!")
    
    db("UPDATE ctv_accounts SET password=? WHERE username=?", (new_p, ctv_name), c=True)
    bot.reply_to(msg, "✅ Đổi mật khẩu thành công! Hãy ghi nhớ mật khẩu mới.")

@bot.message_handler(commands=['hotro'])
def support(msg):
    ctv_name = get_ctv_login(msg.from_user.id)
    if not ctv_name: return bot.reply_to(msg, "❌ Vui lòng đăng nhập trước!")
    
    txt = msg.text.replace('/hotro', '').strip()
    if not txt: return bot.reply_to(msg, "❌ Cú pháp: /hotro [Nội_dung_cần_hỗ_trợ]")
    
    bot.reply_to(msg, "✅ Đã gửi yêu cầu hỗ trợ đến Admin. Vui lòng đợi phản hồi!")
    
    admin_txt = (f"🆘 <b>YÊU CẦU HỖ TRỢ TỪ CTV</b>\n\n"
                 f"👤 Tài khoản: <code>{ctv_name}</code>\n"
                 f"🆔 Telegram ID: <code>{msg.from_user.id}</code>\n"
                 f"📝 Nội dung: {txt}\n\n"
                 f"👉 Hãy reply tin nhắn này để phản hồi cho họ.")
    try: bot.send_message(ADMIN_ID, admin_txt, parse_mode='HTML')
    except: pass

# ================= XỬ LÝ MENU =================
@bot.callback_query_handler(func=lambda call: call.data.startswith('shop_'))
def handle_shop(call):
    uid = call.from_user.id
    ctv_name = get_ctv_login(uid)
    
    if not ctv_name:
        return bot.answer_callback_query(call.id, "❌ Vui lòng đăng nhập trước khi sử dụng!", show_alert=True)

    bot.answer_callback_query(call.id)
    action = call.data.split('_')[1]

    if action == "logout":
        db("DELETE FROM logged_users WHERE user_id=?", (uid,), c=True)
        return bot.edit_message_text("🚪 Đã đăng xuất khỏi hệ thống. Gõ /start để đăng nhập lại.", call.message.chat.id, call.message.message_id)

    if action == "main":
        bot.edit_message_text("👇 Vui lòng chọn chức năng:", call.message.chat.id, call.message.message_id, reply_markup=get_main_menu())
    
    elif action == "mua":
        m = InlineKeyboardMarkup()
        for k, v in PRODUCTS.items():
            m.add(InlineKeyboardButton(f"{v['name']} - {v['price']:,}đ", callback_data=f"buy_{k}"))
        m.add(InlineKeyboardButton("🔙 Quay lại", callback_data="shop_main"))
        bot.edit_message_text("🛒 <b>CỬA HÀNG KEY</b>\nChọn sản phẩm bạn muốn mua:", call.message.chat.id, call.message.message_id, parse_mode='HTML', reply_markup=m)

    elif action == "nap":
        bal = db("SELECT balance FROM ctv_accounts WHERE username=?", (ctv_name,), f='one')[0]
        m = InlineKeyboardMarkup().add(InlineKeyboardButton("💳 Tạo Lệnh Nạp Tiền", callback_data="nap_create")).add(InlineKeyboardButton("🔙 Quay lại", callback_data="shop_main"))
        bot.edit_message_text(f"💰 <b>SỐ DƯ CỦA BẠN:</b> <code>{bal:,}đ</code>\n\nĐể nạp tiền, hãy bấm nút bên dưới.", call.message.chat.id, call.message.message_id, parse_mode='HTML', reply_markup=m)

    elif action == "listkey":
        keys = db("SELECT key_code, product, expiry_date, status FROM keys WHERE ctv_username=?", (ctv_name,), f='all')
        if not keys:
            m = InlineKeyboardMarkup().add(InlineKeyboardButton("🔙 Quay lại", callback_data="shop_main"))
            return bot.edit_message_text("📭 Bạn chưa sở hữu Key nào!", call.message.chat.id, call.message.message_id, reply_markup=m)
        
        txt = "📜 <b>DANH SÁCH KEY CỦA BẠN</b>\n\n"
        m = InlineKeyboardMarkup()
        for k in keys:
            status_icon = "🟢" if k[3] == 'active' else "🔴"
            txt += f"{status_icon} <code>{k[0]}</code> | {k[1]}\n📅 Hết hạn: {k[2]}\n-------------------\n"
            if k[3] == 'active':
                m.add(InlineKeyboardButton(f"Gia hạn {k[0]}", callback_data=f"extend_{k[0]}"))
        m.add(InlineKeyboardButton("🔙 Quay lại", callback_data="shop_main"))
        bot.edit_message_text(txt, call.message.chat.id, call.message.message_id, parse_mode='HTML', reply_markup=m)

    elif action == "history":
        hists = db("SELECT action, amount, detail, time FROM history WHERE ctv_username=? ORDER BY id DESC LIMIT 10", (ctv_name,), f='all')
        m = InlineKeyboardMarkup()
        if not hists:
            txt = "📭 Lịch sử trống!"
        else:
            txt = "🕒 <b>LỊCH SỬ GIAO DỊCH</b>\n\n"
            for h in hists:
                sign = "+" if "Nạp" in h[0] else "-"
                txt += f"🔹 {h[0]}: <b>{sign}{h[1]:,}đ</b>\n📝 {h[2]}\n⏰ {h[3]}\n-------------------\n"
            m.add(InlineKeyboardButton("🗑 Xóa Lịch Sử", callback_data="history_del"))
        m.add(InlineKeyboardButton("🔙 Quay lại", callback_data="shop_main"))
        bot.edit_message_text(txt, call.message.chat.id, call.message.message_id, parse_mode='HTML', reply_markup=m)

    elif action == "banggia":
        txt = ("⚡ <b>TÂN LỘC SHOP</b> ⚡\n"
               "👑 <b>BẢNG GIÁ KEY CTV</b> 👑\n\n"
               "💙 <b>ll. BẢNG GIÁ KEY (STK)</b>\n\n"
               "- Key 1H (Lẻ): 600Đ\n"
               "- Key 1H (SLL): 500Đ\n\n"
               "👑 <b>llll. BẢNG GIÁ KEY SLL (STK)</b>\n\n"
               "- KEY 1H 30KEY: 15K\n"
               "- KEY 1H 50KEY: 25K\n\n"
               "🔥 <b>TÂN LỘC SHOP – GIÁ TỐT, HỖ TRỢ TẬN TÂM!</b> 🔥")
        m = InlineKeyboardMarkup().add(InlineKeyboardButton("🔙 Quay lại", callback_data="shop_main"))
        bot.edit_message_text(txt, call.message.chat.id, call.message.message_id, parse_mode='HTML', reply_markup=m)

    elif action == "huongdan":
        txt = ("📖 <b>HƯỚNG DẪN SỬ DỤNG</b>\n\n"
               "1️⃣ <b>Nạp tiền:</b> Chuyển khoản theo cú pháp, chờ Admin duyệt.\n"
               "2️⃣ <b>Mua Key:</b> Hệ thống tự trừ tiền và trả Key.\n"
               "3️⃣ <b>Gia hạn:</b> Vào Danh sách Key, bấm nút gia hạn.\n"
               "4️⃣ <b>Hỗ trợ:</b> Gõ /hotro [nội dung] để gửi yêu cầu.")
        m = InlineKeyboardMarkup().add(InlineKeyboardButton("🔙 Quay lại", callback_data="shop_main"))
        bot.edit_message_text(txt, call.message.chat.id, call.message.message_id, parse_mode='HTML', reply_markup=m)

# ================= XỬ LÝ MUA KEY & GIA HẠN =================
@bot.callback_query_handler(func=lambda call: call.data.startswith('buy_') or call.data.startswith('extend_') or call.data.startswith('nap_') or call.data.startswith('history_'))
def process_actions(call):
    uid = call.from_user.id
    ctv_name = get_ctv_login(uid)
    if not ctv_name:
        return bot.answer_callback_query(call.id, "❌ Vui lòng đăng nhập!", show_alert=True)

    if call.data.startswith('buy_'):
        pid = call.data.split('_')[1]
        prod = PRODUCTS[pid]
        bal = db("SELECT balance FROM ctv_accounts WHERE username=?", (ctv_name,), f='one')[0]
        
        if bal < prod['price']:
            return bot.answer_callback_query(call.id, f"❌ Số dư không đủ! Cần {prod['price']:,}đ.", show_alert=True)
            
        new_bal = bal - prod['price']
        db("UPDATE ctv_accounts SET balance=? WHERE username=?", (new_bal, ctv_name), c=True)
        
        keys_created = []
        for _ in range(prod['amount']):
            key_code = "KEY-" + ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
            expiry = (datetime.now() + timedelta(hours=prod['hours'])).strftime("%Y-%m-%d %H:%M")
            db("INSERT INTO keys (key_code, ctv_username, product, expiry_date) VALUES (?, ?, ?, ?)", (key_code, ctv_name, prod['name'], expiry), c=True)
            keys_created.append(key_code)
        
        db("INSERT INTO history (ctv_username, action, amount, detail, time) VALUES (?, ?, ?, ?, ?)", (ctv_name, "Mua Key", prod['price'], f"Mua {prod['name']}", get_today()), c=True)
        
        txt = (f"🎉 <b>MUA THÀNH CÔNG!</b>\n\n"
               f"📦 Sản phẩm: <b>{prod['name']}</b>\n"
               f"💰 Số dư còn lại: {new_bal:,}đ\n\n"
               f"🔑 <b>Danh sách Key của bạn:</b>\n")
        if len(keys_created) <= 5:
            for k in keys_created: txt += f"<code>{k}</code>\n"
        else: txt += f"(Bạn đã mua {len(keys_created)} key, vui lòng vào 'Danh Sách Key' để xem chi tiết)\n"
            
        m = InlineKeyboardMarkup().add(InlineKeyboardButton("📜 Xem Danh Sách Key", callback_data="shop_listkey"))
        bot.edit_message_text(txt, call.message.chat.id, call.message.message_id, parse_mode='HTML', reply_markup=m)

    elif call.data.startswith('extend_'):
        key_code = call.data.split('_')[1]
        price = PRODUCTS["1"]["price"]
        bal = db("SELECT balance FROM ctv_accounts WHERE username=?", (ctv_name,), f='one')[0]
        
        if bal < price:
            return bot.answer_callback_query(call.id, f"❌ Số dư không đủ! Cần {price:,}đ để gia hạn.", show_alert=True)
            
        old_exp = db("SELECT expiry_date FROM keys WHERE key_code=?", (key_code,), f='one')[0]
        new_exp = (datetime.strptime(old_exp, "%Y-%m-%d %H:%M") + timedelta(hours=1)).strftime("%Y-%m-%d %H:%M")
        
        db("UPDATE ctv_accounts SET balance=? WHERE username=?", (bal - price, ctv_name), c=True)
        db("UPDATE keys SET expiry_date=? WHERE key_code=?", (new_exp, key_code), c=True)
        db("INSERT INTO history (ctv_username, action, amount, detail, time) VALUES (?, ?, ?, ?, ?)", (ctv_name, "Gia hạn", price, f"Gia hạn {key_code}", get_today()), c=True)
        
        bot.answer_callback_query(call.id, f"✅ Gia hạn thành công! Hạn mới: {new_exp}", show_alert=True)
        call.data = "shop_listkey"
        handle_shop(call)

    elif call.data == "nap_create":
        txt = (f"💳 <b>HƯỚNG DẪN NẠP TIỀN</b>\n\n"
               f"Vui lòng chuyển khoản:\n<code>{BANK_INFO}</code>\n\n"
               f"Cú pháp: <code>NAP {ctv_name}</code>\n"
               f"⚠️ <i>Sau khi chuyển khoản, hãy bấm nút bên dưới để xác nhận.</i>")
        m = InlineKeyboardMarkup().add(InlineKeyboardButton("✅ Tôi Đã Chuyển Khoản", callback_data="nap_done")).add(InlineKeyboardButton("🔙 Quay lại", callback_data="shop_nap"))
        bot.edit_message_text(txt, call.message.chat.id, call.message.message_id, parse_mode='HTML', reply_markup=m)

    elif call.data == "nap_done":
        txt_ctv = (f"✅ <b>ĐÃ GHI NHẬN YÊU CẦU NẠP TIỀN</b>\n\n"
                   f"Vui lòng liên hệ Admin <b>@{ADMIN_USERNAME}</b> và chụp bill chuyển khoản để được cộng tiền vào tài khoản.\n\n"
                   f"⏳ <i>Lưu ý: Tiền sẽ được cộng ngay sau khi Admin kiểm tra bill thành công.</i>")
        bot.edit_message_text(txt_ctv, call.message.chat.id, call.message.message_id, parse_mode='HTML', reply_markup=InlineKeyboardMarkup().add(InlineKeyboardButton("🏠 Về Menu", callback_data="shop_main")))
        
        try:
            txt_admin = (f"🔔 <b>YÊU CẦU NẠP TIỀN MỚI</b>\n\n👤 Tài khoản: <code>{ctv_name}</code>\n🆔 Telegram ID: <code>{uid}</code>\n👉 Check bill và dùng lệnh:\n<code>/congtien {ctv_name} [Số_tiền]</code>")
            bot.send_message(ADMIN_ID, txt_admin, parse_mode='HTML')
        except Exception as e: print(f"Lỗi gửi Admin: {e}")
        
    elif call.data == "history_del":
        db("DELETE FROM history WHERE ctv_username=?", (ctv_name,), c=True)
        bot.answer_callback_query(call.id, "🗑 Đã xóa lịch sử!", show_alert=True)
        call.data = "shop_history"
        handle_shop(call)

# ================= LỆNH ADMIN QUẢN LÝ =================
@bot.message_handler(commands=['themctv'])
def admin_add_ctv(msg):
    if not is_admin(msg): return
    try:
        parts = msg.text.split()
        tk, mk = parts[1], parts[2]
        if db("SELECT username FROM ctv_accounts WHERE username=?", (tk,), f='one'):
            return bot.reply_to(msg, "⚠️ Tài khoản này đã tồn tại!")
        db("INSERT INTO ctv_accounts (username, password) VALUES (?, ?)", (tk, mk), c=True)
        bot.reply_to(msg, f"✅ Đã tạo tài khoản CTV:\n👤 TK: <code>{tk}</code>\n🔑 MK: <code>{mk}</code>", parse_mode='HTML')
    except: bot.reply_to(msg, "❌ Cú pháp: /themctv [Tài_Khoản] [Mật_Khẩu]")

@bot.message_handler(commands=['congtien'])
def admin_add_balance(msg):
    if not is_admin(msg): return
    try:
        parts = msg.text.split()
        tk, amount = parts[1], int(parts[2])
        if not db("SELECT username FROM ctv_accounts WHERE username=?", (tk,), f='one'):
            return bot.reply_to(msg, "❌ Không tìm thấy tài khoản CTV này!")
            
        db("UPDATE ctv_accounts SET balance = balance + ? WHERE username=?", (amount, tk), c=True)
        db("INSERT INTO history (ctv_username, action, amount, detail, time) VALUES (?, ?, ?, ?, ?)", (tk, "Nạp Tiền", amount, "Admin duyệt nạp", get_today()), c=True)
        bot.reply_to(msg, f"✅ Đã cộng {amount:,}đ cho tài khoản {tk}.")
        
        uid = db("SELECT user_id FROM logged_users WHERE ctv_username=?", (tk,), f='one')
        if uid:
            try: bot.send_message(uid[0], f"💰 Tài khoản của bạn đã được cộng <b>{amount:,}đ</b>!", parse_mode='HTML')
            except: pass
    except: bot.reply_to(msg, "❌ Cú pháp: /congtien [Tài_Khoản] [Số_tiền]")

@bot.message_handler(commands=['khoactv', 'mokhoactv'])
def admin_lock_ctv(msg):
    if not is_admin(msg): return
    try:
        cmd = msg.text.split()[0].replace('/', '')
        tk = msg.text.split()[1]
        if not db("SELECT username FROM ctv_accounts WHERE username=?", (tk,), f='one'):
            return bot.reply_to(msg, "❌ Không tìm thấy tài khoản CTV này!")
            
        status = 'locked' if cmd == 'khoactv' else 'active'
        db("UPDATE ctv_accounts SET status=? WHERE username=?", (status, tk), c=True)
        
        # Nếu khóa thì đá người dùng ra khỏi phiên đăng nhập
        if status == 'locked': db("DELETE FROM logged_users WHERE ctv_username=?", (tk,), c=True)
        
        action = "KHÓA" if status == 'locked' else "MỞ KHÓA"
        bot.reply_to(msg, f"✅ Đã {action} tài khoản CTV: <b>{tk}</b>", parse_mode='HTML')
        
        uid = db("SELECT user_id FROM logged_users WHERE ctv_username=?", (tk,), f='one')
        if uid and status == 'locked':
            try: bot.send_message(uid[0], "🚫 Tài khoản của bạn đã bị Admin khóa. Vui lòng liên hệ Admin để biết thêm chi tiết.", parse_mode='HTML')
            except: pass
    except: bot.reply_to(msg, "❌ Cú pháp: /khoactv [Tài_Khoản] hoặc /mokhoactv [Tài_Khoản]")

@bot.message_handler(commands=['xemctv'])
def admin_list_ctv(msg):
    if not is_admin(msg): return
    ctvs = db("SELECT username, balance, status FROM ctv_accounts", f='all')
    if not ctvs: return bot.reply_to(msg, "📭 Chưa có CTV nào trong hệ thống!")

@bot.message_handler(commands=['xemctv'])
def admin_list_ctv(msg):
    if not is_admin(msg): return
    ctvs = db("SELECT username, balance, status FROM ctv_accounts", f='all')
    if not ctvs: return bot.reply_to(msg, "📭 Chưa có CTV nào trong hệ thống!")
    
    txt = "👥 <b>DANH SÁCH CTV</b>\n\n"
    for c in ctvs:
        icon = "🟢" if c[2] == 'active' else "🔴 (Đã khóa)"
        txt += f"👤 <code>{c[0]}</code> {icon}\n💰 Số dư: {c[1]:,}đ\n-------------------\n"
    bot.reply_to(msg, txt, parse_mode='HTML')

@bot.message_handler(commands=['thongke'])
def admin_thongke(msg):
    if not is_admin(msg): return
    
    # Tổng số CTV
    total_ctv = db("SELECT COUNT(*) FROM ctv_accounts", f='one')[0]
    # Tổng doanh thu (Từ lịch sử Mua Key)
    revenue = db("SELECT SUM(amount) FROM history WHERE action='Mua Key'", f='one')[0] or 0
    # Tổng số lượng Key đã tạo
    total_keys = db("SELECT COUNT(*) FROM keys", f='one')[0]
    
    txt = (f"📊 <b>THỐNG KÊ SHOP</b> 📊\n\n"
           f"👥 Tổng số CTV: <b>{total_ctv}</b>\n"
           f"🔑 Tổng Key đã bán: <b>{total_keys}</b>\n"
           f"💰 Tổng doanh thu: <b>{revenue:,}đ</b>\n\n"
           f"🔥 Chúc bạn buôn may bán đắt!")
    bot.reply_to(msg, txt, parse_mode='HTML')

# ================= WEBHOOK (RENDER) =================
@app.route('/' + BOT_TOKEN, methods=['POST'])
def getMessage(): 
    bot.process_new_updates([telebot.types.Update.de_json(request.get_data().decode('utf-8'))])
    return "!", 200

@app.route("/")
def webhook(): return "Bot Tân Lộc Shop đang chạy!", 200

if __name__ == "__main__":
    bot.remove_webhook()
    if os.environ.get('RENDER_EXTERNAL_URL'):
        bot.set_webhook(url=f"{os.environ.get('RENDER_EXTERNAL_URL')}/{BOT_TOKEN}")
    app.run(host="0.0.0.0", port=int(os.environ.get('PORT', 5000)))
