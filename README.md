terminal:
pyinstaller   --onefile   --noconsole   --name SGPv2   --collect-all customtkinter   --collect-submodules tkcalendar   --hidden-import pyodbc   src/mtdataonemine/app/main.py