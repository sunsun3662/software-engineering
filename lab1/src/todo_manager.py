# 导入所需模块：json处理、正则表达式、日期时间、文件路径、GUI库
import json
import re
from datetime import datetime, timedelta
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk


# 主应用类，继承自tkinter的Tk窗口
class TodoManagerApp(tk.Tk):
    # 类常量：统一的日期时间格式化字符串
    DATE_FORMAT = "%Y-%m-%d %H:%M"

    # 初始化方法：创建窗口、加载数据、构建界面
    def __init__(self):
        super().__init__()  # 调用父类初始化
        self.title("待办事项管理器")  # 设置窗口标题
        self.geometry("980x640")  # 设置初始窗口大小
        self.minsize(860, 560)  # 设置窗口最小尺寸

        # 获取项目根目录，定义数据文件路径（data/tasks_data.json）
        project_root = Path(__file__).resolve().parent.parent
        self.data_file = project_root / "data" / "tasks_data.json"
        self.data_file.parent.mkdir(parents=True, exist_ok=True)  # 确保data文件夹存在

        # 核心数据变量
        self.tasks = []  # 存储所有任务的列表（树形结构）
        self.next_id = 1  # 下一个新增任务的ID（自增）
        self.total_var = tk.StringVar(value="0")  # 总任务数量显示变量
        self.done_var = tk.StringVar(value="0")   # 已完成任务数量变量
        self.overdue_var = tk.StringVar(value="0")# 逾期任务数量变量
        self.current_task_id = None  # 当前选中的任务ID
        self.form_dirty = False      # 表单是否被修改（未保存）
        self._syncing_form = False   # 正在同步表单数据（防止触发修改标记）
        self._suspend_select_sync = False  # 暂停选中同步（刷新时用）

        # 界面初始化流程
        self._configure_style()    # 配置界面样式（颜色、字体、主题）
        self._build_ui()           # 构建所有UI组件
        self._load_tasks()         # 从JSON文件加载历史任务
        self._refresh_tree()       # 刷新任务列表树
        # 延迟800ms启动提醒检查，避免启动时窗口焦点问题
        self.after(800, self._check_reminders)

    # 配置全局样式：颜色、字体、按钮、表格样式
    def _configure_style(self):
        self.configure(bg="#eaf0f6")  # 主窗口背景色
        style = ttk.Style(self)
        style.theme_use("clam")  # 使用clam主题

        # 定义各类组件样式
        style.configure("TFrame", background="#eaf0f6")
        style.configure("Banner.TFrame", background="#0f766e")
        style.configure("Card.TFrame", background="#ffffff", relief="flat")
        style.configure("Header.TLabel", background="#0f766e", foreground="#f8fafc", font=("Microsoft YaHei UI", 19, "bold"))
        style.configure("Sub.TLabel", background="#0f766e", foreground="#ccfbf1", font=("Microsoft YaHei UI", 10))
        style.configure("CardTitle.TLabel", background="#ffffff", foreground="#0f172a", font=("Microsoft YaHei UI", 12, "bold"))
        style.configure("Field.TLabel", background="#ffffff", foreground="#334155", font=("Microsoft YaHei UI", 10, "bold"))
        style.configure("Hint.TLabel", background="#ffffff", foreground="#64748b", font=("Microsoft YaHei UI", 9))
        style.configure("Status.TLabel", background="#eaf0f6", foreground="#475569", font=("Microsoft YaHei UI", 10))
        style.configure("TEntry", padding=6)
        # 按钮样式：主要、强调、普通、危险
        style.configure("Primary.TButton", font=("Microsoft YaHei UI", 10, "bold"), padding=8, background="#0f766e", foreground="#ffffff")
        style.configure("Accent.TButton", font=("Microsoft YaHei UI", 10, "bold"), padding=8, background="#0369a1", foreground="#ffffff")
        style.configure("Neutral.TButton", font=("Microsoft YaHei UI", 10), padding=8, background="#e2e8f0", foreground="#0f172a")
        style.configure("Danger.TButton", font=("Microsoft YaHei UI", 10, "bold"), padding=8, background="#b91c1c", foreground="#ffffff")
        # 按钮点击效果
        style.map("Primary.TButton", background=[("active", "#0b5f58")])
        style.map("Accent.TButton", background=[("active", "#075985")])
        style.map("Neutral.TButton", background=[("active", "#cbd5e1")])
        style.map("Danger.TButton", background=[("active", "#991b1b")])
        # 任务表格样式
        style.configure(
            "Treeview",
            rowheight=30,
            font=("Microsoft YaHei UI", 10),
            fieldbackground="#ffffff",
            background="#ffffff",
            foreground="#0f172a",
        )
        style.configure("Treeview.Heading", font=("Microsoft YaHei UI", 10, "bold"), background="#dbe7f3", foreground="#1e293b")
        style.map("Treeview", background=[("selected", "#bfdbfe")], foreground=[("selected", "#0b2545")])

    # 构建完整UI界面：顶部横幅、左侧编辑区、右侧列表区
    def _build_ui(self):
        # 根容器
        root_frame = ttk.Frame(self, padding=16)
        root_frame.pack(fill="both", expand=True)

        # 顶部横幅
        banner = ttk.Frame(root_frame, style="Banner.TFrame", padding=(18, 12))
        banner.pack(fill="x")
        ttk.Label(banner, text="个人待办事项管理器", style="Header.TLabel").pack(anchor="w")
        ttk.Label(
            banner,
            text="支持父子任务、自动保存、逾期高亮与定时提醒 | 标准时间格式: YYYY-MM-DD HH:MM",
            style="Sub.TLabel",
        ).pack(anchor="w", pady=(3, 0))

        # 主体区域
        body = ttk.Frame(root_frame)
        body.pack(fill="both", expand=True, pady=(12, 0))

        # 左侧面板：任务编辑区
        left_panel = ttk.Frame(body, style="Card.TFrame", padding=16, width=320)
        left_panel.pack(side="left", fill="y")
        left_panel.pack_propagate(False)  # 固定宽度

        ttk.Label(left_panel, text="任务编辑区", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(left_panel, text="新增任务、更新提醒和常用操作", style="Hint.TLabel").pack(anchor="w", pady=(2, 14))

        # 任务内容输入框
        ttk.Label(left_panel, text="任务内容", style="Field.TLabel").pack(anchor="w")
        self.task_entry = ttk.Entry(left_panel, font=("Microsoft YaHei UI", 11))
        self.task_entry.pack(fill="x", pady=(6, 12), ipady=4)
        self.task_entry.bind("<KeyRelease>", self._mark_form_dirty)  # 输入时标记表单已修改

        # 提醒时间输入框
        ttk.Label(left_panel, text="提醒时间", style="Field.TLabel").pack(anchor="w")
        self.due_entry = ttk.Entry(left_panel, font=("Consolas", 10))
        self.due_entry.pack(fill="x", pady=(6, 6), ipady=4)
        self.due_entry.bind("<KeyRelease>", self._mark_form_dirty)
        ttk.Label(left_panel, text="可填: 2026-03-16 21:30 / 03-16 21:30 / 21:30", style="Hint.TLabel").pack(anchor="w", pady=(0, 14))

        # 功能按钮
        ttk.Button(left_panel, text="新增父任务", style="Primary.TButton", command=self._add_root_task).pack(fill="x", pady=(0, 8))
        ttk.Button(left_panel, text="新增子任务", style="Accent.TButton", command=self._add_subtask).pack(fill="x", pady=(0, 8))
        ttk.Button(left_panel, text="保存修改", style="Accent.TButton", command=self._edit_selected_task).pack(fill="x", pady=(0, 8))
        ttk.Button(left_panel, text="更新提醒", style="Neutral.TButton", command=self._update_selected_due_time).pack(fill="x", pady=(0, 8))
        ttk.Button(left_panel, text="清空提醒", style="Neutral.TButton", command=self._clear_selected_due_time).pack(fill="x", pady=(0, 8))
        ttk.Button(left_panel, text="完成/取消", style="Neutral.TButton", command=self._toggle_task).pack(fill="x", pady=(0, 8))
        ttk.Button(left_panel, text="删除任务", style="Danger.TButton", command=self._delete_task).pack(fill="x", pady=(0, 2))

        # 右侧面板：任务列表 + 统计
        right_panel = ttk.Frame(body, style="Card.TFrame", padding=12)
        right_panel.pack(side="left", fill="both", expand=True, padx=(12, 0))

        # 统计卡片行
        stat_row = tk.Frame(right_panel, bg="#ffffff")
        stat_row.pack(fill="x", pady=(2, 10))
        self._build_stat_card(stat_row, "总任务", self.total_var, "#dbeafe", "#1e3a8a")
        self._build_stat_card(stat_row, "已完成", self.done_var, "#dcfce7", "#166534")
        self._build_stat_card(stat_row, "逾期未完成", self.overdue_var, "#fee2e2", "#991b1b")

        # 任务列表容器
        list_card = ttk.Frame(right_panel, style="Card.TFrame", padding=2)
        list_card.pack(fill="both", expand=True)

        # 任务树表格（支持父子层级）
        columns = ("status", "due")
        self.tree = ttk.Treeview(list_card, columns=columns, show="tree headings", selectmode="browse")
        self.tree.heading("#0", text="任务")
        self.tree.heading("status", text="状态")
        self.tree.heading("due", text="提醒时间")
        self.tree.column("#0", width=420, anchor="w")
        self.tree.column("status", width=130, anchor="center")
        self.tree.column("due", width=220, anchor="center")
        self.tree.pack(side="left", fill="both", expand=True)

        # 滚动条
        scroll = ttk.Scrollbar(list_card, orient="vertical", command=self.tree.yview)
        scroll.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=scroll.set)

        # 表格标签样式：已完成、待办、逾期
        self.tree.tag_configure("done", foreground="#9ca3af")
        self.tree.tag_configure("todo", foreground="#111827")
        self.tree.tag_configure("overdue", foreground="#b91c1c", background="#fee2e2", font=("Microsoft YaHei UI", 10, "bold"))

        # 绑定事件
        self.tree.bind("<Double-1>", lambda _event: self._toggle_task())  # 双击切换完成状态
        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)         # 选中任务时同步到表单
        self.tree.bind("<Button-3>", self._on_tree_right_click)            # 右键菜单

        # 创建右键菜单
        self._build_context_menu()

        # 底部状态栏
        self.status_var = tk.StringVar(value="就绪")
        ttk.Label(root_frame, textvariable=self.status_var, style="Status.TLabel").pack(anchor="w", pady=(10, 0))

    # 构建统计小卡片（总任务/已完成/逾期）
    def _build_stat_card(self, parent, title, value_var, bg, fg):
        card = tk.Frame(parent, bg=bg, bd=0, highlightthickness=0)
        card.pack(side="left", fill="x", expand=True, padx=4)
        tk.Label(card, text=title, bg=bg, fg=fg, font=("Microsoft YaHei UI", 10, "bold")).pack(anchor="w", padx=12, pady=(8, 2))
        tk.Label(card, textvariable=value_var, bg=bg, fg=fg, font=("Consolas", 18, "bold")).pack(anchor="w", padx=12, pady=(0, 8))

    # 创建右键菜单（任务菜单 + 空白区域菜单）
    def _build_context_menu(self):
        # 任务右键菜单
        self.task_context_menu = tk.Menu(self, tearoff=0)
        self.task_context_menu.add_command(label="保存修改", command=self._edit_selected_task)
        self.task_context_menu.add_separator()
        self.task_context_menu.add_command(label="新增子任务", command=self._add_subtask)
        self.task_context_menu.add_command(label="完成/取消", command=self._toggle_task)
        # 快速延期子菜单
        quick_delay_menu = tk.Menu(self.task_context_menu, tearoff=0)
        quick_delay_menu.add_command(label="延期 10 分钟", command=lambda: self._quick_delay_selected_task(minutes=10))
        quick_delay_menu.add_command(label="延期 1 小时", command=lambda: self._quick_delay_selected_task(hours=1))
        quick_delay_menu.add_command(label="延期 1 天", command=lambda: self._quick_delay_selected_task(days=1))
        self.task_context_menu.add_cascade(label="快速延期", menu=quick_delay_menu)
        self.task_context_menu.add_command(label="更新提醒", command=self._update_selected_due_time)
        self.task_context_menu.add_command(label="清空提醒", command=self._clear_selected_due_time)
        self.task_context_menu.add_separator()
        self.task_context_menu.add_command(label="复制任务名称", command=self._copy_selected_title)
        self.task_context_menu.add_command(label="删除任务", command=self._delete_task)

        # 空白区域右键菜单
        self.blank_context_menu = tk.Menu(self, tearoff=0)
        self.blank_context_menu.add_command(label="新增父任务", command=self._add_root_task)
        self.blank_context_menu.add_command(label="清空输入框", command=self._clear_form)
        self.blank_context_menu.add_command(label="刷新列表", command=self._refresh_tree)

    # 处理右键点击事件
    def _on_tree_right_click(self, event):
        clicked_iid = self.tree.identify_row(event.y)  # 获取点击的行ID

        try:
            if clicked_iid:
                # 选中任务并弹出任务菜单
                self.tree.selection_set(clicked_iid)
                self.tree.focus(clicked_iid)
                self.current_task_id = int(clicked_iid)
                self._on_tree_select()
                self.task_context_menu.tk_popup(event.x_root, event.y_root)
            else:
                # 弹出空白区域菜单
                self.blank_context_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.task_context_menu.grab_release()
            self.blank_context_menu.grab_release()

    # 复制选中任务的名称到剪贴板
    def _copy_selected_title(self):
        selected_id = self._selected_task_id()
        if selected_id is None:
            messagebox.showinfo("请选择任务", "请先在列表中选择要复制的任务。")
            return

        task, _ = self._find_task(selected_id)
        if task is None:
            messagebox.showerror("操作失败", "未找到选中的任务。")
            return

        self.clipboard_clear()
        self.clipboard_append(task["title"])
        self.status_var.set(f"已复制任务名称：{task['title']}")

    # 从JSON文件加载任务数据
    def _load_tasks(self):
        if not self.data_file.exists():
            self.tasks = []
            self.next_id = 1
            return

        try:
            data = json.loads(self.data_file.read_text(encoding="utf-8"))
            self.tasks = data.get("tasks", [])
            self._normalize_task_list(self.tasks)  # 标准化任务结构
            self._sync_parent_completion()         # 同步父子任务完成状态
            self.next_id = self._max_task_id(self.tasks) + 1
        except (OSError, json.JSONDecodeError):
            # 文件损坏时重置数据
            self.tasks = []
            self.next_id = 1
            messagebox.showwarning("读取失败", "历史任务数据已损坏，已重置为空列表。")

    # 保存任务到JSON文件
    def _save_tasks(self):
        payload = {"tasks": self.tasks}
        self.data_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # 标准化任务结构：确保所有字段存在
    def _normalize_task_list(self, task_list):
        for task in task_list:
            task.setdefault("id", self._allocate_id())
            task.setdefault("title", "未命名任务")
            task.setdefault("completed", False)
            task.setdefault("due_at", None)
            task.setdefault("manual_due_at", task.get("due_at"))
            task.setdefault("reminded", False)
            task.setdefault("subtasks", [])
            self._normalize_task_list(task["subtasks"])  # 递归处理子任务

    # 获取最大任务ID（用于新增任务自增）
    def _max_task_id(self, task_list):
        max_id = 0
        for task in task_list:
            max_id = max(max_id, int(task.get("id", 0)))
            max_id = max(max_id, self._max_task_id(task.get("subtasks", [])))
        return max_id

    # 分配新任务ID
    def _allocate_id(self):
        task_id = self.next_id
        self.next_id += 1
        return task_id

    # 创建一个新任务对象
    def _create_task(self, title, due_at=None):
        return {
            "id": self._allocate_id(),
            "title": title,
            "completed": False,
            "due_at": due_at,
            "manual_due_at": due_at,
            "reminded": False,
            "subtasks": [],
        }

    # 解析表单输入：获取任务标题和提醒时间
    def _parse_form(self):
        title = self.task_entry.get().strip()

        if not title:
            messagebox.showwarning("输入不完整", "请先填写任务内容。")
            return None, None

        due_at = self._parse_due_at(self.due_entry.get().strip(), allow_empty=True)
        if due_at is False:
            return None, None

        return title, due_at

    # 智能解析时间字符串（支持：完整日期/月日/仅时间）
    def _parse_due_at(self, due_at_text, allow_empty=False):
        if not due_at_text:
            if allow_empty:
                return None
            messagebox.showwarning("输入不完整", "请输入提醒时间。")
            return False

        text = " ".join(due_at_text.strip().split())
        now = datetime.now()

        # 分割日期和时间
        if " " in text:
            date_part, time_part = text.rsplit(" ", 1)
        else:
            date_part, time_part = "", text

        # 匹配时间格式 HH:MM
        time_match = re.fullmatch(r"(\d{1,2}):(\d{1,2})", time_part)
        if not time_match:
            messagebox.showwarning("时间格式错误", "时间请使用 HH:MM，例如 09:30。")
            return False

        hour = int(time_match.group(1))
        minute = int(time_match.group(2))
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            messagebox.showwarning("时间范围错误", "小时范围 0-23，分钟范围 0-59。")
            return False

        # 处理日期
        if not date_part:
            year, month, day = now.year, now.month, now.day
        else:
            full_date_match = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", date_part)
            short_date_match = re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})", date_part)

            if full_date_match:
                year = int(full_date_match.group(1))
                month = int(full_date_match.group(2))
                day = int(full_date_match.group(3))
            elif short_date_match:
                year = now.year
                month = int(short_date_match.group(1))
                day = int(short_date_match.group(2))
            else:
                messagebox.showwarning(
                    "日期格式错误",
                    "日期请使用 YYYY-MM-DD 或 MM-DD；若只填时间则默认今天。",
                )
                return False

        # 生成最终日期时间
        try:
            parsed = datetime(year, month, day, hour, minute)
            return parsed.strftime(self.DATE_FORMAT)
        except ValueError:
            messagebox.showwarning("日期时间无效", "请输入有效的日期和时间，例如 2026-03-16 21:30。")
            return False

    # 清空表单输入框
    def _clear_form(self):
        self._syncing_form = True
        self.task_entry.delete(0, tk.END)
        self.due_entry.delete(0, tk.END)
        self._syncing_form = False
        self.form_dirty = False
        self.task_entry.focus_set()

    # 标记表单已修改（用户输入时触发）
    def _mark_form_dirty(self, _event=None):
        if not self._syncing_form:
            self.form_dirty = True

    # 获取表格中选中的任务ID
    def _tree_selected_task_id(self):
        selected = self.tree.selection()
        if not selected:
            return None
        try:
            return int(selected[0])
        except ValueError:
            return None

    # 将任务数据填充到表单
    def _fill_form_from_task(self, task):
        self._syncing_form = True
        self.task_entry.delete(0, tk.END)
        self.task_entry.insert(0, task.get("title", ""))
        self.due_entry.delete(0, tk.END)
        # 显示当前生效的提醒时间
        due_to_show = task.get("due_at")
        if due_to_show:
            self.due_entry.insert(0, due_to_show)
        self._syncing_form = False
        self.form_dirty = False

    # 表格选中任务时：同步数据到表单
    def _on_tree_select(self, _event=None):
        if self._suspend_select_sync:
            return

        selected_id = self._tree_selected_task_id()
        if selected_id is None:
            return

        # 避免覆盖未保存的修改
        if self.current_task_id == selected_id and self.form_dirty:
            return

        task, _ = self._find_task(selected_id)
        if task is None:
            return

        self.current_task_id = selected_id
        self._fill_form_from_task(task)

    # 获取当前有效选中的任务ID（兼容刷新后保持选中）
    def _selected_task_id(self):
        selected_id = self._tree_selected_task_id()
        if selected_id is not None:
            self.current_task_id = selected_id
            return selected_id

        # 刷新后仍使用上次选中ID
        if self.current_task_id is not None:
            task, _ = self._find_task(self.current_task_id)
            if task is not None:
                return self.current_task_id

        return None

    # 递归查找指定ID的任务（返回任务+父任务）
    def _find_task(self, task_id, task_list=None, parent=None):
        if task_list is None:
            task_list = self.tasks

        for task in task_list:
            if task["id"] == task_id:
                return task, parent
            found, found_parent = self._find_task(task_id, task["subtasks"], task)
            if found is not None:
                return found, found_parent
        return None, None

    # 同步父子任务完成状态：父任务 = 所有子任务完成
    def _sync_parent_completion(self, task_list=None):
        if task_list is None:
            task_list = self.tasks

        for task in task_list:
            self._sync_parent_completion(task["subtasks"])
            if task["subtasks"]:
                task["completed"] = all(child["completed"] for child in task["subtasks"])
                prev_due = task.get("due_at")
                candidate_due_values = []

                manual_due_at = task.get("manual_due_at")
                if manual_due_at:
                    try:
                        candidate_due_values.append(datetime.strptime(manual_due_at, self.DATE_FORMAT))
                    except ValueError:
                        task["manual_due_at"] = None

                # 父任务时间取子任务最晚时间
                for child in task["subtasks"]:
                    due_at = child.get("due_at")
                    if not due_at:
                        continue
                    try:
                        candidate_due_values.append(datetime.strptime(due_at, self.DATE_FORMAT))
                    except ValueError:
                        continue

                if candidate_due_values:
                    latest_due = max(candidate_due_values).strftime(self.DATE_FORMAT)
                    task["due_at"] = latest_due
                    if prev_due != latest_due and not task.get("completed", False):
                        task["reminded"] = False
                else:
                    task["due_at"] = None
                    task["reminded"] = False

    # 快速延期选中任务（10分钟/1小时/1天）
    def _quick_delay_selected_task(self, minutes=0, hours=0, days=0):
        selected_id = self._selected_task_id()
        if selected_id is None:
            messagebox.showinfo("请选择任务", "请先在列表中选择要延期的任务。")
            return

        task, _ = self._find_task(selected_id)
        if task is None:
            messagebox.showerror("操作失败", "未找到选中的任务。")
            return

        # 基于当前时间或原提醒时间计算新时间
        base_dt = datetime.now()
        current_due = task.get("due_at") or task.get("manual_due_at")
        if current_due:
            try:
                base_dt = datetime.strptime(current_due, self.DATE_FORMAT)
            except ValueError:
                base_dt = datetime.now()

        new_due = base_dt + timedelta(days=days, hours=hours, minutes=minutes)
        new_due_text = new_due.strftime(self.DATE_FORMAT)
        task["manual_due_at"] = new_due_text
        if not task["subtasks"]:
            task["due_at"] = new_due_text
            task["reminded"] = False

        self._sync_parent_completion()
        self._save_tasks()
        self._refresh_tree()
        self.form_dirty = False
        self.status_var.set(f"已延期任务“{task['title']}”到 {task['due_at']}")

    # 判断任务是否逾期（未完成+已到提醒时间）
    def _is_task_overdue(self, task, now_dt):
        if task.get("completed", False):
            return False

        due_at = task.get("due_at")
        if not due_at:
            return False

        try:
            due_dt = datetime.strptime(due_at, self.DATE_FORMAT)
            return due_dt <= now_dt
        except ValueError:
            return False

    # 递归插入任务节点到表格（显示层级、状态、逾期标记）
    def _insert_task_node(self, task, now_dt, parent_iid=""):
        if task["completed"]:
            status_text = "已完成"
            tag = "done"
            display_title = task["title"]
        elif self._is_task_overdue(task, now_dt):
            status_text = "逾期未完成"
            tag = "overdue"
            display_title = f"[逾期] {task['title']}"
        else:
            status_text = "进行中"
            tag = "todo"
            display_title = task["title"]

        due_text = task["due_at"] or "-"

        self.tree.insert(
            parent_iid,
            tk.END,
            iid=str(task["id"]),
            text=display_title,
            values=(status_text, due_text),
            tags=(tag,),
            open=True,
        )

        # 递归插入子任务
        for subtask in task["subtasks"]:
            self._insert_task_node(subtask, now_dt, str(task["id"]))

    # 刷新任务列表表格 + 更新统计数据
    def _refresh_tree(self, from_timer=False):
        keep_selected_id = self.current_task_id
        focused_widget = self.focus_get()
        now = datetime.now()

        # 定时刷新时不打断用户输入
        if from_timer and (self.form_dirty or focused_widget in (self.task_entry, self.due_entry)):
            total, done = self._count_tasks(self.tasks)
            overdue = self._count_overdue(self.tasks, now)
            self.total_var.set(str(total))
            self.done_var.set(str(done))
            self.overdue_var.set(str(overdue))
            self.status_var.set(f"总任务 {total} 项，已完成 {done} 项，逾期 {overdue} 项")
            return

        # 重新渲染表格
        self.tree.delete(*self.tree.get_children())
        for task in self.tasks:
            self._insert_task_node(task, now)

        self._suspend_select_sync = from_timer and self.form_dirty
        try:
            # 保持刷新前的选中状态
            if keep_selected_id is not None and self.tree.exists(str(keep_selected_id)):
                self.tree.selection_set(str(keep_selected_id))
                if not from_timer:
                    self.tree.focus(str(keep_selected_id))
                self.tree.see(str(keep_selected_id))
            elif keep_selected_id is not None:
                self.current_task_id = None
        finally:
            self._suspend_select_sync = False

        # 更新统计数字
        total, done = self._count_tasks(self.tasks)
        overdue = self._count_overdue(self.tasks, now)
        self.total_var.set(str(total))
        self.done_var.set(str(done))
        self.overdue_var.set(str(overdue))
        self.status_var.set(f"总任务 {total} 项，已完成 {done} 项，逾期 {overdue} 项")

    # 递归统计总任务数 & 已完成数
    def _count_tasks(self, task_list):
        total = 0
        done = 0
        for task in task_list:
            total += 1
            if task["completed"]:
                done += 1
            child_total, child_done = self._count_tasks(task["subtasks"])
            total += child_total
            done += child_done
        return total, done

    # 递归统计逾期未完成任务数量
    def _count_overdue(self, task_list, now_dt):
        overdue = 0
        for task in task_list:
            if self._is_task_overdue(task, now_dt):
                overdue += 1
            overdue += self._count_overdue(task["subtasks"], now_dt)
        return overdue

    # 新增顶级父任务
    def _add_root_task(self):
        title, due_at = self._parse_form()
        if title is None:
            return

        self.tasks.append(self._create_task(title, due_at))
        self._save_tasks()
        self._refresh_tree()
        self._clear_form()

    # 为选中任务新增子任务
    def _add_subtask(self):
        selected_id = self._selected_task_id()
        if selected_id is None:
            messagebox.showinfo("请选择父任务", "请先在列表中选择一个父任务。")
            return

        title, due_at = self._parse_form()
        if title is None:
            return

        parent_task, _ = self._find_task(selected_id)
        if parent_task is None:
            messagebox.showerror("操作失败", "未找到选中的父任务。")
            return

        parent_task["subtasks"].append(self._create_task(title, due_at))
        parent_task["completed"] = False  # 新增子任务后父任务自动设为未完成
        self._sync_parent_completion()
        self._save_tasks()
        self._refresh_tree()
        self._clear_form()

    # 保存选中任务的修改（标题+时间）
    def _edit_selected_task(self):
        selected_id = self._selected_task_id()
        if selected_id is None:
            messagebox.showinfo("请选择任务", "请先在列表中选择要修改的任务。")
            return

        title = self.task_entry.get().strip()
        if not title:
            messagebox.showwarning("输入不完整", "任务名称不能为空。")
            return

        due_at = self._parse_due_at(self.due_entry.get().strip(), allow_empty=True)
        if due_at is False:
            return

        task, _ = self._find_task(selected_id)
        if task is None:
            messagebox.showerror("操作失败", "未找到选中的任务。")
            return

        task["title"] = title
        # 父任务/子任务分别处理
        if task["subtasks"]:
            current_effective_due = task.get("due_at")
            if due_at is None:
                task["manual_due_at"] = None
            elif due_at != current_effective_due or task.get("manual_due_at") is None:
                task["manual_due_at"] = due_at
        else:
            task["due_at"] = due_at
            task["manual_due_at"] = due_at
            task["reminded"] = bool(task.get("completed", False)) if due_at else False

        self._sync_parent_completion()
        self._save_tasks()
        self._refresh_tree(from_timer=True)
        self.form_dirty = False
        self.status_var.set(f"已保存任务“{task['title']}”的修改")

    # 更新选中任务的提醒时间
    def _update_selected_due_time(self):
        selected_id = self._selected_task_id()
        if selected_id is None:
            messagebox.showinfo("请选择任务", "请先在列表中选择要更新提醒时间的任务。")
            return

        due_at = self._parse_due_at(self.due_entry.get().strip(), allow_empty=False)
        if due_at is False:
            return

        task, _ = self._find_task(selected_id)
        if task is None:
            messagebox.showerror("操作失败", "未找到选中的任务。")
            return

        task["manual_due_at"] = due_at
        if not task["subtasks"]:
            task["due_at"] = due_at
            task["reminded"] = bool(task.get("completed", False))
        self._sync_parent_completion()
        self._save_tasks()
        self._refresh_tree()
        self.form_dirty = False
        self.status_var.set(f"已更新任务“{task['title']}”的提醒时间")

    # 清空选中任务的提醒时间
    def _clear_selected_due_time(self):
        selected_id = self._selected_task_id()
        if selected_id is None:
            messagebox.showinfo("请选择任务", "请先在列表中选择要清除提醒的任务。")
            return

        task, _ = self._find_task(selected_id)
        if task is None:
            messagebox.showerror("操作失败", "未找到选中的任务。")
            return

        task["manual_due_at"] = None
        if not task["subtasks"]:
            task["due_at"] = None
            task["reminded"] = False
        self._sync_parent_completion()
        self._save_tasks()
        self._refresh_tree()
        self.form_dirty = False
        self.status_var.set(f"已清除任务“{task['title']}”的提醒时间")

    # 切换任务完成状态（子任务可切换，父任务自动管理）
    def _toggle_task(self):
        selected_id = self._selected_task_id()
        if selected_id is None:
            messagebox.showinfo("请选择任务", "请先在列表中选择要操作的任务。")
            return

        task, _ = self._find_task(selected_id)
        if task is None:
            messagebox.showerror("操作失败", "未找到选中的任务。")
            return

        if task["subtasks"]:
            messagebox.showinfo("提示", "父任务状态由子任务自动决定，请完成或取消子任务。")
            return

        task["completed"] = not task["completed"]
        if task["completed"]:
            task["reminded"] = True
        self._sync_parent_completion()
        self._save_tasks()
        self._refresh_tree()

    # 删除选中任务（含确认框）
    def _delete_task(self):
        selected_id = self._selected_task_id()
        if selected_id is None:
            messagebox.showinfo("请选择任务", "请先在列表中选择要删除的任务。")
            return

        if not messagebox.askyesno("确认删除", "删除后不可恢复，确定继续吗？"):
            return

        if self._delete_by_id(selected_id, self.tasks):
            self.current_task_id = None
            self._sync_parent_completion()
            self._save_tasks()
            self._refresh_tree()
            self._clear_form()
        else:
            messagebox.showerror("操作失败", "删除失败，未找到该任务。")

    # 递归删除指定ID的任务
    def _delete_by_id(self, task_id, task_list):
        for idx, task in enumerate(task_list):
            if task["id"] == task_id:
                task_list.pop(idx)
                return True
            if self._delete_by_id(task_id, task["subtasks"]):
                return True
        return False

    # 收集所有已到提醒时间的任务
    def _collect_due_tasks(self, task_list, now_dt, collector):
        for task in task_list:
            due_at = task.get("due_at")
            if due_at and not task.get("reminded", False) and not task.get("completed", False):
                try:
                    due_dt = datetime.strptime(due_at, self.DATE_FORMAT)
                    if due_dt <= now_dt:
                        collector.append(task)
                except ValueError:
                    pass
            self._collect_due_tasks(task["subtasks"], now_dt, collector)

    # 检查任务提醒：每20秒执行一次
    def _check_reminders(self):
        now = datetime.now()
        due_tasks = []
        self._collect_due_tasks(self.tasks, now, due_tasks)

        if due_tasks:
            # 标记为已提醒，避免重复弹窗
            for task in due_tasks:
                task["reminded"] = True

            self._save_tasks()
            # 显示提醒弹窗（最多显示8条）
            titles = "\n".join(f"- {task['title']}（{task['due_at']}）" for task in due_tasks[:8])
            if len(due_tasks) > 8:
                titles += f"\n- 其余 {len(due_tasks) - 8} 项任务请在列表中查看"
            messagebox.showinfo("任务提醒", f"以下任务已到提醒时间：\n{titles}")

        # 刷新界面并设置下一次检查
        self._refresh_tree()
        self.after(20_000, self._check_reminders)


# 程序入口
if __name__ == "__main__":
    app = TodoManagerApp()
    app.mainloop()