import telebot
from telebot import types
from datetime import datetime
from urllib.parse import unquote
import json
import os

TOKEN = '8753856413:AAHJHOQRAM9NpLzoCqiAxS_OjCpr9T60m90'
ADMIN_IDS = [7877831193, 5085948234]

bot = telebot.TeleBot(TOKEN)

orders = []
registered_users = []

USERS_FILE = 'users.json'

def load_users():
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_users(users):
    with open(USERS_FILE, 'w', encoding='utf-8') as f:
        json.dump(users, f, ensure_ascii=False, indent=2)

def send_to_admins(text, reply_markup=None):
    for admin_id in ADMIN_IDS:
        try:
            bot.send_message(admin_id, text, reply_markup=reply_markup)
        except Exception as e:
            print(f'Помилка відправки адміну {admin_id}: {e}')

users = load_users()
print(f'Завантажено {len(users)} юзерів з файлу.')

@bot.message_handler(commands=['start'])
def start(message):
    username = message.from_user.username
    chat_id = message.chat.id

    if username:
        username_lower = username.lower()
        is_new = username_lower not in users
        users[username_lower] = chat_id
        save_users(users)

        if is_new:
            print(f'Новий юзер: @{username} -> {chat_id}')
            bot.reply_to(message, f'👋 Вітаємо в Auto R1A, @{username}!\n\nБот повідомлятиме вас про статус замовлення.\n\nКоманди:\n/list — переглянути всі замовлення\n/users — переглянути зареєстрованих користувачів')
        else:
            print(f'Повторний старт: @{username} -> {chat_id}')
            bot.reply_to(message, f'👋 З поверненням, @{username}!\n\nВи вже зареєстровані. Чекайте на сповіщення про замовлення.')
    else:
        bot.reply_to(message, '⚠️ У вас немає username в Telegram. Будь ласка, встановіть його в налаштуваннях.')

@bot.message_handler(commands=['list'])
def order_list(message):
    if message.chat.id not in ADMIN_IDS:
        bot.reply_to(message, '❌ У вас немає доступу.')
        return
    if not orders:
        bot.reply_to(message, '📋 Замовлень поки немає.')
        return
    text = '📋 Список замовлень:\n\n'
    for i, o in enumerate(orders, 1):
        status = '✅' if o['status'] == 'accept' else ('❌' if o['status'] == 'decline' else '⏳')
        text += f"{i}. {status} @{o['tg']} | {o['phone']} | {o['car']} | {o['time']}\n"
    bot.reply_to(message, text)

@bot.message_handler(commands=['users'])
def users_list(message):
    if message.chat.id not in ADMIN_IDS:
        bot.reply_to(message, '❌ У вас немає доступу.')
        return
    if not registered_users:
        bot.reply_to(message, '👥 Зареєстрованих користувачів поки немає.')
        return
    text = '👥 Зареєстровані користувачі:\n\n'
    for i, u in enumerate(registered_users, 1):
        text += f"{i}. 👤 {u['name']} {u['surname']}\n📧 {u['email']}\n📞 {u['phone']}\n💬 @{u['tg']}\n⏰ {u['time']}\n\n"
    bot.reply_to(message, text)

@bot.message_handler(commands=['botusers'])
def bot_users(message):
    if message.chat.id not in ADMIN_IDS:
        bot.reply_to(message, '❌ У вас немає доступу.')
        return
    if not users:
        bot.reply_to(message, '👥 Юзерів поки немає.')
        return
    text = f'👥 Всі юзери бота ({len(users)}):\n\n'
    for i, (uname, chat_id) in enumerate(users.items(), 1):
        text += f'{i}. @{uname} — {chat_id}\n'
    bot.reply_to(message, text)

@bot.message_handler(func=lambda m: True)
def echo(message):
    username = message.from_user.username
    if username:
        username_lower = username.lower()
        if username_lower not in users or users[username_lower] != message.chat.id:
            users[username_lower] = message.chat.id
            save_users(users)

