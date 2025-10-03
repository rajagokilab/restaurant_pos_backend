# restaurant_pos_modern.py
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import sqlite3
from datetime import datetime
from fpdf import FPDF
import os
import platform
import subprocess

# ------------------- Database Setup -------------------
DB_FILE = "restaurant.db"
conn = sqlite3.connect(DB_FILE)
c = conn.cursor()

c.execute("""CREATE TABLE IF NOT EXISTS menu (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    price REAL NOT NULL
)""")

c.execute("""CREATE TABLE IF NOT EXISTS tables (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    status TEXT DEFAULT 'Available'
)""")

c.execute("""CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    table_id INTEGER,
    item_id INTEGER,
    quantity INTEGER,
    status TEXT DEFAULT 'Pending',
    order_time TEXT,
    FOREIGN KEY(table_id) REFERENCES tables(id),
    FOREIGN KEY(item_id) REFERENCES menu(id)
)""")
conn.commit()

# ------------------- Sample Data (only if empty) -------------------
def setup_sample_data():
    c.execute("SELECT COUNT(*) FROM menu")
    if c.fetchone()[0] == 0:
        sample_menu = [
            ("Classic Burger", 6.50),
            ("Margherita Pizza", 9.00),
            ("Pasta Alfredo", 7.25),
            ("Grilled Sandwich", 4.75),
            ("French Fries", 2.50),
            ("Coke", 1.75),
            ("Iced Tea", 1.95)
        ]
        c.executemany("INSERT INTO menu (name, price) VALUES (?,?)", sample_menu)

    c.execute("SELECT COUNT(*) FROM tables")
    if c.fetchone()[0] == 0:
        sample_tables = [("Table 1",), ("Table 2",), ("Table 3",), ("Table 4",)]
        c.executemany("INSERT INTO tables (name) VALUES (?)", sample_tables)
    conn.commit()

setup_sample_data()

# ------------------- Helper DB loaders -------------------
def load_menu():
    c.execute("SELECT id, name, price FROM menu ORDER BY name")
    return c.fetchall()

def load_tables():
    c.execute("SELECT id, name FROM tables ORDER BY id")
    return c.fetchall()

# ------------------- Application UI -------------------
root = tk.Tk()
root.title("🍽️ Restaurant POS")
root.geometry("1100x680")
root.configure(bg="#f6f8fb")

# Style
style = ttk.Style()
style.theme_use("clam")
style.configure("Treeview", rowheight=26, font=("Segoe UI", 11), fieldbackground="#ffffff")
style.configure("Treeview.Heading", font=("Segoe UI", 12, "bold"), background="#2f6fb2", foreground="white")
style.map("Treeview", background=[("selected", "#8fb4ff")])

def create_button(parent, text, command, bg="#2f6fb2", fg="white", width=16):
    btn = tk.Button(parent, text=text, command=command, bg=bg, fg=fg, bd=0,
                    font=("Segoe UI", 11, "bold"), activebackground="#1f5ea1", padx=12, pady=8)
    btn.bind("<Enter>", lambda e: btn.config(bg="#1f5ea1"))
    btn.bind("<Leave>", lambda e: btn.config(bg=bg))
    return btn

# Frames
frame_tables = tk.LabelFrame(root, text="Tables", font=("Segoe UI", 12, "bold"), bg="#f6f8fb")
frame_tables.place(x=10, y=10, width=210, height=420)

frame_order = tk.LabelFrame(root, text="Order Entry", font=("Segoe UI", 12, "bold"), bg="#f6f8fb")
frame_order.place(x=230, y=10, width=860, height=330)

frame_kitchen = tk.LabelFrame(root, text="Kitchen Screen (Pending Orders)", font=("Segoe UI", 12, "bold"), bg="#f6f8fb")
frame_kitchen.place(x=10, y=440, width=1080, height=220)

# Status bar
status_bar = tk.Label(root, text="Ready", bd=1, relief="sunken", anchor="w", bg="#e9eef6", font=("Segoe UI", 10))
status_bar.pack(side="bottom", fill="x")

# ------------------- Table Buttons -------------------
tables = load_tables()
selected_table = tk.IntVar(value=0)

def select_table(table_id):
    selected_table.set(table_id)
    status_bar.config(text=f"Selected {get_table_name(table_id)}")
    refresh_order_table()

def get_table_name(table_id):
    c.execute("SELECT name FROM tables WHERE id=?", (table_id,))
    r = c.fetchone()
    return r[0] if r else f"Table {table_id}"

