# vedo_hook.py
import os
import socket
import sys

try:
    _instance_lock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # Using an obscure local port to create a lightweight execution lock
    _instance_lock.bind(('127.0.0.1', 47999))
    _instance_lock.listen(1)
except socket.error:
    # If the port is already taken, a copy is running. Exit silently!
    sys.exit(0)

# Inject environment overrides safely within the genuine binary execution runtime
os.environ['PYTORCH_JIT'] = '0'

if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
    real_fonts_dir = os.path.join(sys._MEIPASS, 'fonts')
    os.environ["VEDO_FONTS_DIR"] = real_fonts_dir
    
    _orig_listdir = os.listdir
    _orig_isdir = os.path.isdir
    _orig_exists = os.path.exists

    def patched_listdir(path):
        if path in ('fonts', 'fonts/', './fonts', './fonts/'):
            return _orig_listdir(real_fonts_dir)
        return _orig_listdir(path)

    def patched_isdir(path):
        if path in ('fonts', 'fonts/', './fonts', './fonts/'):
            return _orig_isdir(real_fonts_dir)
        return _orig_isdir(path)

    def patched_exists(path):
        if path in ('fonts', 'fonts/', './fonts', './fonts/'):
            return _orig_exists(real_fonts_dir)
        return _orig_exists(path)

    os.listdir = patched_listdir
    os.path.isdir = patched_isdir
    os.path.exists = patched_exists
    