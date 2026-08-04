# -*- mode: python ; coding: utf-8 -*-
import os
from PyInstaller.utils.hooks import collect_data_files, collect_submodules, collect_all

block_cipher = None

try:
    import vedo
    vedo_installdir = os.path.dirname(vedo.__file__)
    vedo_fontsdir = os.path.join(vedo_installdir, 'fonts')
except ImportError:
    raise RuntimeError("Could not find 'vedo' installation. Ensure your virtual environment is active.")

added_files = [
    (vedo_fontsdir, 'fonts'),
]
added_files += collect_data_files('vedo')
vtk_datas, vtk_binaries, vtk_hiddenimports = collect_all('vtkmodules')

a = Analysis(
    ['../main.py'],
    pathex=[],
    binaries=[],
    datas=added_files,
    hiddenimports=collect_submodules('vedo') + [
        'vtk',
        'vtkmodules',
        'vtkmodules.qt',
        'vtkmodules.qt.QVTKRenderWindowInteractor',
        #'torch', 
        #'torch_geometric',
        #'networkx', 
        #'scipy', 
        # Remove 'torch._numpy' from here if you added it earlier
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        #'torch.utils.tensorboard', # Blocks tensorboard logging bindings
        #'torch.distributions',     # Blocks random sampling distributions if unused
        #'torch.testing',           # Excludes massive internal unit testing frameworks
        #'scipy.spatial.tests',     # Removes test suites from heavy scipy frameworks
        'PySide6',
        'shiboken6',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

# EXE now only targets core scripts, leaving libraries intact
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True, # <-- Keeps framework binaries out of the zip stream
    name='main',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

# COLLECT handles organizing the dependencies cleanly
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name='main',
)

# BUNDLE wraps the folder collection into a standard, clean macOS app
app = BUNDLE(
    coll,  # <-- Feeds the collection structure rather than just a single binary
    name='SAMS Visualizer.app',
    icon='/Users/lachlan/Desktop/Github/SAMS-Viz/build/Icon.icns',
    bundle_identifier='com.SAMS.Visualizer',
    info_plist={
        'CFBundleShortVersionString': '2026.7.20',
        'CFBundleVersion': '2026.7.20',
        'NSPrincipalClass': 'NSApplication',
        'NSHighResolutionCapable': True,
    },
)

# --- AUTOMATED FINDFER DOUBLE-CLICK WRAPPER HACK ---
import sys
if sys.platform == 'darwin':
    import stat
    
    # Locate the generated bundle paths
    app_path = os.path.join('dist', 'SAMS Visualizer.app')
    macos_dir = os.path.join(app_path, 'Contents', 'MacOS')
    real_binary = os.path.join(macos_dir, 'main')
    wrapper_script = os.path.join(macos_dir, 'SAMS_Launcher')

    # Rename the original entry point binary
    if os.path.exists(real_binary) and not os.path.exists(real_binary + '_raw'):
        os.rename(real_binary, real_binary + '_raw')

    # Write a bash launcher script to mimic a clean terminal environment
    script_content = """#!/bin/bash
DIR="$(cd "$(dirname "$0")"; pwd)"
export PYTORCH_JIT=0
export VEDO_FONTS_DIR="$DIR/../Resources/fonts"
cd "$DIR"
exec "./main_raw" "$@"
"""
    
    # Save the wrapper and make it executable
    with open(real_binary, 'w') as f:
        f.write(script_content)
        
    st = os.stat(real_binary)
    os.chmod(real_binary, st.st_mode | stat.S_IEXEC)
    print("Successfully injected Finder double-click wrapper wrapper.")