# create table buttons dynamically
for t in tables:
    btn = create_button(frame_tables, t[1], lambda tid=t[0]: select_table(tid), bg="#6c757d")
    btn.pack(padx=8, pady=8, fill="x")

# ------------------- Menu & Order Entry -------------------
menu_items = load_menu()
menu_display = [f"{m[1]} (${m[2]:.2f})" for m in menu_items]

tk.Label(frame_order, text="Menu Item:", bg="#f6f8fb", font=("Segoe UI", 11)).grid(row=0, column=0, padx=8, pady=12, sticky="w")
menu_combo = ttk.Combobox(frame_order, values=menu_display, font=("Segoe UI", 11), state="readonly", width=40)
menu_combo.grid(row=0, column=1, padx=8, pady=12, sticky="w")
menu_combo.set("Select Item")

tk.Label(frame_order, text="Qty:", bg="#f6f8fb", font=("Segoe UI", 11)).grid(row=0, column=2, padx=8, pady=12, sticky="e")
qty_entry = tk.Entry(frame_order, font=("Segoe UI", 11), width=6)
qty_entry.grid(row=0, column=3, padx=8, pady=12, sticky="w")
qty_entry.insert(0, "1")

def add_order():
    table_id = selected_table.get()
    if table_id == 0:
        messagebox.showerror("Select Table", "Please select a table first.")
        return
    item_index = menu_combo.current()
    if item_index == -1:
        messagebox.showerror("Select Item", "Please select a menu item.")
        return
    try:
        qty = int(qty_entry.get())
        if qty <= 0:
            raise ValueError
    except ValueError:
        messagebox.showerror("Invalid Quantity", "Enter a valid positive integer quantity.")
        return
    item_id = menu_items[item_index][0]
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute("INSERT INTO orders (table_id, item_id, quantity, order_time) VALUES (?,?,?,?)",
              (table_id, item_id, qty, now))
    conn.commit()
    menu_combo.set("Select Item")
    qty_entry.delete(0, tk.END)
    qty_entry.insert(0, "1")
    status_bar.config(text=f"Order added to {get_table_name(table_id)}")
    refresh_order_table()
    refresh_kitchen_screen()

add_btn = create_button(frame_order, "Add Order", add_order, bg="#2f6fb2")
add_btn.grid(row=0, column=4, padx=8, pady=12)

# Order treeview (per selected table)
order_tree = ttk.Treeview(frame_order, columns=("Item", "Qty", "Price", "Total"), show="headings", height=10)
order_tree.grid(row=1, column=0, columnspan=5, padx=8, pady=6, sticky="nsew")
for col in ("Item", "Qty", "Price", "Total"):
    order_tree.heading(col, text=col)
    order_tree.column(col, anchor="center")
# alternating colors will be applied in refresh

# make the grid expand nicely
frame_order.grid_rowconfigure(1, weight=1)
frame_order.grid_columnconfigure(1, weight=1)

def refresh_order_table():
    for r in order_tree.get_children():
        order_tree.delete(r)
    table_id = selected_table.get()
    if table_id == 0:
        return
    c.execute("""SELECT orders.id, menu.name, orders.quantity, menu.price, (orders.quantity * menu.price)
                 FROM orders JOIN menu ON orders.item_id = menu.id
                 WHERE orders.table_id=? AND orders.status='Pending'""", (table_id,))
    rows = c.fetchall()
    for i, r in enumerate(rows):
        iid = r[0]
        vals = (r[1], r[2], f"{r[3]:.2f}", f"{r[4]:.2f}")
        tag = "even" if i % 2 == 0 else "odd"
        order_tree.insert("", "end", iid=str(iid), values=vals, tags=(tag,))
    order_tree.tag_configure("even", background="#ffffff")
    order_tree.tag_configure("odd", background="#f3f7ff")

# Remove selected order (e.g., cancel)
def cancel_selected_order():
    sel = order_tree.selection()
    if not sel:
        messagebox.showinfo("Cancel Order", "Select an order row to cancel.")
        return
    iid = sel[0]
    order_id = int(iid)
    if messagebox.askyesno("Confirm", "Cancel the selected order?"):
        c.execute("DELETE FROM orders WHERE id=?", (order_id,))
        conn.commit()
        refresh_order_table()
        refresh_kitchen_screen()
        status_bar.config(text="Order cancelled.")

