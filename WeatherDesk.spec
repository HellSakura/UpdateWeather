import sys
from pathlib import Path

mac = sys.platform == 'darwin'
assets = [(str(p), 'img') for p in Path('img').iterdir() if p.is_file() and p.name.isascii()]
assets.append(('img/icons/lucide', 'img/icons/lucide'))
a = Analysis(['main.py'], datas=assets, excludes=['tkinter', 'PySide6.QtQml', 'PySide6.QtQuick'],
            hiddenimports=['AppKit', 'objc'] if mac else [])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='WeatherDesk',
          icon='img/desk.icns' if mac else 'img/desk.ico', console=False, upx=False)
dist = COLLECT(exe, a.binaries, a.datas, name='WeatherDesk', upx=False)
if mac:
    app = BUNDLE(dist, name='WeatherDesk.app', icon='img/desk.icns',
                 bundle_identifier='com.hellsakura.weatherdesk')