@bot.callback_query_handler(func=lambda call: True)
def callback(call):
    try:
        data = call.data.split('|')
        action = data[0]
        username = data[1].lower()
        phone = data[2]
        car_name = unquote(data[3]) if len(data) > 3 else ''

        for o in orders:
            if o['tg'].lower() == username and o['phone'] == phone and o['status'] == 'pending':
                o['status'] = action
                break

        if action == 'accept':
            client_text = (
                f'✅ Ваше замовлення прийнято!\n\n'
                f'🚗 Автомобіль: {car_name}\n\n'
                f'Менеджер зв\'яжеться з вами найближчим часом.\n\n'
                f'Дякуємо що обрали Auto R1A! 🏎'
            )
            admin_text = f'✅ Замовлення від @{username} ({phone}) — {car_name} прийнято!'
            try:
                bot.answer_callback_query(call.id, 'Замовлення прийнято!')
            except Exception:
                pass
        elif action == 'decline':
            client_text = (
                f'❌ На жаль, ваше замовлення відхилено.\n\n'
                f'🚗 Автомобіль: {car_name}\n\n'
                f'Зверніться до менеджера для уточнення деталей.'
            )
            admin_text = f'❌ Замовлення від @{username} ({phone}) — {car_name} відхилено!'
            try:
                bot.answer_callback_query(call.id, 'Замовлення відхилено!')
            except Exception:
                pass
        else:
            return

        try:
            bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=None)
        except Exception:
            pass

        # Повідомити обох адмінів
        send_to_admins(admin_text)

        client_chat_id = users.get(username)
        if client_chat_id:
            bot.send_message(client_chat_id, client_text)
        else:
            send_to_admins(
                f'⚠️ Не вдалося написати клієнту @{username}.\n\n'
                f'Причина: клієнт не написав /start боту перед замовленням.\n'
                f'📞 Зателефонуйте йому: {phone}'
            )
    except Exception as e:
        print(f'Помилка в callback: {e}')

original_process_new_updates = bot.process_new_updates

def custom_process(updates):
    for update in updates:
        if update.message and update.message.text:
            text = update.message.text

            if '🚗 Нове замовлення' in text:
                lines = text.split('\n')
                tg = ''
                phone = ''
                car = ''
                for line in lines:
                    if '💬' in line:
                        tg = line.replace('💬 @', '').strip()
                    if '📞' in line:
                        phone = line.replace('📞 ', '').strip()
                    if '🚘' in line:
                        car = line.replace('🚘 Автомобіль: ', '').strip()
                orders.append({
                    'tg': tg,
                    'phone': phone,
                    'car': car,
                    'time': datetime.now().strftime('%d.%m.%Y %H:%M'),
                    'status': 'pending'
                })

            if '🆕 Нова реєстрація' in text:
                lines = text.split('\n')
                name = ''
                surname = ''
                email = ''
                phone = ''
                tg = ''
                for line in lines:
                    if '👤' in line:
                        parts = line.replace('👤 ', '').strip().split(' ')
                        name = parts[0] if len(parts) > 0 else ''
                        surname = parts[1] if len(parts) > 1 else ''
                    if '📧' in line:
                        email = line.replace('📧 ', '').strip()
                    if '📞' in line:
                        phone = line.replace('📞 ', '').strip()
                    if '💬' in line:
                        tg = line.replace('💬 @', '').strip()

                registered_users.append({
                    'name': name,
                    'surname': surname,
                    'email': email,
                    'phone': phone,
                    'tg': tg,
                    'time': datetime.now().strftime('%d.%m.%Y %H:%M')
                })
                print(f'Новий юзер зареєстровано: @{tg} | {email}')

    original_process_new_updates(updates)

bot.process_new_updates = custom_process

print('Бот запущено...')
bot.polling(none_stop=True)