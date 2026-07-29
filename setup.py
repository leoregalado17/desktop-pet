"""py2app build script.

    python3 setup.py py2app          # release build -> dist/Salah Pet.app
    python3 setup.py py2app -A       # alias build, fast, for iterating locally

An alias build symlinks back into this source tree, so it is only usable on
this machine; use the plain build for anything you intend to move or share.
"""

from setuptools import setup

APP = ["main.py"]

OPTIONS = {
    # argv_emulation pulls in Carbon event handling and hangs PySide6 apps.
    "argv_emulation": False,
    # Copying the package (rather than zipping it into site-packages.zip)
    # keeps salahpet/assets/frames readable via __file__ at runtime.
    # Quartz is what finds the window he stands on and moves the pointer when
    # he kicks it. It is optional at runtime -- salahpet degrades gracefully
    # without it -- but the bundle should ship it.
    "packages": ["salahpet", "Quartz", "objc", "Foundation", "CoreFoundation"],
    "includes": ["PySide6.QtCore", "PySide6.QtGui", "PySide6.QtWidgets"],
    # Qt ships a lot we never touch; dropping it takes the bundle from
    # ~1.5 GB to something sane.
    "excludes": [
        "PySide6.Qt3DAnimation", "PySide6.Qt3DCore", "PySide6.Qt3DExtras",
        "PySide6.Qt3DInput", "PySide6.Qt3DLogic", "PySide6.Qt3DRender",
        "PySide6.QtBluetooth", "PySide6.QtCharts", "PySide6.QtDataVisualization",
        "PySide6.QtDesigner", "PySide6.QtHelp", "PySide6.QtMultimedia",
        "PySide6.QtMultimediaWidgets", "PySide6.QtNetworkAuth", "PySide6.QtNfc",
        "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets", "PySide6.QtPdf",
        "PySide6.QtPdfWidgets", "PySide6.QtPositioning", "PySide6.QtQml",
        "PySide6.QtQuick", "PySide6.QtQuick3D", "PySide6.QtQuickControls2",
        "PySide6.QtQuickWidgets", "PySide6.QtRemoteObjects", "PySide6.QtScxml",
        "PySide6.QtSensors", "PySide6.QtSerialPort", "PySide6.QtSpatialAudio",
        "PySide6.QtSql", "PySide6.QtStateMachine", "PySide6.QtSvg",
        "PySide6.QtSvgWidgets", "PySide6.QtTest", "PySide6.QtTextToSpeech",
        "PySide6.QtUiTools", "PySide6.QtWebChannel", "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineQuick", "PySide6.QtWebEngineWidgets",
        "PySide6.QtWebSockets", "PySide6.QtXml",
        "PIL", "py2app", "setuptools", "tkinter", "pydoc_data",
    ],
    "iconfile": "assets/AppIcon.icns",
    "plist": {
        "CFBundleName": "Salah Pet",
        "CFBundleDisplayName": "Salah Pet",
        "CFBundleIdentifier": "com.example.salahpet",
        "CFBundleVersion": "1.0.0",
        "CFBundleShortVersionString": "1.0.0",
        "NSHighResolutionCapable": True,
        "LSMinimumSystemVersion": "12.0",
        # The pet is an accessory: no Dock tile, no menu bar. Quitting is done
        # from its own right-click menu.
        "LSUIElement": True,
    },
}

setup(
    name="SalahPet",
    app=APP,
    options={"py2app": OPTIONS},
    setup_requires=["py2app"],
)
