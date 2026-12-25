import json
import os
from pathlib import Path
from datetime import datetime
from balethon import Client, ReplyKeyboard

TOKEN = os.getenv("BOT_TOKEN", "").strip()
BOT_USERNAME = os.getenv("BOT_USERNAME", "").strip().lstrip("@")
ADMIN_ID = os.getenv("ADMIN_ID", "").strip()
SUPPORT = os.getenv("SUPPORT_USERNAME", "@VAXTOR")
REWARD = 2000
MIN_WITHDRAW = 10000
DATA_FILE = Path(os.getenv("DATA_FILE", "data.json"))

if not TOKEN:
    raise RuntimeError("BOT_TOKEN environment variable is missing")

bot = Client(TOKEN)
data = {"users": {}, "withdrawals": [], "transactions": []}

def save():
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = DATA_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(DATA_FILE)

def load():
    global data
    if DATA_FILE.exists():
        data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    for key, default in (("users", {}), ("withdrawals", []), ("transactions", [])):
        data.setdefault(key, default)

def get_user(uid):
    key = str(uid)
    if key not in data["users"]:
        data["users"][key] = {
            "id": int(uid), "balance": 0, "referrals": [],
            "referred_by": None, "joined_at": datetime.now().strftime("%Y-%m-%d %H:%M")
        }
    return data["users"][key]

def keyboard():
    return ReplyKeyboard(
        ["💎 شروع کسب درآمد"],
        ["🏠 حساب کاربری", "🌟 برترین کاربران"],
        ["📊 تاریخچه برداشت", "💸 برداشت از حساب"],
        ["📜 قوانین", "📞 پشتیبانی", "📚 راهنما"],
        resize=True
    )

def link(uid):
    if not BOT_USERNAME:
        return "نام کاربری ربات در BOT_USERNAME تنظیم نشده است."
    return f"https://ble.ir/{BOT_USERNAME}?start={uid}"

def fmt(n):
    return f"{int(n):,}"

load()

@bot.on_command()
async def start(*, message):
    uid = message.author.id
    user = get_user(uid)
    parts = (message.text or "").split(maxsplit=1)
    payload = parts[1].strip() if len(parts) > 1 else ""
    if payload.isdigit() and payload != str(uid) and user["referred_by"] is None:
        inviter = data["users"].get(payload)
        if inviter is not None and str(uid) not in inviter["referrals"]:
            user["referred_by"] = int(payload)
            inviter["referrals"].append(str(uid))
            inviter["balance"] += REWARD
            data["transactions"].append({
                "user_id": int(payload), "type": "referral_reward",
                "amount": REWARD, "created_at": datetime.now().isoformat()
            })
    save()
    await message.reply("*سلام به ربات ما خوش آمدید 👋❤️‍🔥*", reply_markup=keyboard())

