import logging
import os
import psycopg2 # Для бд
import paramiko # Библиотека для работы с ssh подключениями
import re
from dotenv import load_dotenv

from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, ConversationHandler, \
    CallbackQueryHandler

load_dotenv() # Загружаем переменные окружения из .env
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO) # Подключаем логирование
logger = logging.getLogger(__name__)

# Подключение к БД
def get_db_connection(is_master=True):
    """Подключается к Master (для записи) или Slave (для чтения)"""
    try:
        if is_master:
            conn = psycopg2.connect(
                host=os.getenv("DB_HOST"), port=os.getenv("DB_PORT"),
                user=os.getenv("DB_USER"), password=os.getenv("DB_PASSWORD"),
                dbname=os.getenv("DB_DATABASE")
            )
        else:
            conn = psycopg2.connect(
                host=os.getenv("DB_REPL_HOST"), port=os.getenv("DB_REPL_PORT"),
                user=os.getenv("DB_REPL_USER"), password=os.getenv("DB_REPL_PASSWORD"),
                dbname=os.getenv("DB_DATABASE")
            )
        return conn
    except Exception as e:
        logger.error(f"Ошибка подключения к БД: {e}")
        return None
# Подключение к SSH
def ssh_connection(command: str) -> str:

    # Создаем ssh клиента
    client = paramiko.SSHClient()
    # Настройка автоматического добавление неизвестных хостов в known_hosts
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

    # Подключение к серверу
    try:
        client.connect(hostname=os.getenv("RM_HOST"),
                       port=os.getenv("RM_PORT"),
                       username=os.getenv("RM_USER"),
                       password=os.getenv("RM_PASSWORD"))

        # Выполнение команды
        stdin, stdout, stderr = client.exec_command(command)
        # Читаем файлы
        output = stdout.read().decode()
        error_text = stderr.read().decode()

        # Проверим команду, есть ли stderr
        exit_code = stdout.channel.recv_exit_status()
        if exit_code != 0:
            return error_text
        # Получение результата, если команда верная
        return output
    except paramiko.AuthenticationException:
        return "Ошибка аутентификации"
    except paramiko.SSHException as e:
        return f"Ошибка SSH: {e}"
    except Exception as e:
        return f"Произошла ошибка: {e}"
    finally:
        # Закрытие сессии
        client.close()

# Для кнопок
async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [KeyboardButton("/help")],
        [KeyboardButton("/find_email"), KeyboardButton("/find_phone_number"), KeyboardButton("/verify_password")],
        [KeyboardButton("/get_release"), KeyboardButton("/get_uname"), KeyboardButton("/get_uptime")],
        [KeyboardButton("/get_df"), KeyboardButton("/get_free"), KeyboardButton("/get_mpstat")],
        [KeyboardButton("/get_w"), KeyboardButton("/get_auths"), KeyboardButton("/get_critical")],
        [KeyboardButton("/get_ps"), KeyboardButton("/get_ss"), KeyboardButton("/get_apt_list")],
        [KeyboardButton("/get_services"), KeyboardButton("/get_repl_logs")],
        [KeyboardButton("/get_emails"), KeyboardButton("/get_phone_numbers")]
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

    await update.message.reply_text(
        "Выберите нужную команду на клавиатуре",
        reply_markup=reply_markup
    )

