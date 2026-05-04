import customtkinter as ctk
import socket
import json
from tkinter import messagebox, ttk
import tkinter as tk
import threading
from datetime import datetime, date
import requests
import hashlib
import os
import sys
import time
from PIL import Image, ImageTk

# ------------------ Пути к ресурсам -----------------
def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except AttributeError:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

# ------------------ Вспомогательные функции -----------------
def get_internet_date():
    try:
        resp = requests.get("https://worldtimeapi.org/api/timezone/Europe/Moscow", timeout=5)
        return datetime.strptime(resp.json()['datetime'][:10], "%Y-%m-%d").date()
    except:
        return date.today()

TODAY = get_internet_date()

EMOJI_LIST = [
    "🐱", "🐶", "🐭", "🐹", "🐰", "🦊", "🐻", "🐼", "🐨", "🐯",
    "🦁", "🐮", "🐷", "🐸", "🐵", "🐔", "🐧", "🐦", "🐤", "🦄",
    "🐴", "🐌", "🐞", "🐜", "🐝", "🐍", "🐢", "🐙", "🦑", "🦀"
]

def get_emoji_for_id(emp_id, access_level):
    if access_level == 10:
        return "🌸"
    hash_val = int(hashlib.md5(str(emp_id).encode()).hexdigest(), 16)
    return EMOJI_LIST[hash_val % len(EMOJI_LIST)]

COEFFICIENTS = {
    'Низкая': 1.0,
    'Средняя': 1.2,
    'Высокая': 1.5,
    'Критичная': 2.0
}

# ------------------ API клиент -----------------
class APIClient:
    def __init__(self):
        self.socket = None
        self.user = None

    def connect(self, host, port):
        try:
            self.socket = socket.socket()
            self.socket.settimeout(10)
            self.socket.connect((host, port))
            self.socket.settimeout(None)
            return True
        except:
            return False

    def send(self, action, data=None):
        req = {'action': action}
        if data:
            req.update(data)
        self.socket.send(json.dumps(req, ensure_ascii=False).encode())
        return json.loads(self.socket.recv(65536).decode())

    def login(self, login, password):
        resp = self.send('login', {'login': login, 'password': password})
        if resp['status'] == 'success':
            self.user = resp['user']
        return resp

    def get_tasks(self, filter_type='all'):
        return self.send('get_tasks', {'filter': filter_type, 'login': self.user['login']})

    def get_employees(self):
        return self.send('get_employees', {'login': self.user['login']})

    def create_task(self, data):
        data['login'] = self.user['login']
        return self.send('create_task', data)

    def update_status(self, task_id, status):
        return self.send('update_status', {'task_id': task_id, 'status': status, 'login': self.user['login']})

    def delete_task(self, task_id):
        return self.send('delete_task', {'task_id': task_id, 'login': self.user['login']})

    def get_all_users(self):
        return self.send('get_all_users', {'login': self.user['login']})

    def kick_user(self, target):
        return self.send('kick_user', {'target': target, 'login': self.user['login']})

    def clear_salary(self):
        return self.send('clear_salary', {'login': self.user['login']})

    def get_profile(self):
        return self.send('get_profile', {'login': self.user['login']})

    def get_comments(self, task_id):
        return self.send('get_comments', {'task_id': task_id, 'login': self.user['login']})

    def add_comment(self, task_id, comment):
        return self.send('add_comment', {'task_id': task_id, 'comment': comment, 'login': self.user['login']})

    def get_task_log(self, task_id):
        return self.send('get_task_log', {'task_id': task_id, 'login': self.user['login']})

    def get_notifications(self):
        return self.send('get_notifications', {'login': self.user['login']})

    def get_dashboard(self):
        return self.send('get_dashboard', {'login': self.user['login']})

