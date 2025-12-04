import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import threading

# 兼容性导入：支持作为包运行(tests)和作为脚本运行(build/exe)
try:
    from src.lock_manager import get_lock_manager, LockedProcess
except ImportError:
    from lock_manager import get_lock_manager, LockedProcess

class FolderUnlockerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("文件夹占用检测工具")
        self.root.geometry("600x450")

        # 初始化管理器
        self.lock_manager = get_lock_manager()
        self.current_folder = ""

        # UI 布局
        self.create_widgets()

    def create_widgets(self):
        # 顶部：路径选择
        top_frame = ttk.Frame(self.root, padding="10")
        top_frame.pack(fill=tk.X)

        ttk.Label(top_frame, text="文件夹路径:").pack(side=tk.LEFT)

        self.path_var = tk.StringVar()
        self.path_entry = ttk.Entry(top_frame, textvariable=self.path_var)
        self.path_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)

        self.browse_btn = ttk.Button(top_frame, text="浏览...", command=self.browse_folder)
        self.browse_btn.pack(side=tk.LEFT)

        # 中部：进程列表 (Treeview)
        list_frame = ttk.Frame(self.root, padding="10")
        list_frame.pack(fill=tk.BOTH, expand=True)

        columns = ("pid", "name", "type")
        self.tree = ttk.Treeview(list_frame, columns=columns, show="headings")
        self.tree.heading("pid", text="PID")
        self.tree.heading("name", text="程序名称")
        self.tree.heading("type", text="类型")

        self.tree.column("pid", width=80, anchor="center")
        self.tree.column("name", width=250)
        self.tree.column("type", width=100)

        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscroll=scrollbar.set)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # 底部：操作按钮
        bottom_frame = ttk.Frame(self.root, padding="10")
        bottom_frame.pack(fill=tk.X)

        self.status_var = tk.StringVar(value="就绪")
        ttk.Label(bottom_frame, textvariable=self.status_var, foreground="gray").pack(side=tk.LEFT)

        ttk.Button(bottom_frame, text="刷新检测", command=self.check_locks).pack(side=tk.RIGHT, padx=5)
        ttk.Button(bottom_frame, text="结束选中进程", command=self.kill_selected).pack(side=tk.RIGHT)

    def browse_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.path_var.set(folder)
            self.current_folder = folder
            self.check_locks()

    def check_locks(self):
        path = self.path_var.get()
        if not path:
            messagebox.showwarning("提示", "请先选择一个文件夹")
            return

        self.status_var.set("正在检测...")
        self.root.update()

        # 清空列表
        for item in self.tree.get_children():
            self.tree.delete(item)

        # 获取占用列表
        try:
            processes = self.lock_manager.get_locking_processes(path)

            if not processes:
                self.status_var.set("未发现占用进程")
                messagebox.showinfo("结果", "该文件夹当前未被任何程序锁定。")
            else:
                for p in processes:
                    self.tree.insert("", tk.END, values=(p.pid, p.name, p.app_type))
                self.status_var.set(f"发现 {len(processes)} 个占用进程")

        except Exception as e:
            self.status_var.set("检测出错")
            messagebox.showerror("错误", f"检测失败: {str(e)}")

    def kill_selected(self):
        selected_item = self.tree.selection()
        if not selected_item:
            messagebox.showwarning("提示", "请先在列表中选择一个进程")
            return

        item_data = self.tree.item(selected_item[0])
        pid = item_data['values'][0]
        name = item_data['values'][1]

        confirm = messagebox.askyesno("确认", f"确定要强制结束进程吗？\n\n名称: {name}\nPID: {pid}")
        if confirm:
            self.status_var.set(f"正在结束 {name}...")
            success = self.lock_manager.kill_process(int(pid))

            if success:
                messagebox.showinfo("成功", f"进程 {name} (PID {pid}) 已结束")
                self.check_locks() # 刷新
            else:
                messagebox.showerror("失败", f"无法结束进程 {name}。\n可能需要管理员权限。")
                self.status_var.set("操作失败")

def main():
    root = tk.Tk()
    # 尝试设置高DPI支持 (Windows)
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except:
        pass

    app = FolderUnlockerApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