# Команда поиска телефона
async def find_phone_number(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Введите текст для поиска в нем номера телефона: ")
    return "WAITING_FOR_PHONE_TEXT"

# Команда для поиска email
async def find_email(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Введите текст для поиска в нем электронной почты: ")
    return "WAITING_FOR_EMAIL_TEXT"

# Команда для проверки сложности пароля
async def verify_password(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("""
Введите пароль(пароль должен удовлетворять требованиям, чтобы он был сложным: 

- Пароль должен содержать не менее восьми символов.
- Пароль должен включать как минимум одну заглавную букву (A–Z).
- Пароль должен включать хотя бы одну строчную букву (a–z).
- Пароль должен включать хотя бы одну цифру (0–9).
- Пароль должен включать хотя бы один специальный символ, такой как !@#$%^&*().
""")
    return "WAITING_FOR_PASSWORD_TEXT"

async def get_release(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(ssh_connection("lsb_release -a"))

async def get_uname(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(ssh_connection("uname -a"))

async def get_uptime(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(ssh_connection("uptime"))

async def get_df(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(ssh_connection("df -h"))

async def get_free(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(ssh_connection("free -h"))

async def get_mpstat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(ssh_connection("mpstat"))

async def get_w(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(ssh_connection("w"))

async def get_auths(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(ssh_connection("last -n 10"))

async def get_critical(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(ssh_connection("journalctl -p crit -n 5 --no-pager"))

async def get_ps(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = await update.message.reply_text("Получаю список процессов...")
    #result = await asyncio.to_thread(ssh_connection, "ps -aux") Загуглил, и понял что лучше такую структуру вообще
    # применять на каждой функции, где есть ssh подключение, так как она гарантируем нормальное подключение,
    # , но я делаю программу только для себя, так что это никак не повлияет, буде использовать без asynico
    result = ssh_connection("ps -aux")
    # Проверяем длину
    if len(result) > 4000:
        # Если текст слишком длинный, отправляем файлом
        await update.message.reply_document(
            document=result.encode('utf-8'),
            filename="ps_aux_output.txt",  # Имя файла
            caption="Список процессов (файл, т.к. текст слишком длинный)"
        )
        await msg.delete()
    else:
        # Если влезает, изменяем текст вместо "Получаю список процессов на результат"
        await msg.edit_text(result)

async def get_ss(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(ssh_connection("ss -tuln"))

async def get_apt_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Напишите 'ВСЕ' чтобы вывести пакеты, или напишите название пакета, чтобы вывести только его: ")
    return "WAITING_FOR_ANSWER_APT_LIST_TEXT"

async def get_services(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Напишите называние сервиса:")
    return "WAITING_FOR_ANSWER_SERVICES_TEXT"


# Команда help
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("/start - Вывод кнопок-команд и запуск бота\n"
                                    "/help - Вывод текстовой информации о командах\n"
                                    "/find_email - Поиск почт в текстовом сообщении\n"
                                    "/find_phone_number - Поиск телефона в текстовом сообщении\n"
                                    "/verify_password - Проверка сложности пароля\n"
                                    "/get_release - Вывод информации линукс системы 'О релизе'\n"
                                    "/get_uname - Вывод информации линукс системы ' Об архитектуры процессора, имени хоста системы и версии ядра'\n"
                                    "/get_uptime - Вывод информации линукс системы 'О времени работы'\n"
                                    "/get_df - Вывод информации линукс системы 'информации о состоянии файловой системы'\n"
                                    "/get_free - Вывод информации линукс системы 'информации о состоянии оперативной памяти'\n"
                                    "/get_mpstat - Вывод информации линукс системы 'информации о производительности системы'\n"
                                    "/get_w - Вывод информации линукс системы 'информации о работающих в данной системе пользователях'\n"
                                    "/get_auths - Вывод информации линукс системы 'Последние 10 входов в систему'\n"
                                    "/get_critical - Вывод информации линукс системы 'Последние 5 критических события'\n"
                                    "/get_ps - Вывод информации линукс системы 'информации о запущенных процессах'\n"
                                    "/get_ss - Вывод информации линукс системы 'информации об используемых портах'\n"
                                    "/get_apt_list - Вывод информации линукс системы 'Информации об установленных пакетах'\n"
                                    "/get_services - Вывод информации линукс системы 'информации о запущенных сервисах'\n"
                                    )

# Любая другая команда
async def error(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Пожалуйста, введите корректную команду.")

async def get_apt_list_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_input = update.message.text
    if user_input == "ВСЕ" or user_input == "все":
        msg = await update.message.reply_text("Записываю пакеты в файл, пожалуйста, подождите...")
        result = ssh_connection(f"apt list -a")
        await update.message.reply_document(
            document=result.encode('utf-8'),
            filename="apt_list_output.txt",  # Имя файла
            caption="Список пакетов"
        )
        await msg.delete()
    else:
        await update.message.reply_text(ssh_connection(f"apt list {user_input}"))

    return ConversationHandler.END

async def get_services_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_input = update.message.text
    await update.message.reply_text(ssh_connection(f"service {user_input} status"))
    return ConversationHandler.END


async def find_phone_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_input = update.message.text
    phoneRegex = re.compile(r'(?:8|\+7)[\s-]?(?:\(\d{3}\)|\d{3})[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}\b')
    phonelList = phoneRegex.findall(user_input)

    if not phonelList:
        await update.message.reply_text("Номера не найдены")
        return ConversationHandler.END

    # Сохраняем найденное в контекст, чтобы потом записать в БД
    context.user_data['found_phones'] = phonelList

    phoneFoundList = "\n".join([f"{i + 1}. {phone}" for i, phone in enumerate(phonelList)])

    # Создаем кнопки
    keyboard = [[InlineKeyboardButton("Сохранить в БД", callback_data='save_phones'),
                 InlineKeyboardButton("Отмена", callback_data='cancel_save')]]

    await update.message.reply_text(
        f"Найденные номера:\n{phoneFoundList}\n\nСохранить в базу данных?",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return "WAITING_FOR_SAVE_DECISION"


async def find_email_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_input = update.message.text
    emailRegex = re.compile(r'[a-zA-Z0-9-_.]+@(?:gmail\.com|mail\.ru|mos\.ru)')
    emailList = emailRegex.findall(user_input)

    if not emailList:
        await update.message.reply_text("Почты не найдены")
        return ConversationHandler.END

    # Сохраняем найденное в контекст, чтобы потом записать в БД
    context.user_data['found_emails'] = emailList

    emailFoundList = "\n".join([f"{i + 1}. {email}" for i, email in enumerate(emailList)])

    # Создаем кнопки
    keyboard = [[InlineKeyboardButton("Сохранить в БД", callback_data='save_emails'),
                 InlineKeyboardButton("Отмена", callback_data='cancel_save')]]

    await update.message.reply_text(
        f"Найденные почты:\n{emailFoundList}\n\nСохранить в базу данных?",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return "WAITING_FOR_SAVE_DECISION"

async def password_complexity_check(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_input = update.message.text
    passordRegex = re.compile(r'^(?=.*[A-Z])(?=.*[A-Z])(?=.*[a-z])(?=.*[\d])(?=.*[!@#$%^&*()]).{8,}$')  # Критерии сложности пароля
    passwlList = passordRegex.findall(user_input)
    if not passwlList:
        await update.message.reply_text("Пароль простой")
    else:
        await update.message.reply_text("Пароль сложный")
    return ConversationHandler.END


async def get_repl_logs(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = await update.message.reply_text(
        "Читаю логи репликации с Master-сервера..."
    )

    conn = get_db_connection(is_master=True)

    if not conn:
        await msg.edit_text("Ошибка подключения к Master БД.")
        return

    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT pg_read_binary_file(
                    pg_current_logfile(),
                    GREATEST(
                        (pg_stat_file(pg_current_logfile())).size - 65536,
                        0
                    ),
                    65536,
                    true
                );
            """)

            result = cur.fetchone()

        if not result or result[0] is None:
            await msg.edit_text("Логи не найдены.")
            return

        logs = bytes(result[0]).decode("utf-8", errors="replace")

        keywords = (
            "replication",
            "standby",
            "walsender",
            "wal receiver",
            "base_backup",
            "identify_system"
        )

        lines = [
            line for line in logs.splitlines()
            if any(word in line.lower() for word in keywords)
        ]

        logs = "\n".join(lines[-30:])

        if not logs.strip():
            await msg.edit_text("Логи репликации не найдены или пусты.")
        else:
            await msg.edit_text(
                f"Последние логи репликации:\n\n{logs[-3800:]}"
            )

    except Exception as e:
        logger.error(f"Ошибка чтения логов: {e}")
        await msg.edit_text("Не удалось получить логи репликации.")

    finally:
        conn.close()


async def get_emails(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = get_db_connection(is_master=False)  # Читаем со Slave
    if not conn:
        await update.message.reply_text("Ошибка подключения к Slave БД.")
        return
    try:
        cur = conn.cursor()
        cur.execute("SELECT email FROM emails;")
        rows = cur.fetchall()
        cur.close()
        conn.close()

        if not rows:
            await update.message.reply_text("В базе данных нет сохраненных email.")
            return

        result_text = "Сохраненные email:\n" + "\n".join([f"- {row[0]}" for row in rows])
        if len(result_text) > 4000:
            await update.message.reply_document(document=result_text.encode('utf-8'), filename="emails.txt")
        else:
            await update.message.reply_text(result_text)
    except Exception as e:
        await update.message.reply_text(f"Ошибка при чтении БД: {e}")


async def get_phone_numbers(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = get_db_connection(is_master=False)  # Читаем со Slave
    if not conn:
        await update.message.reply_text("Ошибка подключения к Slave БД.")
        return
    try:
        cur = conn.cursor()
        cur.execute("SELECT number FROM numbers;")
        rows = cur.fetchall()
        cur.close()
        conn.close()

        if not rows:
            await update.message.reply_text("В базе данных нет сохраненных номеров.")
            return

        result_text = "Сохраненные номера:\n" + "\n".join([f"- {row[0]}" for row in rows])
        if len(result_text) > 4000:
            await update.message.reply_document(document=result_text.encode('utf-8'), filename="phones.txt")
        else:
            await update.message.reply_text(result_text)
    except Exception as e:
        await update.message.reply_text(f"Ошибка при чтении БД: {e}")


async def handle_save_decision(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()  # Убираем "часики" загрузки на кнопке

    if query.data == 'cancel_save':
        await query.edit_message_text("Сохранение отменено.")
        return ConversationHandler.END

    # ВАЖНО: Подключаемся к Master (is_master=True) для записи!
    conn = get_db_connection(is_master=True)
    if not conn:
        await query.edit_message_text("Ошибка подключения к Master БД. Данные не сохранены.")
        return ConversationHandler.END

    try:
        cur = conn.cursor()
        saved_count = 0

        if query.data == 'save_emails':
            emails = context.user_data.get('found_emails', [])
            for email in emails:
                # ON CONFLICT DO NOTHING предотвращает ошибку, если такой email уже есть
                cur.execute("INSERT INTO emails (email) VALUES (%s) ON CONFLICT DO NOTHING;", (email,))
                saved_count += cur.rowcount

        elif query.data == 'save_phones':
            phones = context.user_data.get('found_phones', [])
            for phone in phones:
                cur.execute("INSERT INTO numbers (number) VALUES (%s) ON CONFLICT DO NOTHING;", (phone,))
                saved_count += cur.rowcount

        conn.commit()
        cur.close()
        conn.close()

        await query.edit_message_text(f"Успешно сохранено новых записей: {saved_count}.")

    except Exception as e:
        await query.edit_message_text(f"Ошибка при записи в БД: {e}")

    return ConversationHandler.END

def main():
    token = os.getenv("TOKEN")
    # Новая точка входа через Application.builder()
    application = Application.builder().token(token).build()

    # Текстовое поле для email
    convHandlerFindEmail = ConversationHandler(
        entry_points=[CommandHandler('find_email', find_email)],
        states={
            'WAITING_FOR_EMAIL_TEXT': [MessageHandler(filters.TEXT & ~filters.COMMAND, find_email_text)],
            'WAITING_FOR_SAVE_DECISION': [CallbackQueryHandler(handle_save_decision)]
        },
        fallbacks=[]
    )
    # Текстовое поле для телефона
    convHandlerFindPhone = ConversationHandler(
        entry_points=[CommandHandler('find_phone_number', find_phone_number)],
        states={
            'WAITING_FOR_PHONE_TEXT': [MessageHandler(filters.TEXT & ~filters.COMMAND, find_phone_text)],
            'WAITING_FOR_SAVE_DECISION': [CallbackQueryHandler(handle_save_decision)]
        },
        fallbacks=[]
    )
    # Текстовое поле для пароля
    convHandlerFindPassword = ConversationHandler(
        entry_points=[CommandHandler('verify_password', verify_password)],
        states={
            'WAITING_FOR_PASSWORD_TEXT': [MessageHandler(filters.TEXT & ~filters.COMMAND, password_complexity_check)],
        },
        fallbacks=[]
    )
    # Текстовое поле для выбора пакета
    convHandlerApt = ConversationHandler(
        entry_points=[CommandHandler('get_apt_list', get_apt_list)],
        states={
            'WAITING_FOR_ANSWER_APT_LIST_TEXT': [MessageHandler(filters.TEXT & ~filters.COMMAND, get_apt_list_text)],
        },
        fallbacks=[]
    )
    # Текстовое поле для выбора сервиса
    convHandlerService = ConversationHandler(
        entry_points=[CommandHandler('get_services', get_services)],
        states={
            'WAITING_FOR_ANSWER_SERVICES_TEXT': [MessageHandler(filters.TEXT & ~filters.COMMAND, get_services_text)],
        },
        fallbacks=[]
    )
    # Регистрация обработчиков
    application.add_handler(CommandHandler("start", menu))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("get_release", get_release))
    application.add_handler(CommandHandler("get_uname", get_uname))
    application.add_handler(CommandHandler("get_uptime", get_uptime))
    application.add_handler(CommandHandler("get_df", get_df))
    application.add_handler(CommandHandler("get_free", get_free))
    application.add_handler(CommandHandler("get_mpstat", get_mpstat))
    application.add_handler(CommandHandler("get_w", get_w))
    application.add_handler(CommandHandler("get_auths", get_auths))
    application.add_handler(CommandHandler("get_critical", get_critical))
    application.add_handler(CommandHandler("get_ps", get_ps))
    application.add_handler(CommandHandler("get_ss", get_ss))

    application.add_handler(CommandHandler("get_repl_logs", get_repl_logs))
    application.add_handler(CommandHandler("get_emails", get_emails))
    application.add_handler(CommandHandler("get_phone_numbers", get_phone_numbers))

    # Дальнейший диалог с пользователем
    application.add_handler(convHandlerApt)
    application.add_handler(convHandlerService)
    application.add_handler(convHandlerFindEmail) # /find_email
    application.add_handler(convHandlerFindPhone) # /find_phone_number
    application.add_handler(convHandlerFindPassword) # /verify_password
    # Обработка неизвестной команды
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, error))

    # Запуск бота
    application.run_polling()

if __name__ == '__main__':
    main()