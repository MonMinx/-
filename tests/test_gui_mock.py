import unittest
from unittest.mock import patch, MagicMock
import sys

# Mock tkinter before importing gui
sys.modules['tkinter'] = MagicMock()
sys.modules['tkinter.ttk'] = MagicMock()
sys.modules['tkinter.filedialog'] = MagicMock()
sys.modules['tkinter.messagebox'] = MagicMock()

import src.gui
from src.lock_manager import MockLockManager, LockedProcess

class TestLockManagerLogic(unittest.TestCase):
    def test_mock_manager_returns_processes(self):
        manager = MockLockManager()
        processes = manager.get_locking_processes("C:\\Test")
        self.assertEqual(len(processes), 3)
        self.assertEqual(processes[0].name, "WINWORD.EXE")

    def test_mock_manager_kill(self):
        manager = MockLockManager()
        result = manager.kill_process(1234)
        self.assertTrue(result)

class TestGuiLogic(unittest.TestCase):
    def setUp(self):
        # Since we mocked tkinter, we can just instantiate the app
        self.root = MagicMock()
        self.app = src.gui.FolderUnlockerApp(self.root)

    def tearDown(self):
        pass

    @patch('src.gui.get_lock_manager')
    def test_check_locks_populates_tree(self, mock_get_manager):
        # Setup Mock Manager
        mock_mgr_instance = MagicMock()
        mock_mgr_instance.get_locking_processes.return_value = [
            LockedProcess(pid=100, name="test.exe", app_type="App")
        ]
        mock_get_manager.return_value = mock_mgr_instance

        # Re-init app to pick up the mock manager
        self.app = src.gui.FolderUnlockerApp(self.root)

        # Mock get_children to return something so the loop runs
        self.app.tree.get_children.return_value = ['dummy_id']

        # Action
        self.app.path_var.set("/tmp/test")
        self.app.check_locks()

        # Verify
        # Since tree is a mock, we check if insert was called
        self.app.tree.delete.assert_called() # Cleared old items
        self.app.tree.insert.assert_called() # Inserted new items

        # Check arguments of insert
        args, kwargs = self.app.tree.insert.call_args
        # insert("", END, values=(...))
        self.assertEqual(kwargs['values'][1], "test.exe")

    @patch('src.gui.get_lock_manager')
    def test_kill_process_flow(self, mock_get_manager):
        # Setup
        mock_mgr_instance = MagicMock()
        mock_mgr_instance.kill_process.return_value = True
        mock_get_manager.return_value = mock_mgr_instance

        # Mock messagebox inside src.gui (which is already a mock module)
        # But we need to configure the return value of askyesno
        src.gui.messagebox.askyesno.return_value = True

        # Re-init
        self.app = src.gui.FolderUnlockerApp(self.root)

        # Mock selection
        self.app.tree.selection.return_value = ["item1"]
        self.app.tree.item.return_value = {'values': [999, "bad.exe", "App"]}

        # Action
        self.app.kill_selected()

        # Verify call
        mock_mgr_instance.kill_process.assert_called_with(999)
        src.gui.messagebox.showinfo.assert_called()

if __name__ == '__main__':
    unittest.main()
