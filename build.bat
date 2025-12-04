@echo off
echo ============================================
echo Folder Unlocker Build Script
echo ============================================

echo 1. Installing dependencies...
pip install -r requirements.txt

echo 2. Building executable...
pyinstaller FolderUnlocker.spec --clean

echo ============================================
echo Build Complete!
echo The executable is located in the "dist" folder.
echo ============================================
pause
