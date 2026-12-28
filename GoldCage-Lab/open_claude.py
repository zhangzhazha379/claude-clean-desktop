from pathlib import Path
import sys, ctypes

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'ClaudeManager/backend'))
    import console, provision
    try:
        provision._start(console.base_item('3001'))
    except Exception as exc:
        ctypes.windll.user32.MessageBoxW(None, str(exc), 'Claude · 3001', 48)
