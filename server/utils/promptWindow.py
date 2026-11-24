import subprocess
import sys


def request_approval_dialog(title: str, message: str) -> bool:
    """Show a Yes/No dialog in its own process; True means 'Yes'."""
    tk_script = (
        "import sys, tkinter as tk; "
        "from tkinter import messagebox; "
        "root = tk.Tk(); root.withdraw(); "
        "root.attributes('-topmost', True); "
        "res = messagebox.askyesno(sys.argv[1], sys.argv[2]); "
        "sys.exit(0 if res else 1)"
    )

    try:
        result = subprocess.run(
            [sys.executable, "-c", tk_script, title, message],
            stderr=subprocess.DEVNULL,
        )
        return result.returncode == 0
    except Exception as e:
        print(f"Failed to show approval popup: {e}")
        return False
