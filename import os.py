import os
import hashlib
import threading
from datetime import datetime
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

class DuplicateFinderApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Hash-Based Duplicate File Detector")
        self.root.geometry("800x600")
        self.root.minsize(600, 400)

        # UI Setup
        self.setup_ui()
        
        # Data storage
        self.duplicates = {} # {hash: [list of file paths]}
        self.is_scanning = False

    def setup_ui(self):
        # Top Frame: Controls
        control_frame = tk.Frame(self.root, padx=10, pady=10)
        control_frame.pack(fill=tk.X)

        self.btn_select = tk.Button(control_frame, text="1. Select Directory to Scan", command=self.start_scan_thread, bg="#4CAF50", fg="white", font=("Arial", 10, "bold"))
        self.btn_select.pack(side=tk.LEFT, padx=5)

        self.lbl_status = tk.Label(control_frame, text="Ready", fg="gray")
        self.lbl_status.pack(side=tk.LEFT, padx=10)

        self.btn_delete = tk.Button(control_frame, text="2. Delete Selected", command=self.delete_selected, bg="#f44336", fg="white", state=tk.DISABLED)
        self.btn_delete.pack(side=tk.RIGHT, padx=5)

        # Progress Bar
        self.progress = ttk.Progressbar(self.root, orient="horizontal", mode="determinate")
        self.progress.pack(fill=tk.X, padx=10, pady=5)

        # Middle Frame: Results Treeview
        tree_frame = tk.Frame(self.root, padx=10, pady=10)
        tree_frame.pack(fill=tk.BOTH, expand=True)

        # Scrollbars
        tree_scroll_y = tk.Scrollbar(tree_frame)
        tree_scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        tree_scroll_x = tk.Scrollbar(tree_frame, orient="horizontal")
        tree_scroll_x.pack(side=tk.BOTTOM, fill=tk.X)

        # Treeview Configuration
        self.tree = ttk.Treeview(tree_frame, columns=("Size", "Date", "Path"), yscrollcommand=tree_scroll_y.set, xscrollcommand=tree_scroll_x.set)
        self.tree.heading("#0", text="File Name / Hash Group", anchor=tk.W)
        self.tree.heading("Size", text="Size (KB)", anchor=tk.W)
        self.tree.heading("Date", text="Created/Modified", anchor=tk.W)
        self.tree.heading("Path", text="Full Path", anchor=tk.W)
        
        self.tree.column("#0", width=250)
        self.tree.column("Size", width=100)
        self.tree.column("Date", width=150)
        self.tree.column("Path", width=400)

        self.tree.pack(fill=tk.BOTH, expand=True)
        tree_scroll_y.config(command=self.tree.yview)
        tree_scroll_x.config(command=self.tree.xview)

    def start_scan_thread(self):
        if self.is_scanning:
            return
            
        directory = filedialog.askdirectory()
        if not directory:
            return

        self.tree.delete(*self.tree.get_children())
        self.btn_delete.config(state=tk.DISABLED)
        self.is_scanning = True
        self.lbl_status.config(text=f"Scanning: {directory}...", fg="blue")
        self.progress["value"] = 0

        # Run the intensive scan on a background thread to prevent GUI freezing
        thread = threading.Thread(target=self.scan_directory, args=(directory,))
        thread.daemon = True
        thread.start()

    def get_file_hash(self, filepath, chunk_size=65536):
        """Computes the SHA-256 hash of a file efficiently using chunks."""
        hasher = hashlib.sha256()
        try:
            with open(filepath, 'rb') as f:
                while chunk := f.read(chunk_size):
                    hasher.update(chunk)
            return hasher.hexdigest()
        except Exception as e:
            print(f"Error reading {filepath}: {e}")
            return None

    def scan_directory(self, root_dir):
        # Step 1: Collect all files and group by size (Optimization)
        # Files with different sizes mathematically cannot be identical duplicates.
        files_by_size = {}
        total_files = 0

        for dirpath, _, filenames in os.walk(root_dir):
            for filename in filenames:
                filepath = os.path.join(dirpath, filename)
                try:
                    # Ignore symlinks to prevent infinite loops
                    if not os.path.islink(filepath): 
                        size = os.path.getsize(filepath)
                        if size not in files_by_size:
                            files_by_size[size] = []
                        files_by_size[size].append(filepath)
                        total_files += 1
                except Exception:
                    continue

        # Step 2: Hash only files that share a size with another file
        potential_duplicates = {size: paths for size, paths in files_by_size.items() if len(paths) > 1}
        
        self.duplicates.clear()
        files_processed = 0
        total_to_hash = sum(len(paths) for paths in potential_duplicates.values())

        for size, paths in potential_duplicates.items():
            for filepath in paths:
                file_hash = self.get_file_hash(filepath)
                if file_hash:
                    if file_hash not in self.duplicates:
                        self.duplicates[file_hash] = []
                    self.duplicates[file_hash].append(filepath)
                
                # Update progress
                files_processed += 1
                if total_to_hash > 0:
                    progress_pct = (files_processed / total_to_hash) * 100
                    self.root.after(0, self.update_progress, progress_pct)

        # Filter out unique hashes
        self.duplicates = {h: paths for h, paths in self.duplicates.items() if len(paths) > 1}
        
        # Step 3: Update UI
        self.root.after(0, self.populate_tree)

    def update_progress(self, value):
        self.progress["value"] = value

    def populate_tree(self):
        self.progress["value"] = 100
        self.is_scanning = False
        
        if not self.duplicates:
            self.lbl_status.config(text="Scan complete. No duplicates found.", fg="green")
            return

        dup_count = sum(len(paths) - 1 for paths in self.duplicates.values())
        self.lbl_status.config(text=f"Found {dup_count} duplicate files.", fg="red")
        self.btn_delete.config(state=tk.NORMAL)

        # Insert data into Treeview
        for hash_val, paths in self.duplicates.items():
            # Create a parent row for the Hash group
            parent = self.tree.insert("", "end", text=f"Group Hash: {hash_val[:12]}...", open=True)
            
            for path in paths:
                filename = os.path.basename(path)
                size_kb = round(os.path.getsize(path) / 1024, 2)
                # getmtime is generally safer cross-platform for finding file age
                timestamp = os.path.getmtime(path)
                date_str = datetime.fromtimestamp(timestamp).strftime('%Y-%m-%d %H:%M:%S')
                
                self.tree.insert(parent, "end", text=filename, values=(size_kb, date_str, path))

    def delete_selected(self):
        selected_items = self.tree.selection()
        if not selected_items:
            messagebox.showwarning("No Selection", "Please select files to delete from the list.")
            return

        files_to_delete = []
        for item in selected_items:
            item_data = self.tree.item(item)
            # Ensure we are selecting a file, not a parent hash group
            if item_data['values']: 
                filepath = item_data['values'][2]
                files_to_delete.append((item, filepath))

        if not files_to_delete:
            return

        confirm = messagebox.askyesno("Confirm Deletion", f"Are you sure you want to permanently delete {len(files_to_delete)} file(s)?\nThis action cannot be undone.")
        
        if confirm:
            deleted_count = 0
            for item, filepath in files_to_delete:
                try:
                    os.remove(filepath)
                    self.tree.delete(item)
                    deleted_count += 1
                except Exception as e:
                    messagebox.showerror("Error", f"Could not delete {filepath}\n{str(e)}")
            
            messagebox.showinfo("Success", f"Successfully deleted {deleted_count} file(s).")

if __name__ == "__main__":
    root = tk.Tk()
    app = DuplicateFinderApp(root)
    root.mainloop()