# ------------------ Окно входа -----------------
class LoginWindow(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.api = APIClient()
        self.title("Вход в систему")
        self.geometry("420x520")
        self.resizable(False, False)

        try:
            self.iconbitmap(resource_path("assets/icon.ico"))
        except:
            pass

        main = ctk.CTkFrame(self, corner_radius=15, fg_color=("#e6f0fa", "#1e1e2f"))
        main.pack(pady=30, padx=30, fill="both", expand=True)

        ctk.CTkLabel(main, text="📋 Планировщик задач",
                     font=ctk.CTkFont(size=20, weight="bold")).pack(pady=20)

        ctk.CTkLabel(main, text="Сервер").pack(anchor="w", padx=20)
        self.host_entry = ctk.CTkEntry(main, placeholder_text="127.0.0.1")
        self.host_entry.insert(0, "127.0.0.1")
        self.host_entry.pack(padx=20, pady=2, fill="x")

        ctk.CTkLabel(main, text="Порт").pack(anchor="w", padx=20)
        self.port_entry = ctk.CTkEntry(main, placeholder_text="5555")
        self.port_entry.insert(0, "5555")
        self.port_entry.pack(padx=20, pady=2, fill="x")

        ctk.CTkLabel(main, text="Логин (ваш ID)").pack(anchor="w", padx=20, pady=(10,0))
        self.login_entry = ctk.CTkEntry(main)
        self.login_entry.pack(padx=20, pady=2, fill="x")

        ctk.CTkLabel(main, text="Пароль").pack(anchor="w", padx=20)
        self.pass_entry = ctk.CTkEntry(main, show="*")
        self.pass_entry.pack(padx=20, pady=2, fill="x")

        self.status_label = ctk.CTkLabel(main, text="")
        self.status_label.pack(pady=5)

        self.login_btn = ctk.CTkButton(main, text="Войти", command=self.do_login,
                                       height=40, corner_radius=10)
        self.login_btn.pack(pady=15, padx=20, fill="x")
        self.bind('<Return>', lambda e: self.do_login())

    def do_login(self):
        host = self.host_entry.get().strip()
        try:
            port = int(self.port_entry.get().strip())
        except:
            self.status_label.configure(text="Неверный порт", text_color="red")
            return
        login = self.login_entry.get().strip()
        password = self.pass_entry.get()
        if not login or not password:
            self.status_label.configure(text="Введите логин и пароль", text_color="red")
            return

        self.login_btn.configure(state="disabled", text="Подключение...")
        def thread_func():
            if not self.api.connect(host, port):
                self.after(0, lambda: [
                    self.login_btn.configure(state="normal", text="Войти"),
                    self.status_label.configure(text="Сервер недоступен", text_color="red")
                ])
                return
            resp = self.api.login(login, password)
            if resp['status'] == 'success':
                self.after(0, lambda: [
                    self.destroy(),
                    MainWindow(self.api).mainloop()
                ])
            else:
                self.after(0, lambda: [
                    self.login_btn.configure(state="normal", text="Войти"),
                    self.status_label.configure(text=resp.get('message', 'Ошибка'), text_color="red")
                ])
        threading.Thread(target=thread_func, daemon=True).start()

# ------------------ Основное окно -----------------
class MainWindow(ctk.CTk):
    def __init__(self, api):
        super().__init__()
        self.api = api
        self.user = api.user
        self.level = self.user['level']
        self.emp_id = self.user['emp_id']
        self.name = self.user.get('name', self.user['login'])
        self.position = self.user.get('position', '')
        self.emoji = get_emoji_for_id(self.emp_id, self.level)
        self.accumulated_salary = self.user.get('accumulated_salary', 0.0)
        self.chat_windows = {}

        self.title(f"📋 {self.name} ({self.position}) – уровень {self.level}")
        self.geometry("1500x800")
        self.minsize(1200, 600)

        try:
            self.iconbitmap(resource_path("assets/icon.ico"))
        except:
            pass

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # ---------- Левая боковая панель ----------
        self.sidebar = ctk.CTkFrame(self, width=240, corner_radius=0,
                                    fg_color=("#f0f4f8", "#1a1a2e"))
        self.sidebar.grid(row=0, column=0, sticky="ns")
        self.sidebar.grid_propagate(False)

        # Профиль
        profile_card = ctk.CTkFrame(self.sidebar, corner_radius=15,
                                    fg_color=("white", "#2b2b3d"))
        profile_card.pack(pady=20, padx=15, fill="x")
        profile = ctk.CTkFrame(profile_card, fg_color="transparent")
        profile.pack(pady=15, padx=15, fill="x")
        ctk.CTkLabel(profile, text=self.emoji, font=ctk.CTkFont(size=48)).pack()
        ctk.CTkLabel(profile, text=self.name, font=ctk.CTkFont(size=15, weight="bold"),
                     text_color=("black", "white")).pack(pady=(5,0))
        ctk.CTkLabel(profile, text=self.position, font=ctk.CTkFont(size=12),
                     text_color=("black", "white")).pack()
        ctk.CTkLabel(profile, text=f"Уровень доступа: {self.level}",
                     text_color=("black", "white")).pack(pady=(2,0))
        self.salary_label = ctk.CTkLabel(profile, text=f"💰 {self.accumulated_salary:.2f} ₽",
                                         font=ctk.CTkFont(size=13, weight="bold"),
                                         text_color=("black", "white"))
        self.salary_label.pack(pady=(5,0))

        self.total_salary_label = None
        if self.level == 10:
            self.total_salary_label = ctk.CTkLabel(profile, text="",
                                                   font=ctk.CTkFont(size=13, weight="bold"),
                                                   text_color=("black", "white"))
            self.total_salary_label.pack(pady=(2,0))
            ctk.CTkButton(profile_card, text="Сбросить ЗП всем", command=self.clear_salary,
                          fg_color="#8b0000", height=28, corner_radius=8,
                          text_color="white").pack(pady=(10,5))

        ctk.CTkFrame(self.sidebar, height=2, fg_color=("gray", "gray")).pack(fill="x", padx=15, pady=5)

        # Навигация
        nav = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        nav.pack(pady=5, padx=10, fill="y", expand=True)

        btn_style = {"anchor": "w", "height": 35, "corner_radius": 10,
                     "fg_color": ("#e0e8f0", "#2b2b3d"),
                     "hover_color": ("#c0d0e0", "#3a3a5a"),
                     "text_color": ("black", "white")}

        self.btn_tasks = ctk.CTkButton(nav, text="📋 Мои задачи", command=lambda: self.show_page("tasks"), **btn_style)
        self.btn_tasks.pack(pady=2, fill="x")
        self.btn_available = ctk.CTkButton(nav, text="🌐 Все доступные", command=lambda: self.show_page("available"), **btn_style)
        self.btn_available.pack(pady=2, fill="x")
        self.btn_completed = ctk.CTkButton(nav, text="✅ Завершённые", command=lambda: self.show_page("completed"), **btn_style)
        self.btn_completed.pack(pady=2, fill="x")
        if self.level >= 4:
            self.btn_create = ctk.CTkButton(nav, text="➕ Создать задачу", command=lambda: self.show_page("create"), **btn_style)
            self.btn_create.pack(pady=2, fill="x")
        if self.level >= 8:
            self.btn_users = ctk.CTkButton(nav, text="👥 Сотрудники", command=lambda: self.show_page("users"), **btn_style)
            self.btn_users.pack(pady=2, fill="x")
        self.btn_dashboard = ctk.CTkButton(nav, text="📊 Загрузка", command=lambda: self.show_page("dashboard"), **btn_style)
        self.btn_dashboard.pack(pady=2, fill="x")

        # Нижняя часть
        bottom_frame = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        bottom_frame.pack(side="bottom", fill="x", padx=15, pady=10)

        theme_frame = ctk.CTkFrame(bottom_frame, fg_color="transparent")
        theme_frame.pack(fill="x", pady=(0,10))
        ctk.CTkLabel(theme_frame, text="🎨 Тема:", text_color=("black", "white")).pack(anchor="w")
        self.theme_combo = ctk.CTkComboBox(theme_frame, values=["Dark", "Light", "System"],
                                           width=140, command=self.change_theme)
        self.theme_combo.set("Dark")
        self.theme_combo.pack(fill="x", pady=(2,0))

        ctk.CTkButton(bottom_frame, text="🚪 Выйти", fg_color="#8b0000",
                      command=self.logout, corner_radius=10,
                      text_color="white").pack(fill="x")

        # ---------- Контентная область ----------
        self.container = ctk.CTkFrame(self, fg_color=("#f5f9ff", "#1e1e2f"))
        self.container.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)
        self.container.grid_columnconfigure(0, weight=1)
        self.container.grid_rowconfigure(0, weight=1)

        bg_path = resource_path("bg.png")
        if os.path.exists(bg_path):
            pil_img = Image.open(bg_path)
            pil_img = pil_img.resize((1200, 700), Image.Resampling.LANCZOS)
            self.bg_image = ImageTk.PhotoImage(pil_img)
            self.bg_label = tk.Label(self.container, image=self.bg_image)
            self.bg_label.place(relx=0, rely=0, relwidth=1, relheight=1)

        self.pages = {}
        self.current_page = None

        self.pages["tasks"] = self._build_task_page("my")
        self.pages["available"] = self._build_task_page("available")
        self.pages["completed"] = self._build_task_page("completed")
        if self.level >= 4:
            self.pages["create"] = self._build_create_page()
        if self.level >= 8:
            self.pages["users"] = self._build_users_page()
        self.pages["dashboard"] = self._build_dashboard_page()

        self.show_page("tasks")
        self.protocol("WM_DELETE_WINDOW", self.logout)

        self.notification_thread = threading.Thread(target=self._poll_notifications, daemon=True)
        self.notification_thread.start()

    # ---------- Смена темы ----------
    def change_theme(self, choice):
        ctk.set_appearance_mode(choice)
        self._update_all_tree_styles()

    def _update_all_tree_styles(self):
        for page in self.pages.values():
            if hasattr(page, 'tree'):
                self._apply_tree_style(page.tree)

    def _apply_tree_style(self, tree):
        mode = ctk.get_appearance_mode()
        style = ttk.Style()
        style.theme_use("clam")
        if mode == "Dark":
            style.configure("Treeview",
                            background="#2b2b2b",
                            foreground="white",
                            fieldbackground="#2b2b2b",
                            rowheight=30)
            style.configure("Treeview.Heading",
                            background="#1f6aa5",
                            foreground="white",
                            font=('Segoe UI', 10, 'bold'))
            style.map("Treeview",
                      background=[('selected', '#3a3a3a')],
                      foreground=[('selected', 'white')])
        else:
            style.configure("Treeview",
                            background="white",
                            foreground="#333333",
                            fieldbackground="white",
                            rowheight=30)
            style.configure("Treeview.Heading",
                            background="#a0c4ff",
                            foreground="#333333",
                            font=('Segoe UI', 10, 'bold'))
            style.map("Treeview",
                      background=[('selected', '#c0d6ff')],
                      foreground=[('selected', '#333333')])

    # ---------- Профиль и ЗП ----------
    def refresh_profile(self):
        def _refresh():
            resp = self.api.get_profile()
            self.after(0, lambda: self._update_profile_ui(resp))
        threading.Thread(target=_refresh, daemon=True).start()

    def _update_profile_ui(self, resp):
        if resp['status'] == 'success':
            self.accumulated_salary = resp['profile']['accumulated_salary']
            self.salary_label.configure(text=f"💰 {self.accumulated_salary:.2f} ₽")
            if self.level == 10 and self.total_salary_label:
                total = resp['profile'].get('total_company_salary', 0.0)
                self.total_salary_label.configure(text=f"🏢 Общая ЗП: {total:.2f} ₽")

    def clear_salary(self):
        if messagebox.askyesno("Сброс ЗП", "Обнулить накопленную зарплату всем сотрудникам?"):
            def _clear():
                resp = self.api.clear_salary()
                self.after(0, lambda: self._on_clear_salary(resp))
            threading.Thread(target=_clear, daemon=True).start()

    def _on_clear_salary(self, resp):
        if resp['status'] == 'success':
            messagebox.showinfo("Успех", "Зарплата обнулена")
            self.refresh_profile()
        else:
            messagebox.showerror("Ошибка", resp.get('message', ''))

    # ---------- Навигация ----------
    def show_page(self, page_name):
        if self.current_page:
            self.current_page.grid_forget()
        page = self.pages.get(page_name)
        if page:
            page.grid(row=0, column=0, sticky="nsew")
            self.current_page = page
            if page_name in ("tasks", "available", "completed"):
                self.load_tasks(page_name)
            elif page_name == "create":
                self.load_assignees_for_create()
            elif page_name == "users":
                self.load_users_list()
            elif page_name == "dashboard":
                self.load_dashboard()

    # ---------- Страница задач ----------
    def _build_task_page(self, filter_type):
        frame = ctk.CTkFrame(self.container, fg_color=("white", "#1e1e2f"))
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(1, weight=1)

        top = ctk.CTkFrame(frame, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=10, pady=(5,0))
        search = ctk.CTkEntry(top, placeholder_text="Поиск...", width=200)
        search.pack(side="left", padx=5)
        ctk.CTkButton(top, text="🔄", width=40, command=lambda: self.load_tasks(filter_type)).pack(side="left", padx=5)
        if self.level >= 8:
            ctk.CTkButton(top, text="🗑️ Удалить", width=70, fg_color="#8b0000",
                          command=lambda: self._delete_selected_task(filter_type)).pack(side="right", padx=5)

        tree_frame = ctk.CTkFrame(frame, fg_color="transparent")
        tree_frame.grid(row=1, column=0, sticky="nsew", padx=10, pady=10)
        tree_frame.grid_columnconfigure(0, weight=1)
        tree_frame.grid_rowconfigure(0, weight=1)

        cols = ["ID", "Задача", "Приоритет", "Сложность", "Статус", "Часы", "Дедлайн",
                "Исполнители", "Назначил", "Когда назначена", "Готовность", "💰 ЗП"]
        tree = ttk.Treeview(tree_frame, columns=cols, show="headings", height=15)
        tree.grid(row=0, column=0, sticky="nsew")
        scroll = ctk.CTkScrollbar(tree_frame, command=tree.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        tree.configure(yscrollcommand=scroll.set)

        self._apply_tree_style(tree)

        widths = {
            "ID": 40, "Задача": 200, "Приоритет": 70, "Сложность": 70,
            "Статус": 90, "Часы": 50, "Дедлайн": 80, "Исполнители": 130,
            "Назначил": 100, "Когда назначена": 110, "Готовность": 80, "💰 ЗП": 80
        }
        for c in cols:
            tree.heading(c, text=c, command=lambda col=c, ft=filter_type: self._sort_tasks(ft, col))
            tree.column(c, width=widths.get(c, 80), minwidth=50)

        tree.bind("<Double-1>", lambda e: self._change_status(tree, filter_type))
        tree.bind("<Button-3>", self._show_context_menu)

        frame.tree = tree
        frame.search_entry = search
        frame.filter_type = filter_type
        frame.tasks = []
        return frame

    def load_tasks(self, filter_type):
        page = self.pages.get(filter_type)
        if not page: return
        def _load():
            resp = self.api.get_tasks(filter_type)
            self.after(0, lambda: self._update_tasks_ui(page, resp))
        threading.Thread(target=_load, daemon=True).start()

    def _update_tasks_ui(self, page, resp):
        tree = page.tree
        search = page.search_entry.get().strip().lower()
        tasks = resp.get('tasks', []) if resp['status'] == 'success' else []
        if page.filter_type == "completed":
            tasks = [t for t in tasks if t.get('status') == 'Завершена']
        else:
            tasks = [t for t in tasks if t.get('status') != 'Завершена']
        if search:
            tasks = [t for t in tasks if search in t.get('title','').lower()]

        for item in tree.get_children():
            tree.delete(item)
        for t in tasks:
            deadline = t.get('deadline','—')
            if deadline and deadline != '—':
                try: deadline = datetime.strptime(deadline, '%Y-%m-%d %H:%M').strftime('%d.%m.%Y %H:%M')
                except:
                    try: deadline = datetime.strptime(deadline, '%Y-%m-%d').strftime('%d.%m.%Y')
                    except: pass
            status = t['status']
            if status == "Завершена": status = "✅ Завершена"
            elif status == "В работе": status = "🔄 В работе"
            elif status == "Заморожена": status = "❄️ Заморожена"
            else: status = "⏳ Новая"

            hours = t.get('estimated_hours', 0)
            rates_str = t.get('hourly_rates', '')
            salary = '—'
            if hours > 0 and rates_str and rates_str.strip() and rates_str != '':
                try:
                    rates = [float(r.strip()) for r in rates_str.split(',') if r.strip()]
                    coeff = COEFFICIENTS.get(t.get('complexity','Средняя'), 1.0)
                    if rates:
                        salary = f"{sum(rates) * hours * coeff:.2f} ₽"
                except Exception:
                    pass

            created_at = t.get('created_at', '')
            if created_at:
                try:
                    dt = datetime.strptime(created_at, '%Y-%m-%dT%H:%M:%S.%f')
                    created_at = dt.strftime('%d.%m.%Y %H:%M')
                except:
                    pass

            confirmation = t.get('confirmation', '—')

            tree.insert("", "end", values=(
                t['id'], t['title'], t.get('priority',''), t.get('complexity',''),
                status, hours, deadline, t.get('assignees','')[:60],
                t.get('creator_name', '—'), created_at, confirmation, salary
            ))
        page.tasks = tasks

    def _sort_tasks(self, filter_type, col, reverse=False):
        page = self.pages.get(filter_type)
        if not page or not page.tasks: return
        tasks = page.tasks.copy()
        key_map = {
            "ID": "id", "Задача": "title", "Приоритет": "priority",
            "Сложность": "complexity", "Статус": "status",
            "Часы": "estimated_hours", "Дедлайн": "deadline",
            "Исполнители": "assignees", "Назначил": "creator_name",
            "Когда назначена": "created_at", "Готовность": "confirmation",
            "💰 ЗП": "estimated_hours"
        }
        key = key_map.get(col, "id")
        tasks.sort(key=lambda t: (t.get(key, '') or ''), reverse=reverse)
        tree = page.tree
        for item in tree.get_children(): tree.delete(item)
        for t in tasks:
            deadline = t.get('deadline','—')
            if deadline and deadline != '—':
                try: deadline = datetime.strptime(deadline, '%Y-%m-%d %H:%M').strftime('%d.%m.%Y %H:%M')
                except:
                    try: deadline = datetime.strptime(deadline, '%Y-%m-%d').strftime('%d.%m.%Y')
                    except: pass
            status = t['status']
            if status == "Завершена": status = "✅ Завершена"
            elif status == "В работе": status = "🔄 В работе"
            elif status == "Заморожена": status = "❄️ Заморожена"
            else: status = "⏳ Новая"
            hours = t.get('estimated_hours', 0)
            rates_str = t.get('hourly_rates', '')
            salary = '—'
            if hours > 0 and rates_str and rates_str.strip() and rates_str != '':
                try:
                    rates = [float(r.strip()) for r in rates_str.split(',') if r.strip()]
                    coeff = COEFFICIENTS.get(t.get('complexity','Средняя'), 1.0)
                    if rates:
                        salary = f"{sum(rates) * hours * coeff:.2f} ₽"
                except: pass
            created_at = t.get('created_at', '')
            if created_at:
                try:
                    dt = datetime.strptime(created_at, '%Y-%m-%dT%H:%M:%S.%f')
                    created_at = dt.strftime('%d.%m.%Y %H:%M')
                except:
                    pass
            confirmation = t.get('confirmation', '—')
            tree.insert("", "end", values=(
                t['id'], t['title'], t.get('priority',''), t.get('complexity',''),
                status, hours, deadline, t.get('assignees','')[:60],
                t.get('creator_name', '—'), created_at, confirmation, salary
            ))
        tree.heading(col, command=lambda: self._sort_tasks(filter_type, col, not reverse))

    def _change_status(self, tree, filter_type):
        sel = tree.selection()
        if not sel: return
        task_id = tree.item(sel[0])['values'][0]
        dlg = StatusDialog(self)
        self.wait_window(dlg)
        if dlg.result:
            def _update():
                resp = self.api.update_status(task_id, dlg.result)
                self.after(0, lambda: self._on_status_updated(resp, filter_type))
            threading.Thread(target=_update, daemon=True).start()

    def _on_status_updated(self, resp, filter_type):
        if resp['status'] == 'success':
            messagebox.showinfo("Статус", resp.get('message', 'Статус обновлён'))
            self.load_tasks(filter_type)
            self.refresh_profile()
        else:
            messagebox.showerror("Ошибка", resp.get('message', ''))

    def _delete_selected_task(self, filter_type):
        page = self.pages.get(filter_type)
        if not page: return
        tree = page.tree
        sel = tree.selection()
        if not sel: return
        task_id = tree.item(sel[0])['values'][0]
        if messagebox.askyesno("Удаление", f"Удалить задачу #{task_id}?"):
            def _del():
                resp = self.api.delete_task(task_id)
                self.after(0, lambda: self._on_task_deleted(resp, filter_type))
            threading.Thread(target=_del, daemon=True).start()

    def _on_task_deleted(self, resp, filter_type):
        if resp['status'] == 'success':
            self.load_tasks(filter_type)
        else:
            messagebox.showerror("Ошибка", resp.get('message', ''))

    def _show_context_menu(self, event):
        page = self.current_page
        if not page or not hasattr(page, 'tree'): return
        tree = page.tree
        sel = tree.selection()
        if not sel: return
        task_id = tree.item(sel[0])['values'][0]
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label="💬 Чат задачи", command=lambda: self._open_chat(task_id))
        menu.add_command(label="📋 История статусов", command=lambda: self._open_log(task_id))
        menu.post(event.x_root, event.y_root)

    # ---------- Чат ----------
    def _open_chat(self, task_id):
        if task_id in self.chat_windows:
            win = self.chat_windows[task_id]
            if win.winfo_exists():
                win.lift()
                win.focus_force()
                return
            else:
                del self.chat_windows[task_id]

        comments_resp = self.api.get_comments(task_id)
        comments = comments_resp.get('comments', []) if comments_resp['status'] == 'success' else []

        win = ctk.CTkToplevel(self)
        win.title(f"Чат задачи #{task_id}")
        win.geometry("500x400")
        win.protocol("WM_DELETE_WINDOW", lambda: self._close_chat(task_id))

        text = ctk.CTkTextbox(win, wrap="word", state="normal")
        text.pack(fill="both", expand=True, padx=10, pady=(10, 0))

        for c in comments:
            text.insert("end", f"{c['author']} [{c['created_at']}]:\n{c['comment']}\n\n")
        text.configure(state="disabled")

        entry_frame = ctk.CTkFrame(win)
        entry_frame.pack(fill="x", padx=10, pady=(5, 10))
        entry = ctk.CTkEntry(entry_frame, placeholder_text="Введите сообщение...")
        entry.pack(side="left", fill="x", expand=True, padx=(0, 5))

        def send_message():
            msg = entry.get().strip()
            if not msg:
                return
            text.configure(state="normal")
            author = self.user.get('name', self.user['login'])
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            text.insert("end", f"{author} [{now}]:\n{msg}\n\n")
            text.see("end")
            text.configure(state="disabled")
            entry.delete(0, "end")

            def send_to_server():
                resp = self.api.add_comment(task_id, msg)
                if resp['status'] != 'success':
                    self.after(0, lambda: self._remove_last_message(text))
            threading.Thread(target=send_to_server, daemon=True).start()

        btn_send = ctk.CTkButton(entry_frame, text="➤", width=40, command=send_message)
        btn_send.pack(side="right")
        entry.bind("<Return>", lambda e: send_message())

        self.chat_windows[task_id] = win

    def _remove_last_message(self, text_widget):
        text_widget.configure(state="normal")
        for _ in range(3):
            text_widget.delete("end-2l", "end-1l")
        text_widget.insert("end", "❌ Ошибка отправки. Попробуйте ещё раз.\n\n")
        text_widget.configure(state="disabled")

    def _close_chat(self, task_id):
        if task_id in self.chat_windows:
            self.chat_windows[task_id].destroy()
            del self.chat_windows[task_id]

    # ---------- История статусов ----------
    def _open_log(self, task_id):
        log_resp = self.api.get_task_log(task_id)
        log = log_resp.get('log', []) if log_resp['status'] == 'success' else []
        win = ctk.CTkToplevel(self)
        win.title(f"История задачи #{task_id}")
        win.geometry("400x300")
        text = ctk.CTkTextbox(win, wrap="word")
        text.pack(fill="both", expand=True, padx=10, pady=10)
        for entry in log:
            text.insert("end", f"{entry['changed_at']} – {entry['changer_name']}\n"
                              f"{entry['old_status']} → {entry['new_status']}\n\n")
        text.configure(state="disabled")

    # ---------- Уведомления ----------
    def _poll_notifications(self):
        while True:
            try:
                resp = self.api.get_notifications()
                if resp['status'] == 'success':
                    for n in resp.get('notifications', []):
                        self.after(0, lambda msg=n['message']: messagebox.showinfo("🔔 Уведомление", msg))
            except:
                pass
            time.sleep(30)

    # ---------- Дашборд ----------
    def _build_dashboard_page(self):
        frame = ctk.CTkFrame(self.container, fg_color=("white", "#1e1e2f"))
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(0, weight=1)

        tree_frame = ctk.CTkFrame(frame, fg_color="transparent")
        tree_frame.pack(fill="both", expand=True, padx=10, pady=10)
        cols = ("Сотрудник", "Должность", "Активных задач", "Часов")
        self.dash_tree = ttk.Treeview(tree_frame, columns=cols, show="headings", height=15)
        for c in cols:
            self.dash_tree.heading(c, text=c)
            self.dash_tree.column(c, width=150)
        self.dash_tree.pack(side="left", fill="both", expand=True)
        scroll = ctk.CTkScrollbar(tree_frame, command=self.dash_tree.yview)
        scroll.pack(side="right", fill="y")
        self.dash_tree.configure(yscrollcommand=scroll.set)
        ctk.CTkButton(frame, text="🔄 Обновить", command=self.load_dashboard).pack(pady=5)
        return frame

    def load_dashboard(self):
        resp = self.api.get_dashboard()
        if resp['status'] == 'success':
            for item in self.dash_tree.get_children():
                self.dash_tree.delete(item)
            for row in resp['dashboard']:
                self.dash_tree.insert("", "end", values=(
                    row.get('name',''), row.get('position',''),
                    row.get('active_tasks',0), row.get('total_hours',0)
                ))

    # ---------- Создание задачи ----------
    def _build_create_page(self):
        frame = ctk.CTkScrollableFrame(self.container, fg_color=("white", "#1e1e2f"))
        ctk.CTkLabel(frame, text="Новая задача", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=10)
        self.entry_title = ctk.CTkEntry(frame, placeholder_text="Название")
        self.entry_title.pack(fill="x", padx=20, pady=5)
        self.text_desc = ctk.CTkTextbox(frame, height=80)
        self.text_desc.pack(fill="x", padx=20, pady=5)

        row1 = ctk.CTkFrame(frame, fg_color="transparent")
        row1.pack(fill="x", padx=20, pady=5)
        ctk.CTkLabel(row1, text="Приоритет:").pack(side="left")
        self.combo_prio = ctk.CTkComboBox(row1, values=["Низкий","Средний","Высокий","Критичный"], width=100)
        self.combo_prio.set("Средний"); self.combo_prio.pack(side="left", padx=5)
        ctk.CTkLabel(row1, text="Сложность:").pack(side="left", padx=(10,0))
        self.combo_complex = ctk.CTkComboBox(row1, values=["Низкая","Средняя","Высокая"], width=100)
        self.combo_complex.set("Средняя"); self.combo_complex.pack(side="left", padx=5)

        row2 = ctk.CTkFrame(frame, fg_color="transparent")
        row2.pack(fill="x", padx=20, pady=5)
        ctk.CTkLabel(row2, text="Часы:").pack(side="left")
        self.entry_hours = ctk.CTkEntry(row2, width=60)
        self.entry_hours.insert(0,"0"); self.entry_hours.pack(side="left", padx=5)

        ctk.CTkLabel(row2, text="Дедлайн:").pack(side="left", padx=(10,0))
        try:
            from tkcalendar import DateEntry
            self.dl_picker = DateEntry(frame, width=12, background='darkblue', foreground='white',
                                       borderwidth=2, date_pattern='yyyy-MM-dd', mindate=TODAY)
            self.dl_picker.pack(side="left", padx=2)
            self.use_calendar = True
        except:
            self.entry_dl_date = ctk.CTkEntry(row2, width=100)
            self.entry_dl_date.insert(0, TODAY.strftime('%Y-%m-%d'))
            self.entry_dl_date.pack(side="left", padx=2)
            self.use_calendar = False

        ctk.CTkLabel(row2, text="Время (ЧЧ:ММ):").pack(side="left", padx=(10,0))
        self.entry_dl_time = ctk.CTkEntry(row2, width=60, placeholder_text="12:00")
        self.entry_dl_time.pack(side="left", padx=2)

        ctk.CTkLabel(frame, text="Исполнители:").pack(anchor="w", padx=20, pady=(5,0))
        self.assign_frame = ctk.CTkScrollableFrame(frame, height=120, fg_color="transparent")
        self.assign_frame.pack(fill="x", padx=20, pady=5)
        self.assign_vars = []

        ctk.CTkButton(frame, text="✅ Создать задачу", command=self.create_task).pack(pady=15)
        return frame

    def load_assignees_for_create(self):
        for w in self.assign_frame.winfo_children(): w.destroy()
        self.assign_vars.clear()
        resp = self.api.get_employees()
        if resp['status'] != 'success': return
        for emp in resp['employees']:
            var = tk.BooleanVar()
            name = f"{emp.get('last_name','')} {emp.get('first_name','')} ({emp.get('position','')})"
            ctk.CTkCheckBox(self.assign_frame, text=name, variable=var).pack(anchor="w", pady=2)
            self.assign_vars.append((emp['emp_id'], var))

    def create_task(self):
        title = self.entry_title.get().strip()
        if not title:
            messagebox.showerror("Ошибка","Введите название"); return
        desc = self.text_desc.get("1.0","end-1c")
        priority = self.combo_prio.get()
        complexity = self.combo_complex.get()
        try:
            hours = float(self.entry_hours.get())
        except:
            hours = 0
        if hours <= 0:
            messagebox.showerror("Ошибка","Часы должны быть больше 0"); return

        if self.use_calendar:
            date_str = self.dl_picker.get()
        else:
            date_str = self.entry_dl_date.get().strip()
        time_str = self.entry_dl_time.get().strip()

        if date_str:
            if not time_str:
                deadline_str = date_str + " 23:59"
            else:
                try:
                    datetime.strptime(time_str, '%H:%M')
                except:
                    messagebox.showerror("Ошибка","Время должно быть в формате ЧЧ:ММ"); return
                deadline_str = date_str + " " + time_str
            try:
                dl_dt = datetime.strptime(deadline_str, '%Y-%m-%d %H:%M')
                if dl_dt < datetime.now():
                    messagebox.showerror("Ошибка","Дедлайн уже прошёл"); return
            except Exception as e:
                messagebox.showerror("Ошибка",f"Неверный формат даты/времени: {e}"); return
        else:
            deadline_str = None

        assignees = [eid for eid, var in self.assign_vars if var.get()]
        if not assignees:
            messagebox.showerror("Ошибка","Выберите исполнителей"); return

        def _create():
            resp = self.api.create_task({
                'title': title, 'description': desc, 'priority': priority,
                'complexity': complexity, 'estimated_hours': hours,
                'deadline': deadline_str,
                'assignees': assignees
            })
            self.after(0, lambda: self._on_task_created(resp))
        threading.Thread(target=_create, daemon=True).start()

    def _on_task_created(self, resp):
        if resp['status'] == 'success':
            messagebox.showinfo("Успех", f"Задача #{resp['task_id']} создана")
            self.entry_title.delete(0,"end")
            self.text_desc.delete("1.0","end")
            self.entry_hours.delete(0,"end"); self.entry_hours.insert(0,"0")
            if self.use_calendar:
                self.dl_picker.set_date(TODAY)
            else:
                self.entry_dl_date.delete(0,"end"); self.entry_dl_date.insert(0,TODAY.strftime('%Y-%m-%d'))
            self.entry_dl_time.delete(0,"end")
            for _, var in self.assign_vars: var.set(False)
            for p in ("tasks","available"):
                self.load_tasks(p)
        else:
            messagebox.showerror("Ошибка", resp.get('message','Ошибка'))

    # ---------- Сотрудники ----------
    def _build_users_page(self):
        frame = ctk.CTkFrame(self.container, fg_color=("white", "#1e1e2f"))
        frame.grid_columnconfigure(0, weight=1)
        self.users_frame = ctk.CTkScrollableFrame(frame, fg_color="transparent")
        self.users_frame.pack(fill="both", expand=True, padx=10, pady=10)
        ctk.CTkButton(frame, text="Обновить", command=self.load_users_list).pack(pady=5)
        return frame

    def load_users_list(self):
        for w in self.users_frame.winfo_children(): w.destroy()
        resp = self.api.get_all_users()
        if resp['status'] != 'success': return
        for u in resp['users']:
            row = ctk.CTkFrame(self.users_frame, fg_color="transparent")
            row.pack(fill="x", pady=2, padx=5)
            st = "🟢" if u['is_active'] else "🔴"
            name = f"{u.get('last_name','')} {u.get('first_name','')}".strip() or u['login']
            ctk.CTkLabel(row, text=f"{st} {name} (ур.{u['access_level']})", anchor="w",
                         text_color=("black", "white")).pack(side="left", padx=5)
            if self.level == 10 and u['is_active'] and u['login'] != self.user['login']:
                ctk.CTkButton(row, text="🚫", width=30, command=lambda l=u['login']: self.kick_user(l)).pack(side="right", padx=5)

    def kick_user(self, login):
        if messagebox.askyesno("Подтверждение", f"Заблокировать {login}?"):
            self.api.kick_user(login)
            self.load_users_list()

    def logout(self):
        self.destroy()
        LoginWindow().mainloop()

# ------------------ Диалог смены статуса -----------------
class StatusDialog(ctk.CTkToplevel):
    def __init__(self, master):
        super().__init__(master)
        self.result = None
        self.title("Изменить статус")
        self.geometry("250x130")
        self.resizable(False, False)
        self.grab_set()
        ctk.CTkLabel(self, text="Новый статус:").pack(pady=10)
        self.combo = ctk.CTkComboBox(self, values=["Новая","В работе","Заморожена","Завершена"])
        self.combo.set("В работе")
        self.combo.pack(pady=5)
        ctk.CTkButton(self, text="ОК", command=lambda: (setattr(self, 'result', self.combo.get()), self.destroy())).pack(pady=5)

if __name__ == "__main__":
    LoginWindow().mainloop()