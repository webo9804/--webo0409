import customtkinter as ctk
import os
import shutil
import winshell
import json
import ctypes
import sys
import keyboard

# --- 0. 自動取得管理員權限 ---
def is_admin():
    try: return ctypes.windll.shell32.IsUserAnAdmin()
    except: return False

if not is_admin():
    ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, " ".join(sys.argv), None, 1)
    sys.exit()

# --- 1. 路徑與初始化設定 ---
user_desktop = str(winshell.desktop())
public_desktop = str(winshell.common_desktop())
user_profile = os.path.expanduser("~")

onedrive_docs_zh = os.path.join(user_profile, "OneDrive", "文件")
onedrive_docs = os.path.join(user_profile, "OneDrive", "Documents")
standard_docs = os.path.join(user_profile, "Documents")

if os.path.exists(onedrive_docs_zh): DOCS_BASE = onedrive_docs_zh
elif os.path.exists(onedrive_docs): DOCS_BASE = onedrive_docs
else: DOCS_BASE = standard_docs

VAULT_PATH = os.path.join(DOCS_BASE, "DesktopVault")
RECORD_FILE = os.path.join(VAULT_PATH, "records.json") 
WHITELIST_FILE = os.path.join(DOCS_BASE, "cleandesk_whitelist.json")

if not os.path.exists(VAULT_PATH):
    os.makedirs(VAULT_PATH)

is_hidden = False
shift_pressed = False

def on_key_press(event):
    global shift_pressed
    if event.keysym in ('Shift_L', 'Shift_R'): shift_pressed = True

def on_key_release(event):
    global shift_pressed
    if event.keysym in ('Shift_L', 'Shift_R'): shift_pressed = False

# --- 2. 核心資料存取與邏輯 ---
def load_json(filepath):
    if os.path.exists(filepath):
        try:
            with open(filepath, "r", encoding="utf-8") as f: return json.load(f)
        except: return {} if filepath == RECORD_FILE else []
    return {} if filepath == RECORD_FILE else []

def save_json(filepath, data):
    try:
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
    except: pass

def toggle_desktop():
    global is_hidden
    current_mode = mode_menu.get()
    
    if not is_hidden:
        # --- 執行收納 ---
        records = load_json(RECORD_FILE)
        whitelist = load_json(WHITELIST_FILE) if current_mode == "情境：保留名單模式" else []
        
        for desktop in [user_desktop, public_desktop]:
            if not os.path.exists(desktop): continue
            for item in os.listdir(desktop):
                # ⚠️ 這裡已經同步更新了新的白名單防護檔案名稱，防止吸到自己
                if item.lower() not in ["minimaldesk.exe", "minimaldesk.lnk", "desktop.ini", "cleandesk.exe", "cleandesk.lnk"]:
                    if item not in whitelist:
                        src = os.path.join(desktop, item)
                        dst = os.path.join(VAULT_PATH, item)
                        try:
                            if os.path.exists(dst):
                                if os.path.isdir(dst): shutil.rmtree(dst)
                                else: os.remove(dst)
                            shutil.move(src, dst)
                            records[item] = desktop
                        except: pass
        save_json(RECORD_FILE, records)
        is_hidden = True
        update_ui()
    else:
        force_restore()

def force_restore():
    global is_hidden
    records = load_json(RECORD_FILE)
    if os.path.exists(VAULT_PATH):
        for item in os.listdir(VAULT_PATH):
            if item == "records.json": continue
            src = os.path.join(VAULT_PATH, item)
            dst = os.path.join(records.get(item, user_desktop), item)
            try:
                if os.path.exists(dst):
                    if os.path.isdir(dst): shutil.rmtree(dst)
                    else: os.remove(dst)
                shutil.move(src, dst)
            except: pass
            
    if os.path.exists(RECORD_FILE):
        try: os.remove(RECORD_FILE)
        except: pass
    is_hidden = False
    update_ui()

def on_closing():
    force_restore()
    root.destroy()

# --- 3. 獨立跳出視窗：設定保留名單 ---
last_clicked_idx = 0