cancel_btn = create_button(frame_order, "Cancel Selected Order", cancel_selected_order, bg="#dc3545")
cancel_btn.grid(row=2, column=0, columnspan=2, padx=8, pady=10, sticky="w")

# ------------------- Kitchen Screen (Pending Orders) -------------------
kitchen_tree = ttk.Treeview(frame_kitchen, columns=("Table", "Item", "Qty", "Time"), show="headings", height=8)
kitchen_tree.pack(fill="both", expand=True, padx=8, pady=8)
for col in ("Table", "Item", "Qty", "Time"):
    kitchen_tree.heading(col, text=col)
    kitchen_tree.column(col, anchor="center")

def refresh_kitchen_screen():
    for r in kitchen_tree.get_children():
        kitchen_tree.delete(r)
    c.execute("""SELECT orders.id, tables.name, menu.name, orders.quantity, orders.order_time
                 FROM orders
                 JOIN tables ON orders.table_id = tables.id
                 JOIN menu ON orders.item_id = menu.id
                 WHERE orders.status='Pending'
                 ORDER BY orders.order_time ASC""")
    rows = c.fetchall()
    for r in rows:
        # show without order id in columns, but keep it as iid
        kitchen_tree.insert("", "end", iid=str(r[0]), values=(r[1], r[2], r[3], r[4]))

# Mark a kitchen order as 'In Progress' or 'Completed' from kitchen (optional)
def mark_order_completed_from_kitchen():
    sel = kitchen_tree.selection()
    if not sel:
        messagebox.showinfo("Kitchen", "Select an order for kitchen action.")
        return
    order_id = int(sel[0])
    if messagebox.askyesno("Complete", "Mark selected order as completed?"):
        c.execute("UPDATE orders SET status='Completed' WHERE id=?", (order_id,))
        conn.commit()
        refresh_kitchen_screen()
        refresh_order_table()
        status_bar.config(text="Order marked completed by kitchen.")

kitchen_actions_frame = tk.Frame(frame_kitchen, bg="#f6f8fb")
kitchen_actions_frame.pack(fill="x", padx=8, pady=(0,8))
kitchen_done_btn = create_button(kitchen_actions_frame, "Mark Completed (Kitchen)", mark_order_completed_from_kitchen, bg="#28a745")
kitchen_done_btn.pack(side="left", padx=6)

# ------------------- Billing / Generate Cashier Bill -------------------
def generate_bill_for_table():
    table_id = selected_table.get()
    if table_id == 0:
        messagebox.showerror("No Table", "Select a table to generate bill.")
        return
    # get pending orders for table
    c.execute("""SELECT orders.id, menu.name, orders.quantity, menu.price, (orders.quantity * menu.price)
                 FROM orders JOIN menu ON orders.item_id = menu.id
                 WHERE orders.table_id=? AND orders.status='Pending'""", (table_id,))
    rows = c.fetchall()
    if not rows:
        messagebox.showinfo("No Orders", "No pending orders for this table.")
        return

    subtotal = sum([r[4] for r in rows])
    gst = round(subtotal * 0.05, 2)  # 5% GST — change as needed
    total = round(subtotal + gst, 2)

    # Create PDF bill
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", "B", 16)
    pdf.cell(0, 10, f"Restaurant Bill - {get_table_name(table_id)}", ln=True, align="C")
    pdf.set_font("Arial", "", 12)
    pdf.ln(6)
    pdf.cell(70, 8, "Item", 1)
    pdf.cell(25, 8, "Qty", 1)
    pdf.cell(35, 8, "Price", 1)
    pdf.cell(35, 8, "Total", 1, ln=True)

    for r in rows:
        pdf.cell(70, 8, str(r[1])[:30], 1)  # truncate for presentation
        pdf.cell(25, 8, str(r[2]), 1)
        pdf.cell(35, 8, f"{r[3]:.2f}", 1)
        pdf.cell(35, 8, f"{r[4]:.2f}", 1, ln=True)
        # mark order completed
        c.execute("UPDATE orders SET status='Completed' WHERE id=?", (r[0],))

    pdf.ln(6)
    pdf.cell(0, 8, f"Subtotal: {subtotal:.2f}", ln=True)
    pdf.cell(0, 8, f"GST (5%): {gst:.2f}", ln=True)
    pdf.cell(0, 8, f"Total: {total:.2f}", ln=True)
    pdf.ln(6)
    pdf.set_font("Arial", "I", 10)
    pdf.multi_cell(0, 6, "Thank you for dining with us!", align="C")

    # Save file
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"bill_table{table_id}_{ts}.pdf"
    pdf.output(filename)
    conn.commit()
    refresh_order_table()
    refresh_kitchen_screen()
    status_bar.config(text=f"Bill generated: {filename}")

    # Attempt to send to printer (best-effort; may differ by OS)
    try:
        system_name = platform.system()
        if system_name == "Windows":
            # Windows: use default print verb
            os.startfile(filename, "print")
        else:
            # macOS / Linux — use lp
            subprocess.run(["lp", filename], check=False)
        messagebox.showinfo("Printed", f"Bill saved as {filename} and sent to printer (if configured).")
    except Exception:
        messagebox.showinfo("Saved", f"Bill saved as {filename}. (Printer may not be configured.)")