@bot.on_message()
async def messages(message):
    text = (message.text or "").strip()
    uid = message.author.id
    user = get_user(uid)
    save()

    if text in ("💎 شروع کسب درآمد", "شروع کسب درآمد"):
        await message.reply(
            f"💎 لینک دعوت اختصاصی شما:\n{link(uid)}\n\n"
            f"💰 پاداش هر دعوت معتبر: {fmt(REWARD)} تومان"
        )
    elif text in ("🏠 حساب کاربری", "حساب کاربری"):
        refs = user["referrals"]
        await message.reply(
            f"👇 جزئیات حساب کاربری ({uid})\n\n"
            f"💼 موجودی کیف پول: {fmt(user['balance'])} تومان\n"
            f"📅 تاریخ ثبت‌نام: {user['joined_at']}\n"
            f"👥 تعداد زیرمجموعه‌ها: {len(refs)}\n"
            f"✅ احراز‌شده: {len(refs)}\n❌ احراز‌نشده: 0"
        )
    elif text in ("🌟 برترین کاربران", "برترین کاربران"):
        ranked = sorted(data["users"].items(),
                        key=lambda x: len(x[1]["referrals"]), reverse=True)[:10]
        medals = ["🥇", "🥈", "🥉"]
        lines = ["🌟 برترین کاربران"]
        for i, (user_id, info) in enumerate(ranked, 1):
            lines.append(f"{medals[i-1] if i <= 3 else '🏅'} {user_id} | {len(info['referrals'])} زیرمجموعه")
        await message.reply("\n".join(lines))
    elif text in ("📊 تاریخچه برداشت", "تاریخچه برداشت"):
        items = [x for x in data["withdrawals"] if x["user_id"] == uid]
        if not items:
            await message.reply("📊 هنوز درخواست برداشتی ثبت نکرده‌اید.")
        else:
            lines = ["📊 تاریخچه برداشت"]
            for x in items[-10:][::-1]:
                lines.append(f"💰 {fmt(x['amount'])} تومان | کد: {x['code']} | {x['status']}")
            await message.reply("\n".join(lines))
    elif text in ("💸 برداشت از حساب", "برداشت از حساب"):
        await message.reply(
            f"برای ثبت درخواست، بنویسید: /withdraw {MIN_WITHDRAW}\n"
            f"حداقل برداشت: {fmt(MIN_WITHDRAW)} تومان. درخواست پس از بررسی مدیر تعیین تکلیف می‌شود."
        )
    elif text.startswith("/withdraw"):
        parts = text.split()
        if len(parts) != 2 or not parts[1].isdigit():
            await message.reply("فرمت صحیح: /withdraw 10000")
            return
        amount = int(parts[1])
        if amount < MIN_WITHDRAW or amount > user["balance"]:
            await message.reply("مبلغ کمتر از حداقل برداشت است یا موجودی کافی نیست.")
            return
        code = str(int(datetime.now().timestamp() * 1000))[-8:]
        user["balance"] -= amount
        data["withdrawals"].append({
            "user_id": uid, "amount": amount, "code": code,
            "status": "در انتظار بررسی", "created_at": datetime.now().isoformat()
        })
        save()
        await message.reply(f"درخواست ثبت شد. مبلغ: {fmt(amount)} تومان\nکد رهگیری: {code}\nوضعیت: در انتظار بررسی")
        if ADMIN_ID:
            try:
                await bot.send_message(int(ADMIN_ID), f"درخواست برداشت\nکاربر: {uid}\nمبلغ: {fmt(amount)}\nکد: {code}\nبرای تعیین وضعیت: /approve {code} یا /reject {code}")
            except Exception:
                pass
    elif text in ("📜 قوانین", "قوانین"):
        await message.reply(
            "📜 قوانین پول پارو\n\n"
            "۱. هر کاربر فقط یک حساب مجاز دارد.\n"
            "۲. خوددعوتی و دعوت تکراری پاداش ندارد.\n"
            f"۳. پاداش هر دعوت معتبر {fmt(REWARD)} تومان اعتبار است.\n"
            "۴. درخواست برداشت پس از بررسی مدیر تعیین تکلیف می‌شود.\n"
            "۵. ثبت درخواست به معنی تضمین پرداخت نیست."
        )
    elif text in ("📞 پشتیبانی", "پشتیبانی"):
        await message.reply(f"📞 پشتیبانی: {SUPPORT}")
    elif text in ("📚 راهنما", "راهنما"):
        await message.reply(
            "📚 راهنما\n۱. لینک دعوت خود را از شروع کسب درآمد بگیرید.\n"
            "۲. آن را برای دوستانتان بفرستید.\n۳. پس از ورود کاربر جدید، پاداش ثبت می‌شود.\n"
            "۴. موجودی و آمار در حساب کاربری نمایش داده می‌شود."
        )
    elif text.startswith("/approve ") or text.startswith("/reject "):
        if not ADMIN_ID or str(uid) != ADMIN_ID:
            await message.reply("⛔ دسترسی ندارید.")
            return
        command, code = text.split(maxsplit=1)
        item = next((x for x in data["withdrawals"] if x["code"] == code), None)
        if not item or item["status"] != "در انتظار بررسی":
            await message.reply("درخواست پیدا نشد یا قبلاً بررسی شده است.")
            return
        if command == "/approve":
            item["status"] = "تأیید شد"
        else:
            item["status"] = "رد شد"
            data["users"][str(item["user_id"])]["balance"] += item["amount"]
        save()
        await message.reply(f"وضعیت درخواست {code}: {item['status']}")
    else:
        await message.reply("از دکمه‌های منو استفاده کنید.", reply_markup=keyboard())

bot.run()