def open_whitelist_window():
    global last_clicked_idx
    wl_win = ctk.CTkToplevel(root)
    wl_win.title("設定保留名單")
    wl_win.geometry("340x480")
    wl_win.attributes("-topmost", True)
    wl_win.grab_set()
    
    top_frame = ctk.CTkFrame(wl_win, fg_color="transparent")
    top_frame.pack(fill="x", padx=10, pady=(10, 0))
    
    lbl = ctk.CTkLabel(top_frame, text="打勾檔案將留在桌面：", font=("微軟正黑體", 13, "bold"))
    lbl.pack(side="left")
    
    cb_vars = []
    
    def select_all():
        for var in cb_vars: var.set(True)
    def clear_all():
        for var in cb_vars: var.set(False)
        
    btn_all = ctk.CTkButton(top_frame, text="全選", width=50, height=24, command=select_all)
    btn_all.pack(side="right", padx=2)
    btn_clear = ctk.CTkButton(top_frame, text="清空", width=50, height=24, fg_color="#721c24", hover_color="#f8d7da", command=clear_all)
    btn_clear.pack(side="right", padx=2)
    
    scroll = ctk.CTkScrollableFrame(wl_win)
    scroll.pack(fill="both", expand=True, padx=10, pady=5)
    
    whitelist = load_json(WHITELIST_FILE)
    checkboxes_data = {}
    
    all_files = set()
    for d in [user_desktop, public_desktop]:
        if os.path.exists(d):
            for f in os.listdir(d):
                if f.lower() not in ["minimaldesk.exe", "minimaldesk.lnk", "desktop.ini", "cleandesk.exe", "cleandesk.lnk"]:
                    all_files.add(f)
                    
    sorted_files = sorted(list(all_files))
    
    def make_command(index, var):
        def cmd():
            global last_clicked_idx
            if shift_pressed and last_clicked_idx is not None:
                start = min(last_clicked_idx, index)
                end = max(last_clicked_idx, index)
                state = var.get()
                for i in range(start, end + 1): cb_vars[i].set(state)
            last_clicked_idx = index
        return cmd

    for i, f in enumerate(sorted_files):
        var = ctk.BooleanVar(value=(f in whitelist))
        cb_vars.append(var)
        cb = ctk.CTkCheckBox(scroll, text=f, variable=var, font=("微軟正黑體", 12), command=make_command(i, var))
        cb.pack(anchor="w", pady=6, padx=5)
        checkboxes_data[f] = var
        
    def save_and_close():
        new_wl = [f for f, var in checkboxes_data.items() if var.get()]
        save_json(WHITELIST_FILE, new_wl)
        wl_win.destroy()
        
    btn_save = ctk.CTkButton(wl_win, text="💾 儲存名單", command=save_and_close, fg_color="#2ecc71", hover_color="#27ae60", font=("微軟正黑體", 14, "bold"))
    btn_save.pack(pady=10, padx=20, fill="x")

# --- 4. 主視窗 UI 介面 ---
def update_ui():
    if is_hidden:
        btn.configure(text="還原桌面檔案", fg_color="#ff5722", hover_color="#f4511e")
        btn_whitelist.configure(state="disabled", text_color="gray")
        mode_menu.configure(state="disabled")
        status_lbl.configure(text="狀態：桌面已收納 (熱鍵: Ctrl+Alt+H)", text_color="#ff5722")
    else:
        btn.configure(text="一鍵收納桌面", fg_color="#1f538d", hover_color="#163e69")
        btn_whitelist.configure(state="normal", text_color="white")
        mode_menu.configure(state="normal")
        status_lbl.configure(text="狀態：標準桌面模式 (熱鍵: Ctrl+Alt+H)", text_color="#a0a0a0")

def on_mode_change(choice):
    if choice == "情境：一鍵全清空":
        btn_whitelist.pack_forget()
        btn_reset.pack_forget()
        btn_whitelist.pack(padx=20, pady=5, fill="x")
        btn_whitelist.configure(state="disabled", text="⚙️ 全清空模式無需設定")
        btn_reset.pack(padx=20, pady=(5, 10), fill="x")
    else:
        btn_whitelist.pack_forget()
        btn_reset.pack_forget()
        btn_whitelist.pack(padx=20, pady=5, fill="x")
        btn_whitelist.configure(state="normal", text="⚙️ 設定保留名單")
        btn_reset.pack(padx=20, pady=(5, 10), fill="x")

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

root = ctk.CTk()
root.title("MinimalDesk") # 視窗標題同步改名
root.geometry("290x250")
root.attributes("-topmost", True)
root.resizable(False, False)

root.bind_all('<KeyPress>', on_key_press)
root.bind_all('<KeyRelease>', on_key_release)

status_lbl = ctk.CTkLabel(root, text="狀態：標準桌面模式 (熱鍵: Ctrl+Alt+H)", font=("微軟正黑體", 11))
status_lbl.pack(pady=(10, 5))

mode_menu = ctk.CTkOptionMenu(
    root, 
    values=["情境：一鍵全清空", "情境：保留名單模式"],
    command=on_mode_change,
    font=("微軟正黑體", 12),
    fg_color="#2b2b2b",
    button_color="#3d3d3d",
    button_hover_color="#555555"
)
mode_menu.pack(padx=20, pady=5, fill="x")
mode_menu.set("情境：保留名單模式")

btn = ctk.CTkButton(
    root, text="一鍵收納桌面", command=toggle_desktop,
    font=("微軟正黑體", 15, "bold"), fg_color="#1f538d", hover_color="#163e69", height=45
)
btn.pack(padx=20, pady=5, fill="x")

btn_whitelist = ctk.CTkButton(
    root, text="⚙️ 設定保留名單", command=open_whitelist_window,
    font=("微軟正黑體", 12, "bold"), fg_color="#555555", hover_color="#444444", height=30
)
btn_whitelist.pack(padx=20, pady=5, fill="x")

btn_reset = ctk.CTkButton(
    root, text="🚨 強制救援還原 (若有異常點此)", command=force_restore,
    font=("微軟正黑體", 11), fg_color="transparent", hover_color="#2b2b2b", text_color="#e74c3c", height=25
)
btn_reset.pack(padx=20, pady=(5, 10), fill="x")

root.protocol("WM_DELETE_WINDOW", on_closing)

keyboard.add_hotkey('ctrl+alt+h', lambda: root.after(0, toggle_desktop))

if os.path.exists(VAULT_PATH):
    files = [i for i in os.listdir(VAULT_PATH) if i != "records.json"]
    if len(files) > 0:
        is_hidden = True
        update_ui()

root.mainloop()