import sys
import os
import ctypes
from dataclasses import dataclass
from typing import List, Optional

# 定义数据结构
@dataclass
class LockedProcess:
    pid: int
    name: str
    app_type: str
    icon_path: Optional[str] = None

class BaseLockManager:
    def get_locking_processes(self, folder_path: str) -> List[LockedProcess]:
        raise NotImplementedError

    def kill_process(self, pid: int) -> bool:
        raise NotImplementedError

# --------------------------------------------------------------------------
# Windows Implementation (Real)
# --------------------------------------------------------------------------
class WindowsLockManager(BaseLockManager):
    def __init__(self):
        self.rstrtmgr = ctypes.windll.rstrtmgr
        self.kernel32 = ctypes.windll.kernel32

        # 常量定义
        self.RM_SESSION_KEY_LEN = 16  # 一般是16字节? 文档说是 sizeof(WCHAR) * 256? No, CCH_RM_SESSION_KEY
        # CCH_RM_SESSION_KEY is 256 characters (unicode)

        # 错误码
        self.ERROR_SUCCESS = 0
        self.ERROR_MORE_DATA = 234

        # RM_UNIQUE_PROCESS 结构体
        class RM_UNIQUE_PROCESS(ctypes.Structure):
            _fields_ = [
                ("dwProcessId", ctypes.c_ulong),
                ("ProcessStartTime", ctypes.c_ulonglong), # FILETIME
            ]

        # RM_PROCESS_INFO 结构体
        class RM_PROCESS_INFO(ctypes.Structure):
            _fields_ = [
                ("Process", RM_UNIQUE_PROCESS),
                ("strAppName", ctypes.c_wchar * 256),
                ("strServiceShortName", ctypes.c_wchar * 64),
                ("ApplicationType", ctypes.c_uint),
                ("AppStatus", ctypes.c_uint),
                ("TSSessionId", ctypes.c_ulong),
                ("bRestartable", ctypes.c_int),
            ]

        self.RM_PROCESS_INFO = RM_PROCESS_INFO
        self.RM_UNIQUE_PROCESS = RM_UNIQUE_PROCESS

    def get_locking_processes(self, folder_path: str) -> List[LockedProcess]:
        # 标准化路径
        folder_path = os.path.normpath(os.path.abspath(folder_path))

        # 收集文件列表（深度扫描）
        # Restart Manager 有时对目录句柄检测不完全，添加目录内的文件可以提高检测率
        resources_to_check = [folder_path]
        try:
            # 限制扫描数量，防止超大文件夹导致卡顿
            max_files = 50
            count = 0
            for root, dirs, files in os.walk(folder_path):
                for name in files:
                    if count >= max_files:
                        break
                    resources_to_check.append(os.path.join(root, name))
                    count += 1
                if count >= max_files:
                    break
        except Exception as e:
            print(f"Error walking directory: {e}")

        # 1. Start Session
        session_handle = ctypes.c_ulong()
        session_key = (ctypes.c_wchar * 256)() # buffer for key

        res = self.rstrtmgr.RmStartSession(ctypes.byref(session_handle), 0, session_key)
        if res != 0:
            print(f"RmStartSession failed: {res}")
            return []

        try:
            # 2. Register Resources (Folder + Files)
            # 构造路径数组
            n_files = len(resources_to_check)
            path_array_type = ctypes.c_wchar_p * n_files
            path_array = path_array_type()

            for i, path in enumerate(resources_to_check):
                path_array[i] = path

            res = self.rstrtmgr.RmRegisterResources(
                session_handle,
                n_files, # nFiles
                path_array,
                0, # nApplications
                None,
                0, # nServices
                None
            )

            if res != 0:
                print(f"RmRegisterResources failed: {res}")
                # 如果注册失败，尝试仅注册文件夹（回退机制）
                if n_files > 1:
                    print("Retrying with folder only...")
                    path_ptr = ctypes.c_wchar_p(folder_path)
                    path_array_single = (ctypes.c_wchar_p * 1)(path_ptr)
                    res = self.rstrtmgr.RmRegisterResources(
                        session_handle, 1, path_array_single, 0, None, 0, None
                    )
                    if res != 0:
                         return []
                else:
                    return []

            # 3. Get List
            n_proc_info_needed = ctypes.c_uint(0)
            n_proc_info = ctypes.c_uint(0)
            reason = ctypes.c_uint()

            # 第一次调用获取需要的数量
            res = self.rstrtmgr.RmGetList(
                session_handle,
                ctypes.byref(n_proc_info_needed),
                ctypes.byref(n_proc_info),
                None,
                ctypes.byref(reason)
            )

            if res == self.ERROR_MORE_DATA:
                n_proc_info = n_proc_info_needed
                # 分配内存
                process_info_array = (self.RM_PROCESS_INFO * n_proc_info.value)()

                res = self.rstrtmgr.RmGetList(
                    session_handle,
                    ctypes.byref(n_proc_info_needed),
                    ctypes.byref(n_proc_info),
                    process_info_array,
                    ctypes.byref(reason)
                )

            if res != 0:
                print(f"RmGetList failed: {res}")
                return []

            # 解析结果
            result = []
            for i in range(n_proc_info.value):
                info = process_info_array[i]
                pid = info.Process.dwProcessId
                name = info.strAppName
                app_type = str(info.ApplicationType)
                # ApplicationType: 0=Unknown, 1=MainWindow, 2=OtherWindow, 3=Service, 4=Explorer, 5=Console...

                # 优化类型显示
                type_map = {
                    0: "未知", 1: "应用程序", 2: "后台程序", 3: "服务",
                    4: "资源管理器", 5: "控制台"
                }
                type_str = type_map.get(info.ApplicationType, "其他")

                result.append(LockedProcess(
                    pid=pid,
                    name=name,
                    app_type=type_str
                ))

            return result

        finally:
            self.rstrtmgr.RmEndSession(session_handle)

    def kill_process(self, pid: int) -> bool:
        try:
            # PROCESS_TERMINATE = 0x0001
            # PROCESS_QUERY_INFORMATION = 0x0400 (needed sometimes)
            # SYNCHRONIZE = 0x00100000

            # 使用 OpenProcess 打开进程
            handle = self.kernel32.OpenProcess(0x0001, False, pid)
            if not handle:
                return False

            # 使用 TerminateProcess 结束进程
            success = self.kernel32.TerminateProcess(handle, 1)
            self.kernel32.CloseHandle(handle)
            return bool(success)
        except Exception as e:
            print(f"Kill failed: {e}")
            return False


# --------------------------------------------------------------------------
# Linux/Mock Implementation (Simulated)
# --------------------------------------------------------------------------
class MockLockManager(BaseLockManager):
    def get_locking_processes(self, folder_path: str) -> List[LockedProcess]:
        # 模拟返回一些数据
        print(f"[Mock] Checking locks on: {folder_path}")
        return [
            LockedProcess(pid=1234, name="WINWORD.EXE", app_type="应用程序"),
            LockedProcess(pid=5678, name="explorer.exe", app_type="资源管理器"),
            LockedProcess(pid=9999, name="background_task.exe", app_type="后台程序"),
        ]

    def kill_process(self, pid: int) -> bool:
        print(f"[Mock] Killing process PID={pid}...")
        return True

# --------------------------------------------------------------------------
# Factory
# --------------------------------------------------------------------------
def get_lock_manager() -> BaseLockManager:
    if sys.platform == 'win32':
        try:
            return WindowsLockManager()
        except Exception as e:
            print(f"Failed to load Windows Lock Manager: {e}")
            print("Falling back to Mock (Development Mode)")
            return MockLockManager()
    else:
        return MockLockManager()
