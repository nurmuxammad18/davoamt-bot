import os
import json
import logging
from datetime import datetime, date
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

logging.basicConfig(level=logging.INFO)

TOKEN = os.environ.get("BOT_TOKEN", "")

STUDENTS_FILE = "students.json"
ATTENDANCE_FILE = "attendance.json"
ADMIN_FILE = "admins.json"

def load_json(filename):
    if os.path.exists(filename):
        with open(filename, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_json(filename, data):
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def is_admin(user_id):
    admins = load_json(ADMIN_FILE)
    return str(user_id) in admins.get("admins", [])

def get_main_keyboard(user_id):
    if is_admin(user_id):
        keyboard = [
            [KeyboardButton("📋 Davomat olish")],
            [KeyboardButton("📊 Excel yuklab olish")],
            [KeyboardButton("👥 O'quvchilar ro'yxati")],
            [KeyboardButton("➕ O'quvchi qo'shish")],
            [KeyboardButton("📅 Bugungi davomat")]
        ]
    else:
        keyboard = [
            [KeyboardButton("✅ Keldim")],
            [KeyboardButton("ℹ️ Mening davomatim")]
        ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.effective_user.id)
    admins = load_json(ADMIN_FILE)
    
    # Birinchi foydalanuvchi avtomatik admin bo'ladi
    if not admins.get("admins"):
        admins["admins"] = [user_id]
        save_json(ADMIN_FILE, admins)
        await update.message.reply_text(
            f"Salom! Siz admin sifatida ro'yxatdan o'tdingiz.\n"
            f"Admin ID: {user_id}",
            reply_markup=get_main_keyboard(int(user_id))
        )
        return
    
    students = load_json(STUDENTS_FILE)
    if user_id in students:
        await update.message.reply_text(
            f"Xush kelibsiz, {students[user_id]['ism']}! ✅",
            reply_markup=get_main_keyboard(int(user_id))
        )
    else:
        await update.message.reply_text(
            "Salom! Ro'yxatdan o'tish uchun ismingizni yuboring.\n"
            "Masalan: Alisher Navoiy"
        )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.effective_user.id)
    text = update.message.text.strip()
    students = load_json(STUDENTS_FILE)
    
    # ============ O'QUVCHI TUGMALARI ============
    if text == "✅ Keldim":
        if user_id not in students:
            await update.message.reply_text("Avval ro'yxatdan o'ting. Ismingizni yuboring:")
            return
        
        today = str(date.today())
        attendance = load_json(ATTENDANCE_FILE)
        
        if today not in attendance:
            attendance[today] = {}
        
        if user_id in attendance[today]:
            await update.message.reply_text("✅ Siz bugun allaqachon davomat qo'ydingiz!")
            return
        
        now = datetime.now().strftime("%H:%M")
        attendance[today][user_id] = {
            "vaqt": now,
            "ism": students[user_id]["ism"]
        }
        save_json(ATTENDANCE_FILE, attendance)
        
        count = len(attendance[today])
        await update.message.reply_text(
            f"✅ Davomat qo'yildi!\n"
            f"👤 {students[user_id]['ism']}\n"
            f"🕐 {now}\n"
            f"📅 {today}\n"
            f"Bugun jami: {count} o'quvchi"
        )
    
    elif text == "ℹ️ Mening davomatim":
        if user_id not in students:
            await update.message.reply_text("Avval ro'yxatdan o'ting.")
            return
        
        attendance = load_json(ATTENDANCE_FILE)
        kelgan_kunlar = []
        for kun, data in sorted(attendance.items()):
            if user_id in data:
                kelgan_kunlar.append(f"✅ {kun} — {data[user_id]['vaqt']}")
        
        total_days = len(attendance)
        kelgan = len(kelgan_kunlar)
        
        if kelgan_kunlar:
            msg = f"📊 {students[user_id]['ism']} — Davomat:\n\n"
            msg += "\n".join(kelgan_kunlar[-10:])  # oxirgi 10 kun
            msg += f"\n\n📈 Jami: {kelgan}/{total_days} kun"
        else:
            msg = "Hozircha davomatingiz yo'q."
        
        await update.message.reply_text(msg)
    
    # ============ ADMIN TUGMALARI ============
    elif text == "📋 Davomat olish" and is_admin(user_id):
        today = str(date.today())
        attendance = load_json(ATTENDANCE_FILE)
        students = load_json(STUDENTS_FILE)
        
        kelganlar = attendance.get(today, {})
        kelmagan = [s for s in students if s not in kelganlar]
        
        msg = f"📅 {today} — Davomat:\n\n"
        msg += f"✅ Kelganlar ({len(kelganlar)}):\n"
        for uid, info in kelganlar.items():
            msg += f"  • {info['ism']} ({info['vaqt']})\n"
        
        msg += f"\n❌ Kelmaganlar ({len(kelmagan)}):\n"
        for uid in kelmagan:
            msg += f"  • {students[uid]['ism']}\n"
        
        await update.message.reply_text(msg or "Bugun hech kim kelmagan.")
    
    elif text == "📅 Bugungi davomat" and is_admin(user_id):
        today = str(date.today())
        attendance = load_json(ATTENDANCE_FILE)
        kelganlar = attendance.get(today, {})
        students_data = load_json(STUDENTS_FILE)
        
        total = len(students_data)
        keldi = len(kelganlar)
        
        msg = f"📅 Bugun ({today}):\n✅ Keldi: {keldi}\n❌ Kelmadi: {total - keldi}\n📊 Jami: {total}"
        await update.message.reply_text(msg)
    
    elif text == "👥 O'quvchilar ro'yxati" and is_admin(user_id):
        students_data = load_json(STUDENTS_FILE)
        if not students_data:
            await update.message.reply_text("O'quvchilar ro'yxati bo'sh.")
            return
        
        msg = f"👥 O'quvchilar ({len(students_data)} ta):\n\n"
        for i, (uid, info) in enumerate(students_data.items(), 1):
            msg += f"{i}. {info['ism']}\n"
        
        await update.message.reply_text(msg)
    
    elif text == "➕ O'quvchi qo'shish" and is_admin(user_id):
        context.user_data["adding_student"] = True
        await update.message.reply_text(
            "O'quvchining to'liq ismini yuboring:\n(Masalan: Alisher Navoiy)"
        )
    
    elif context.user_data.get("adding_student") and is_admin(user_id):
        # Admin qo'lda o'quvchi qo'shishi
        fake_id = f"manual_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        students[fake_id] = {"ism": text, "qoshilgan": str(date.today())}
        save_json(STUDENTS_FILE, students)
        context.user_data["adding_student"] = False
        await update.message.reply_text(
            f"✅ {text} ro'yxatga qo'shildi!",
            reply_markup=get_main_keyboard(int(user_id))
        )
    
    elif text == "📊 Excel yuklab olish" and is_admin(user_id):
        await send_excel(update, context)
    
    # ============ RO'YXATDAN O'TISH ============
    elif user_id not in students and not is_admin(user_id):
        # Yangi o'quvchi ro'yxatdan o'tmoqda
        if len(text) > 2 and " " in text:
            students[user_id] = {
                "ism": text,
                "telegram_id": user_id,
                "qoshilgan": str(date.today())
            }
            save_json(STUDENTS_FILE, students)
            await update.message.reply_text(
                f"✅ Ro'yxatdan o'tdingiz!\n👤 {text}\n\nEndi '✅ Keldim' tugmasini bosing.",
                reply_markup=get_main_keyboard(int(user_id))
            )
        else:
            await update.message.reply_text("Iltimos, to'liq ism va familyangizni yuboring.")

