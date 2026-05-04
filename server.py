import socket
import threading
import sqlite3
import json
import hashlib
import os
from datetime import datetime
import openpyxl

COEFFICIENTS = {
    'Низкая': 1.0,
    'Средняя': 1.2,
    'Высокая': 1.5,
    'Критичная': 2.0
}

class TaskServer:
    def __init__(self, host='0.0.0.0', port=5555):
        self.host = host
        self.port = port
        db_path = os.path.join(os.path.dirname(__file__), 'server.db')
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.cursor = self.conn.cursor()
        self._init_db()
        self._import_excel()

    def _init_db(self):
        self.cursor.executescript('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                login TEXT UNIQUE,
                password TEXT,
                access_level INTEGER DEFAULT 2,
                emp_id TEXT,
                is_active INTEGER DEFAULT 1,
                accumulated_salary REAL DEFAULT 0.0
            );
            CREATE TABLE IF NOT EXISTS employees (
                id INTEGER PRIMARY KEY,
                emp_id TEXT UNIQUE,
                last_name TEXT, first_name TEXT, middle_name TEXT,
                position TEXT, work_schedule TEXT, start_date TEXT,
                hourly_rate REAL DEFAULT 0.0
            );
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT, description TEXT,
                status TEXT DEFAULT 'Новая',
                priority TEXT DEFAULT 'Средний',
                complexity TEXT DEFAULT 'Средняя',
                estimated_hours REAL DEFAULT 0,
                deadline TEXT,
                created_by TEXT,
                created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS task_assignees (
                task_id INTEGER,
                emp_id TEXT,
                PRIMARY KEY (task_id, emp_id)
            );
            CREATE TABLE IF NOT EXISTS task_comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER,
                author_emp_id TEXT,
                comment TEXT,
                created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS task_status_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER,
                changed_by TEXT,
                old_status TEXT,
                new_status TEXT,
                changed_at TEXT
            );
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                emp_id TEXT,
                type TEXT,
                task_id INTEGER,
                message TEXT,
                is_read INTEGER DEFAULT 0
            );
        ''')
        self.conn.commit()
        # Совместимость
        try: self.cursor.execute("ALTER TABLE users ADD COLUMN accumulated_salary REAL DEFAULT 0.0")
        except: pass
        try: self.cursor.execute("ALTER TABLE employees ADD COLUMN hourly_rate REAL DEFAULT 0.0")
        except: pass

    def _import_excel(self):
        excel_path = os.path.join('database', 'табель.xlsx')
        if not os.path.exists(excel_path):
            print(f"⚠️ Файл {excel_path} не найден.")
            self._ensure_admin()
            return

        print("📥 Импорт сотрудников из Excel...")
        wb = openpyxl.load_workbook(excel_path)
        ws = wb.active
        headers = [str(cell.value).strip() for cell in ws[1]]
        count = 0
        for row in ws.iter_rows(min_row=2, values_only=True):
            if not row[0]:
                continue
            data = dict(zip(headers, row))
            emp_id = str(data.get('Id', '')).strip()
            if not emp_id:
                continue
            self.cursor.execute("SELECT id FROM employees WHERE emp_id=?", (emp_id,))
            if self.cursor.fetchone():
                continue

            last_name = data.get('Фамилия', '')
            first_name = data.get('Имя', '')
            middle_name = data.get('Отчество', '')
            position = data.get('Должность', '')
            work_schedule = data.get('График работы', '5/2')
            start_date = str(data.get('Начало работы в компании', ''))
            password = str(data.get('Пароль', '123456')).strip()
            try:
                access_level = int(data.get('Доступ', 2))
            except:
                access_level = 2

            raw_salary = str(data.get('Оклад/Ч', '0')).strip()
            clean = ''.join(c for c in raw_salary if c.isdigit() or c in '.,')
            hourly_rate = 0.0
            if clean:
                try:
                    hourly_rate = float(clean.replace(',', '.'))
                except:
                    pass

            self.cursor.execute('''
                INSERT INTO employees (emp_id, last_name, first_name, middle_name, position,
                                       work_schedule, start_date, hourly_rate)
                VALUES (?,?,?,?,?,?,?,?)
            ''', (emp_id, last_name, first_name, middle_name, position,
                  work_schedule, start_date, hourly_rate))

            pwd_hash = hashlib.sha256(password.encode()).hexdigest()
            self.cursor.execute('''
                INSERT OR REPLACE INTO users (login, password, access_level, emp_id)
                VALUES (?,?,?,?)
            ''', (emp_id, pwd_hash, access_level, emp_id))

            count += 1

        self.conn.commit()
        print(f"✅ Загружено сотрудников: {count}")
        self._ensure_admin()

    def _ensure_admin(self):
        admin = self.cursor.execute("SELECT id FROM users WHERE access_level=10 AND is_active=1").fetchone()
        if not admin:
            pwd_hash = hashlib.sha256('admin'.encode()).hexdigest()
            self.cursor.execute('''
                INSERT OR IGNORE INTO users (login, password, access_level, emp_id)
                VALUES (?,?,?,?)
            ''', ('admin', pwd_hash, 10, 'admin'))
            self.conn.commit()
            print("👤 Создан резервный admin/admin")

    def get_local_ip(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(('8.8.8.8', 80))
            return s.getsockname()[0]
        except:
            return '127.0.0.1'

    def handle_client(self, client, addr):
        current_user = None
        try:
            while True:
                data = client.recv(65536).decode()
                if not data:
                    break
                req = json.loads(data)
                action = req.get('action')
                login = req.get('login')

                # Для всех действий, кроме login, необходимо авторизоваться
                if action != 'login':
                    if not login:
                        client.send(json.dumps({'status':'error','message':'Не авторизован'}).encode())
                        continue
                    user = self.cursor.execute('SELECT * FROM users WHERE login=? AND is_active=1', (login,)).fetchone()
                    if not user:
                        client.send(json.dumps({'status':'error','message':'Пользователь не найден'}).encode())
                        continue
                    current_user = user

                if action == 'login':
                    login = req.get('login')
                    password = req.get('password')
                    pwd_hash = hashlib.sha256(password.encode()).hexdigest()
                    user = self.cursor.execute(
                        'SELECT login, access_level, emp_id, accumulated_salary FROM users WHERE login=? AND password=? AND is_active=1',
                        (login, pwd_hash)
                    ).fetchone()
                    if user:
                        emp = self.cursor.execute(
                            'SELECT last_name, first_name, position, hourly_rate FROM employees WHERE emp_id=?',
                            (user['emp_id'],)
                        ).fetchone()
                        client.send(json.dumps({
                            'status':'success',
                            'user': {
                                'login': user['login'],
                                'level': user['access_level'],
                                'emp_id': user['emp_id'],
                                'name': f"{emp['last_name'] or ''} {emp['first_name'] or ''}".strip(),
                                'position': emp['position'] if emp else '',
                                'hourly_rate': emp['hourly_rate'] if emp else 0.0,
                                'accumulated_salary': user['accumulated_salary'] or 0.0
                            }
                        }, ensure_ascii=False).encode())
                    else:
                        client.send(json.dumps({'status':'error','message':'Неверный логин или пароль'}).encode())

                elif action == 'get_employees':
                    rows = self.cursor.execute('''
                        SELECT e.emp_id, e.last_name, e.first_name, e.position, e.hourly_rate, u.access_level
                        FROM employees e
                        LEFT JOIN users u ON e.emp_id = u.emp_id
                        WHERE u.is_active = 1 OR u.id IS NULL
                        ORDER BY e.last_name
                    ''').fetchall()
                    employees = [dict(r) for r in rows]
                    client.send(json.dumps({'status':'success','employees': employees}, ensure_ascii=False).encode())

                elif action == 'get_tasks':
                    filter_type = req.get('filter', 'all')
                    tasks = self.cursor.execute('SELECT * FROM tasks ORDER BY deadline ASC, created_at DESC').fetchall()
                    result = []
                    for task in tasks:
                        task = dict(task)
                        if filter_type == 'my':
                            self.cursor.execute('SELECT 1 FROM task_assignees WHERE task_id=? AND emp_id=?',
                                                (task['id'], current_user['emp_id']))
                            is_assignee = self.cursor.fetchone() is not None
                            if not is_assignee and task['created_by'] != current_user['emp_id']:
                                continue
                        elif filter_type == 'available':
                            self.cursor.execute('SELECT 1 FROM task_assignees WHERE task_id=? AND emp_id=?',
                                                (task['id'], current_user['emp_id']))
                            if not self.cursor.fetchone():
                                continue

                        self.cursor.execute('''
                            SELECT e.last_name || ' ' || e.first_name, e.hourly_rate
                            FROM employees e
                            JOIN task_assignees ta ON e.emp_id = ta.emp_id
                            WHERE ta.task_id=?
                        ''', (task['id'],))
                        info = self.cursor.fetchall()
                        assignee_names = ', '.join(row[0] for row in info)
                        rates = ', '.join(str(row[1]) for row in info)
                        task['assignees'] = assignee_names
                        task['hourly_rates'] = rates
                        task['confirmation'] = '—'   # заглушка

                        creator_emp = self.cursor.execute(
                            "SELECT last_name || ' ' || first_name FROM employees WHERE emp_id=?",
                            (task['created_by'],)
                        ).fetchone()
                        task['creator_name'] = creator_emp[0] if creator_emp else task['created_by']

                        result.append(task)
                    client.send(json.dumps({'status':'success','tasks': result}, ensure_ascii=False).encode())

                elif action == 'create_task':
                    if current_user['access_level'] < 4:
                        client.send(json.dumps({'status':'error','message':'Недостаточно прав'}).encode())
                        continue
                    title = req.get('title')
                    if not title:
                        client.send(json.dumps({'status':'error','message':'Введите название'}).encode())
                        continue
                    desc = req.get('description', '')
                    priority = req.get('priority', 'Средний')
                    complexity = req.get('complexity', 'Средняя')
                    try:
                        hours = float(req.get('estimated_hours', 0))
                    except:
                        hours = 0
                    deadline = req.get('deadline')
                    assignees = req.get('assignees', [])

                    for emp_id in assignees:
                        target = self.cursor.execute('SELECT access_level FROM users WHERE emp_id=?', (emp_id,)).fetchone()
                        if target and current_user['access_level'] != 10:
                            if target['access_level'] > current_user['access_level']:
                                client.send(json.dumps({
                                    'status':'error',
                                    'message':f'Нельзя назначить сотрудника {emp_id} (уровень выше вашего)'
                                }, ensure_ascii=False).encode())
                                break
                    else:
                        self.cursor.execute('''
                            INSERT INTO tasks (title, description, priority, complexity, estimated_hours,
                                               deadline, created_by, created_at)
                            VALUES (?,?,?,?,?,?,?,?)
                        ''', (title, desc, priority, complexity, hours, deadline,
                              current_user['emp_id'], datetime.now().isoformat()))
                        task_id = self.cursor.lastrowid
                        for emp_id in assignees:
                            self.cursor.execute('INSERT INTO task_assignees (task_id, emp_id) VALUES (?,?)', (task_id, emp_id))
                            self.cursor.execute('''INSERT INTO notifications (emp_id, type, task_id, message)
                                                  VALUES (?,?,?,?)''',
                                               (emp_id, 'new_task', task_id, f'Вам назначена задача #{task_id}: {title}'))
                        self.conn.commit()
                        client.send(json.dumps({'status':'success','task_id':task_id}, ensure_ascii=False).encode())

                elif action == 'update_status':
                    task_id = req.get('task_id')
                    new_status = req.get('status')
                    if new_status not in ('Новая','В работе','Заморожена','Завершена'):
                        client.send(json.dumps({'status':'error','message':'Недопустимый статус'}).encode())
                        continue

                    old_row = self.cursor.execute('SELECT status, created_by, title, complexity, estimated_hours FROM tasks WHERE id=?', (task_id,)).fetchone()
                    if not old_row:
                        client.send(json.dumps({'status':'error','message':'Задача не найдена'}).encode())
                        continue
                    old_status = old_row['status']

                    self.cursor.execute('UPDATE tasks SET status=? WHERE id=?', (new_status, task_id))

                    # Лог
                    self.cursor.execute('''INSERT INTO task_status_log (task_id, changed_by, old_status, new_status, changed_at)
                                          VALUES (?,?,?,?,?)''',
                                       (task_id, current_user['emp_id'], old_status, new_status, datetime.now().isoformat()))

                    # Начисление ЗП
                    if new_status == 'Завершена' and old_status != 'Завершена':
                        coeff = COEFFICIENTS.get(old_row['complexity'], 1.0)
                        assignees = self.cursor.execute('SELECT emp_id FROM task_assignees WHERE task_id=?', (task_id,)).fetchall()
                        for a in assignees:
                            rate = self.cursor.execute('SELECT hourly_rate FROM employees WHERE emp_id=?', (a['emp_id'],)).fetchone()
                            if rate and rate['hourly_rate']:
                                amount = old_row['estimated_hours'] * rate['hourly_rate'] * coeff
                                self.cursor.execute('UPDATE users SET accumulated_salary = accumulated_salary + ? WHERE emp_id=?',
                                                   (amount, a['emp_id']))
                        self.cursor.execute('''INSERT INTO notifications (emp_id, type, task_id, message)
                                              VALUES (?,?,?,?)''',
                                           (old_row['created_by'], 'task_completed', task_id,
                                            f'Задача #{task_id} "{old_row["title"]}" выполнена'))

                    self.conn.commit()
                    client.send(json.dumps({'status':'success'}).encode())

                elif action == 'delete_task':
                    # Проверяем права (уровень >= 8)
                    if current_user is None or current_user['access_level'] < 8:
                        client.send(json.dumps({'status':'error','message':'Нет прав на удаление'}).encode())
                        continue
                    task_id = req.get('task_id')
                    self.cursor.execute('DELETE FROM task_assignees WHERE task_id=?', (task_id,))
                    self.cursor.execute('DELETE FROM tasks WHERE id=?', (task_id,))
                    self.conn.commit()
                    print(f"🗑️ Задача #{task_id} удалена пользователем {current_user['login']}")
                    client.send(json.dumps({'status':'success'}).encode())

                elif action == 'add_comment':
                    task_id = req.get('task_id')
                    comment = req.get('comment')
                    if not comment:
                        client.send(json.dumps({'status':'error','message':'Пустой комментарий'}).encode())
                        continue
                    self.cursor.execute('INSERT INTO task_comments (task_id, author_emp_id, comment, created_at) VALUES (?,?,?,?)',
                                       (task_id, current_user['emp_id'], comment, datetime.now().isoformat()))
                    self.conn.commit()
                    client.send(json.dumps({'status':'success'}).encode())

                elif action == 'get_comments':
                    task_id = req.get('task_id')
                    comments = self.cursor.execute('''SELECT tc.comment, tc.created_at,
                                                     e.last_name||' '||e.first_name as author
                                                     FROM task_comments tc
                                                     JOIN employees e ON tc.author_emp_id = e.emp_id
                                                     WHERE tc.task_id=? ORDER BY tc.id ASC''', (task_id,)).fetchall()
                    client.send(json.dumps({'status':'success','comments':[dict(c) for c in comments]}, ensure_ascii=False).encode())

                elif action == 'get_task_log':
                    task_id = req.get('task_id')
                    log = self.cursor.execute('''SELECT tsl.*, e.last_name||' '||e.first_name as changer_name
                                                 FROM task_status_log tsl
                                                 LEFT JOIN employees e ON tsl.changed_by = e.emp_id
                                                 WHERE tsl.task_id=? ORDER BY tsl.id ASC''', (task_id,)).fetchall()
                    client.send(json.dumps({'status':'success','log':[dict(l) for l in log]}, ensure_ascii=False).encode())

                elif action == 'get_notifications':
                    notifs = self.cursor.execute('SELECT * FROM notifications WHERE emp_id=? AND is_read=0',
                                                 (current_user['emp_id'],)).fetchall()
                    client.send(json.dumps({'status':'success','notifications':[dict(n) for n in notifs]}, ensure_ascii=False).encode())
                    self.cursor.execute('UPDATE notifications SET is_read=1 WHERE emp_id=? AND is_read=0', (current_user['emp_id'],))
                    self.conn.commit()

                elif action == 'get_dashboard':
                    rows = self.cursor.execute('''SELECT e.emp_id, e.last_name||' '||e.first_name as name, e.position,
                                                  COUNT(ta.task_id) as active_tasks,
                                                  SUM(t.estimated_hours) as total_hours
                                                  FROM employees e
                                                  LEFT JOIN task_assignees ta ON e.emp_id = ta.emp_id
                                                  LEFT JOIN tasks t ON ta.task_id = t.id AND t.status != 'Завершена'
                                                  GROUP BY e.emp_id
                                                  ORDER BY e.last_name''').fetchall()
                    dashboard = [dict(r) for r in rows]
                    client.send(json.dumps({'status':'success','dashboard':dashboard}, ensure_ascii=False).encode())

                elif action == 'get_all_users':
                    if current_user['access_level'] < 8:
                        client.send(json.dumps({'status':'error','message':'Нет прав'}).encode())
                        continue
                    users = self.cursor.execute('''
                        SELECT u.login, u.access_level, u.is_active, e.last_name, e.first_name, u.accumulated_salary
                        FROM users u LEFT JOIN employees e ON u.emp_id = e.emp_id
                        ORDER BY u.access_level DESC
                    ''').fetchall()
                    client.send(json.dumps({'status':'success','users':[dict(u) for u in users]}, ensure_ascii=False).encode())

                elif action == 'kick_user':
                    if current_user['access_level'] != 10:
                        client.send(json.dumps({'status':'error','message':'Только админ может блокировать'}).encode())
                        continue
                    target = req.get('target')
                    self.cursor.execute('UPDATE users SET is_active=0 WHERE login=?', (target,))
                    self.conn.commit()
                    client.send(json.dumps({'status':'success'}).encode())

                elif action == 'clear_salary':
                    if current_user['access_level'] != 10:
                        client.send(json.dumps({'status':'error','message':'Нет прав'}).encode())
                        continue
                    self.cursor.execute('UPDATE users SET accumulated_salary = 0 WHERE accumulated_salary > 0')
                    self.conn.commit()
                    client.send(json.dumps({'status':'success','message':'Зарплата обнулена'}).encode())

                elif action == 'get_profile':
                    emp = self.cursor.execute('SELECT hourly_rate FROM employees WHERE emp_id=?', (current_user['emp_id'],)).fetchone()
                    profile_data = {
                        'accumulated_salary': current_user['accumulated_salary'] or 0.0,
                        'hourly_rate': emp['hourly_rate'] if emp else 0.0
                    }
                    if current_user['access_level'] == 10:
                        total = self.cursor.execute('SELECT SUM(accumulated_salary) FROM users').fetchone()[0]
                        profile_data['total_company_salary'] = total or 0.0
                    client.send(json.dumps({'status':'success','profile': profile_data}, ensure_ascii=False).encode())

                else:
                    client.send(json.dumps({'status':'error','message':'Неизвестное действие'}).encode())

        except Exception as e:
            print(f"Ошибка: {e}")
        finally:
            client.close()

    def run(self):
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((self.host, self.port))
        server.listen(50)
        ip = self.get_local_ip()
        print(f"""
╔══════════════════════════════════════════════════════════════╗
║                    📋 ПЛАНИРОВЩИК ЗАПУЩЕН                    ║
╠══════════════════════════════════════════════════════════════╣
║  IP: {ip:<15} Порт: {self.port:<5}                             ║
╚══════════════════════════════════════════════════════════════╝
        """)
        while True:
            client, addr = server.accept()
            print(f"📱 Подключение: {addr}")
            threading.Thread(target=self.handle_client, args=(client, addr), daemon=True).start()

if __name__ == '__main__':
    TaskServer().run()