bill_btn = create_button(frame_order, "Generate Bill (Cashier)", generate_bill_for_table, bg="#28a745")
bill_btn.grid(row=2, column=3, padx=8, pady=10, sticky="e")

# ------------------- Product Management (optional UI) -------------------
def manage_products_window():
    win = tk.Toplevel(root)
    win.title("Manage Menu Items")
    win.geometry("520x420")
    win.configure(bg="#f6f8fb")

    tree = ttk.Treeview(win, columns=("ID", "Name", "Price"), show="headings", height=12)
    tree.pack(fill="both", expand=True, padx=8, pady=8)
    for col in ("ID", "Name", "Price"):
        tree.heading(col, text=col)
        tree.column(col, anchor="center")

    def refresh_products():
        for r in tree.get_children():
            tree.delete(r)
        c.execute("SELECT id, name, price FROM menu ORDER BY name")
        for row in c.fetchall():
            tree.insert("", "end", values=(row[0], row[1], f"{row[2]:.2f}"))

    def add_product():
        def save():
            name = e_name.get().strip()
            try:
                price = float(e_price.get())
            except ValueError:
                messagebox.showerror("Invalid", "Enter a valid price.")
                return
            if not name:
                messagebox.showerror("Invalid", "Enter product name.")
                return
            c.execute("INSERT INTO menu (name, price) VALUES (?, ?)", (name, price))
            conn.commit()
            refresh_products()
            add_win.destroy()
        add_win = tk.Toplevel(win)
        add_win.title("Add Menu Item")
        tk.Label(add_win, text="Name:").grid(row=0, column=0, padx=8, pady=8)
        e_name = tk.Entry(add_win, width=30)
        e_name.grid(row=0, column=1, padx=8, pady=8)
        tk.Label(add_win, text="Price:").grid(row=1, column=0, padx=8, pady=8)
        e_price = tk.Entry(add_win, width=10)
        e_price.grid(row=1, column=1, padx=8, pady=8)
        tk.Button(add_win, text="Save", command=save, bg="#2f6fb2", fg="white").grid(row=2, column=0, columnspan=2, pady=10)

    def delete_product():
        sel = tree.selection()
        if not sel:
            messagebox.showinfo("Select", "Select a product to delete.")
            return
        pid = tree.item(sel[0])["values"][0]
        if messagebox.askyesno("Confirm", "Delete selected product?"):
            c.execute("DELETE FROM menu WHERE id=?", (pid,))
            conn.commit()
            refresh_products()

    btn_frame = tk.Frame(win, bg="#f6f8fb")
    btn_frame.pack(fill="x", padx=8, pady=6)
    tk.Button(btn_frame, text="Add Item", command=add_product, bg="#2f6fb2", fg="white").pack(side="left", padx=6)
    tk.Button(btn_frame, text="Delete Item", command=delete_product, bg="#dc3545", fg="white").pack(side="left", padx=6)
    refresh_products()

manage_btn = create_button(frame_tables, "Manage Menu", manage_products_window, bg="#ff8c00")
manage_btn.pack(padx=8, pady=6, fill="x")

# ------------------- Initial refresh calls -------------------
refresh_kitchen_screen()
refresh_order_table()

# Update UI periodically (kitchen auto-refresh)
def periodic_refresh():
    refresh_kitchen_screen()
    root.after(3000, periodic_refresh)  # refresh every 3 seconds

periodic_refresh()

# Graceful DB close on exit
def on_close():
    try:
        conn.commit()
        conn.close()
    except Exception:
        pass
    root.destroy()

root.protocol("WM_DELETE_WINDOW", on_close)
root.mainloop()