async def send_excel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    students_data = load_json(STUDENTS_FILE)
    attendance = load_json(ATTENDANCE_FILE)
    
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Davomat"
    
    # Sarlavha uslubi
    header_fill = PatternFill(start_color="2E86AB", end_color="2E86AB", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    present_fill = PatternFill(start_color="C8E6C9", end_color="C8E6C9", fill_type="solid")
    absent_fill = PatternFill(start_color="FFCDD2", end_color="FFCDD2", fill_type="solid")
    
    # Sanalar
    sanalar = sorted(attendance.keys())
    
    # Header
    ws.cell(1, 1, "№").font = header_font
    ws.cell(1, 1).fill = header_fill
    ws.cell(1, 2, "Ism Familya").font = header_font
    ws.cell(1, 2).fill = header_fill
    ws.column_dimensions["B"].width = 25
    
    for col, sana in enumerate(sanalar, 3):
        cell = ws.cell(1, col, sana)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center")
        ws.column_dimensions[openpyxl.utils.get_column_letter(col)].width = 12
    
    # Jami ustun
    jami_col = len(sanalar) + 3
    ws.cell(1, jami_col, "Jami kun").font = header_font
    ws.cell(1, jami_col).fill = header_fill
    ws.column_dimensions[openpyxl.utils.get_column_letter(jami_col)].width = 10
    
    # O'quvchilar
    for row, (uid, info) in enumerate(students_data.items(), 2):
        ws.cell(row, 1, row - 1)
        ws.cell(row, 2, info["ism"])
        
        jami = 0
        for col, sana in enumerate(sanalar, 3):
            kun_data = attendance.get(sana, {})
            if uid in kun_data:
                cell = ws.cell(row, col, "✓")
                cell.fill = present_fill
                cell.alignment = Alignment(horizontal="center")
                jami += 1
            else:
                cell = ws.cell(row, col, "✗")
                cell.fill = absent_fill
                cell.alignment = Alignment(horizontal="center")
        
        ws.cell(row, jami_col, jami)
    
    # Chegara
    thin = Border(
        left=Side(style='thin'), right=Side(style='thin'),
        top=Side(style='thin'), bottom=Side(style='thin')
    )
    for row in ws.iter_rows(min_row=1, max_row=len(students_data)+1, max_col=jami_col):
        for cell in row:
            cell.border = thin
    
    filename = f"davomat_{date.today()}.xlsx"
    wb.save(filename)
    
    with open(filename, "rb") as f:
        await update.message.reply_document(
            document=f,
            filename=filename,
            caption=f"📊 Davomat jadvali\n📅 {date.today()}\n👥 O'quvchilar: {len(students_data)}"
        )
    
    os.remove(filename)

async def excel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if is_admin(update.effective_user.id):
        await send_excel(update, context)
    else:
        await update.message.reply_text("Bu buyruq faqat admin uchun.")

def main():
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("excel", excel_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("Bot ishga tushdi...")
    app.run_polling()

if __name__ == "__main__":
    main()
