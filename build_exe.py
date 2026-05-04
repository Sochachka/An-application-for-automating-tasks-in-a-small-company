import PyInstaller.__main__
import os

separator = ';' if os.name == 'nt' else ':'

PyInstaller.__main__.run([
    'client.pyw',
    '--name=TaskPlanner',
    '--onefile',
    '--windowed',
    '--icon=assets/icon.ico',
    f'--add-data=assets/icon.ico{separator}assets/',
    '--hidden-import=PIL',
    '--hidden-import=requests',
    '--hidden-import=customtkinter',
    '--hidden-import=hashlib',
    '--hidden-import=tkcalendar',
])