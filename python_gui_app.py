#!/usr/bin/env python3
"""
AI Context Generator GUI
A modern tkinter GUI for the AI Context Generator and Project Tree Generator tools.
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
import os
import sys
from pathlib import Path
import subprocess
import tempfile

# Try to import the existing modules
try:
    from ai_context_generator import main as ai_context_main, collect_files, export_for_ai, parse_gitignore
    from project_tree_generator import main as tree_main, generate_tree, parse_gitignore as tree_parse_gitignore
    MODULES_AVAILABLE = True
except ImportError:
    MODULES_AVAILABLE = False


class ModernStyle:
    """Modern styling for tkinter widgets"""
    
    @staticmethod
    def configure_styles():
        style = ttk.Style()
        
        # Configure modern button style
        style.configure("Modern.TButton",
                       padding=(20, 10),
                       font=('Segoe UI', 10, 'bold'))
        
        # Configure header style
        style.configure("Header.TLabel",
                       font=('Segoe UI', 16, 'bold'),
                       foreground='#2563eb')
        
        # Configure subheader style
        style.configure("Subheader.TLabel",
                       font=('Segoe UI', 12, 'bold'),
                       foreground='#475569')
        
        # Configure info style
        style.configure("Info.TLabel",
                       font=('Segoe UI', 9),
                       foreground='#64748b')


class AIContextGeneratorGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("AI Context & Tree Generator")
        self.root.geometry("1000x800")
        self.root.minsize(800, 600)
        
        # Configure modern styling
        ModernStyle.configure_styles()
        
        # Variables
        self.selected_folder = tk.StringVar()
        self.context_output_file = tk.StringVar(value="ai_context.txt")
        self.tree_output_file = tk.StringVar(value="project_tree.md")
        self.max_file_size = tk.StringVar(value="10485760")  # 10MB default
        self.ignore_file_size = tk.BooleanVar(value=False)
        self.skip_folders = tk.StringVar(value="node_modules,dist,build,.next,.nuxt,__pycache__,.pytest_cache,venv,env,.venv")
        self.extra_ignore = tk.StringVar()
        self.folder_only = tk.StringVar()
        self.max_depth = tk.StringVar()
        self.include_hidden = tk.BooleanVar(value=False)
        self.include_tree = tk.BooleanVar(value=True)
        self.show_sizes = tk.BooleanVar(value=False)
        self.no_gitignore = tk.BooleanVar(value=False)
        self.show_advanced = tk.BooleanVar(value=False)
        
        self.setup_ui()
        
    def setup_ui(self):
        # Create main canvas and scrollbar for scrollable interface
        self.canvas = tk.Canvas(self.root, highlightthickness=0)
        scrollbar = ttk.Scrollbar(self.root, orient="vertical", command=self.canvas.yview)
        
        # Create a container for centering
        self.canvas_container = ttk.Frame(self.canvas)
        self.scrollable_frame = ttk.Frame(self.canvas_container)
        
        # Configure scrolling
        def configure_scroll_region(event=None):
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
            # Auto-center the content horizontally
            self.center_content()
        
        self.canvas_container.bind("<Configure>", configure_scroll_region)
        
        self.canvas_window = self.canvas.create_window((0, 0), window=self.canvas_container, anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        
        # Grid the canvas and scrollbar
        self.canvas.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        
        # Configure grid weights for proper resizing
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        
        # Main container with padding (now inside scrollable frame)
        main_frame = ttk.Frame(self.scrollable_frame, padding="20")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        main_frame.columnconfigure(0, weight=1)
        
        # Configure centering container
        self.canvas_container.columnconfigure(0, weight=1)
        self.canvas_container.rowconfigure(0, weight=1)
        
        # Bind canvas resize event for centering
        self.canvas.bind('<Configure>', self.on_canvas_configure)
        
        # Bind mousewheel to canvas for smooth scrolling
        self.bind_mousewheel()
        
        # Header
        self.create_header(main_frame)
        
        # Folder selection
        self.create_folder_selection(main_frame)
        
        # Notebook for tabs
        self.create_tabs(main_frame)
        
        # Output section
        self.create_output_section(main_frame)
        
        # Status bar (fixed at bottom, not scrollable)
        self.create_status_bar_fixed()
    
    def on_canvas_configure(self, event):
        """Handle canvas resize events for proper centering"""
        # Update the canvas window width to match canvas width
        canvas_width = event.width
        self.canvas.itemconfig(self.canvas_window, width=canvas_width)
        
        # Center the content
        self.center_content()
    
    def center_content(self):
        """Center the content horizontally when window is wider than content"""
        self.root.update_idletasks()  # Ensure all widgets are rendered
        
        try:
            # Get canvas and content dimensions
            canvas_width = self.canvas.winfo_width()
            content_width = self.scrollable_frame.winfo_reqwidth()
            
            # Set maximum width for the content (prevents it from being too wide)
            max_content_width = min(1200, canvas_width - 40)  # 40px for padding
            
            if content_width > max_content_width:
                content_width = max_content_width
            
            # Center the content if canvas is wider than content
            if canvas_width > content_width:
                x_offset = (canvas_width - content_width) // 2
                self.scrollable_frame.grid(row=0, column=0, padx=(x_offset, x_offset))
            else:
                self.scrollable_frame.grid(row=0, column=0, padx=0)
                
        except tk.TclError:
            # Handle case where widgets aren't ready yet
            pass
    
    def bind_mousewheel(self):
        """Bind mousewheel events for smooth scrolling"""
        def _on_mousewheel(event):
            # Only scroll if content is larger than canvas
            if self.canvas.bbox("all")[3] > self.canvas.winfo_height():
                self.canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        
        def _bind_to_mousewheel(event):
            self.canvas.bind_all("<MouseWheel>", _on_mousewheel)
        
        def _unbind_from_mousewheel(event):
            self.canvas.unbind_all("<MouseWheel>")
        
        # Bind mousewheel when mouse enters canvas
        self.canvas.bind('<Enter>', _bind_to_mousewheel)
        self.canvas.bind('<Leave>', _unbind_from_mousewheel)
        
        # Also bind to the scrollable frame and container
        def bind_recursive(widget):
            widget.bind('<Enter>', _bind_to_mousewheel)
            widget.bind('<Leave>', _unbind_from_mousewheel)
            for child in widget.winfo_children():
                bind_recursive(child)
        
        self.root.after(100, lambda: bind_recursive(self.canvas_container))
        
    def create_header(self, parent):
        header_frame = ttk.Frame(parent)
        header_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 20))
        header_frame.columnconfigure(0, weight=1)
        
        title = ttk.Label(header_frame, text="AI Context & Tree Generator", style="Header.TLabel")
        title.grid(row=0, column=0)
        
        subtitle = ttk.Label(header_frame, 
                           text="Export your project for AI analysis and create beautiful directory trees",
                           style="Info.TLabel")
        subtitle.grid(row=1, column=0, pady=(5, 0))
        
    def create_folder_selection(self, parent):
        folder_frame = ttk.LabelFrame(parent, text="📁 Project Folder", padding="15")
        folder_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(0, 20))
        folder_frame.columnconfigure(1, weight=1)
        
        ttk.Label(folder_frame, text="Path:").grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        
        folder_entry = ttk.Entry(folder_frame, textvariable=self.selected_folder, font=('Segoe UI', 10))
        folder_entry.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(0, 10))
        
        browse_btn = ttk.Button(folder_frame, text="Browse", command=self.browse_folder)
        browse_btn.grid(row=0, column=2)
        
    def create_tabs(self, parent):
        # Notebook for tabs
        self.notebook = ttk.Notebook(parent)
        self.notebook.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=(0, 20))
        
        # AI Context tab
        self.context_frame = ttk.Frame(self.notebook, padding="20")
        self.context_frame.columnconfigure(0, weight=1)
        self.notebook.add(self.context_frame, text="🤖 AI Context Generator")
        self.create_context_tab()
        
        # Tree Generator tab
        self.tree_frame = ttk.Frame(self.notebook, padding="20")
        self.tree_frame.columnconfigure(0, weight=1)
        self.notebook.add(self.tree_frame, text="🌳 Project Tree Generator")
        self.create_tree_tab()
        
    def create_context_tab(self):
        # Basic options
        basic_frame = ttk.LabelFrame(self.context_frame, text="Basic Options", padding="15")
        basic_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 15))
        basic_frame.columnconfigure(1, weight=1)
        
        # Output file
        ttk.Label(basic_frame, text="Output File:").grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        ttk.Entry(basic_frame, textvariable=self.context_output_file).grid(row=0, column=1, sticky=(tk.W, tk.E), pady=2)
        
        # Max file size with ignore option
        size_frame = ttk.Frame(basic_frame)
        size_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=2)
        size_frame.columnconfigure(1, weight=1)
        
        ttk.Label(size_frame, text="Max File Size:").grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        
        size_entry_frame = ttk.Frame(size_frame)
        size_entry_frame.grid(row=0, column=1, sticky=(tk.W, tk.E))
        size_entry_frame.columnconfigure(0, weight=1)
        
        self.size_entry = ttk.Entry(size_entry_frame, textvariable=self.max_file_size, width=15)
        self.size_entry.grid(row=0, column=0, sticky=(tk.W, tk.E), padx=(0, 10))
        
        size_preset_frame = ttk.Frame(size_entry_frame)
        size_preset_frame.grid(row=0, column=1, padx=(5, 10))
        
        ttk.Button(size_preset_frame, text="1MB", width=6, 
                  command=lambda: self.set_file_size("1048576")).grid(row=0, column=0, padx=1)
        ttk.Button(size_preset_frame, text="5MB", width=6,
                  command=lambda: self.set_file_size("5242880")).grid(row=0, column=1, padx=1)
        ttk.Button(size_preset_frame, text="10MB", width=6,
                  command=lambda: self.set_file_size("10485760")).grid(row=0, column=2, padx=1)
        
        self.ignore_size_cb = ttk.Checkbutton(size_entry_frame, text="No limit", 
                                            variable=self.ignore_file_size,
                                            command=self.toggle_file_size_limit)
        self.ignore_size_cb.grid(row=0, column=2, padx=(10, 0))
        
        # Checkboxes
        checkbox_frame = ttk.Frame(basic_frame)
        checkbox_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(10, 0))
        
        ttk.Checkbutton(checkbox_frame, text="Include project tree", variable=self.include_tree).grid(row=0, column=0, sticky=tk.W)
        ttk.Checkbutton(checkbox_frame, text="Include hidden files", variable=self.include_hidden).grid(row=0, column=1, sticky=tk.W, padx=(20, 0))
        
        # Advanced options toggle
        self.create_advanced_toggle(self.context_frame, 1)
        
        # Advanced options frame
        self.context_advanced_frame = ttk.LabelFrame(self.context_frame, text="Advanced Options", padding="15")
        self.create_advanced_options(self.context_advanced_frame, "context")
        
        # Action buttons
        self.create_action_buttons(self.context_frame, "context", 3)
        
    def create_tree_tab(self):
        # Basic options
        basic_frame = ttk.LabelFrame(self.tree_frame, text="Basic Options", padding="15")
        basic_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 15))
        basic_frame.columnconfigure(1, weight=1)
        
        # Output file
        ttk.Label(basic_frame, text="Output File:").grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        ttk.Entry(basic_frame, textvariable=self.tree_output_file).grid(row=0, column=1, sticky=(tk.W, tk.E), pady=2)
        
        # Max depth
        ttk.Label(basic_frame, text="Max Depth (optional):").grid(row=1, column=0, sticky=tk.W, padx=(0, 10))
        ttk.Entry(basic_frame, textvariable=self.max_depth).grid(row=1, column=1, sticky=(tk.W, tk.E), pady=2)
        
        # Checkboxes
        checkbox_frame = ttk.Frame(basic_frame)
        checkbox_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(10, 0))
        
        ttk.Checkbutton(checkbox_frame, text="Show file sizes", variable=self.show_sizes).grid(row=0, column=0, sticky=tk.W)
        ttk.Checkbutton(checkbox_frame, text="Ignore .gitignore", variable=self.no_gitignore).grid(row=0, column=1, sticky=tk.W, padx=(20, 0))
        
        # Advanced options toggle
        self.create_advanced_toggle(self.tree_frame, 1)
        
        # Advanced options frame
        self.tree_advanced_frame = ttk.LabelFrame(self.tree_frame, text="Advanced Options", padding="15")
        self.create_tree_advanced_options(self.tree_advanced_frame)
        
        # Action buttons
        self.create_action_buttons(self.tree_frame, "tree", 3)
        
    def create_advanced_toggle(self, parent, row):
        toggle_frame = ttk.Frame(parent)
        toggle_frame.grid(row=row, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        toggle_btn = ttk.Checkbutton(toggle_frame, text="Show Advanced Options", 
                                   variable=self.show_advanced, 
                                   command=self.toggle_advanced_options)
        toggle_btn.grid(row=0, column=0, sticky=tk.W)
        
    def create_advanced_options(self, parent, tab_type):
        parent.columnconfigure(1, weight=1)
        
        # Presets
        preset_frame = ttk.Frame(parent)
        preset_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 15))
        
        ttk.Label(preset_frame, text="Quick Presets:", style="Subheader.TLabel").grid(row=0, column=0, sticky=tk.W, pady=(0, 5))
        
        presets_btn_frame = ttk.Frame(preset_frame)
        presets_btn_frame.grid(row=1, column=0, sticky=(tk.W, tk.E))
        
        presets = [
            ("🌐 Web Dev", self.apply_web_preset),
            ("🐍 Python", self.apply_python_preset),
            ("⚛️ React", self.apply_react_preset),
            ("🎸 Django", self.apply_django_preset)
        ]
        
        for i, (name, command) in enumerate(presets):
            btn = ttk.Button(presets_btn_frame, text=name, command=command, width=12)
            btn.grid(row=0, column=i, padx=(0, 10), pady=2)
        
        # Skip folders with visible update
        ttk.Label(parent, text="Skip Folders:").grid(row=1, column=0, sticky=(tk.W, tk.N), padx=(0, 10), pady=(5, 0))
        self.skip_text = tk.Text(parent, height=3, width=50, wrap=tk.WORD, font=('Segoe UI', 9))
        self.skip_text.grid(row=1, column=1, sticky=(tk.W, tk.E), pady=2)
        self.skip_text.insert('1.0', self.skip_folders.get())
        
        def update_skip_folders(event):
            self.skip_folders.set(self.skip_text.get('1.0', tk.END).strip())
        
        self.skip_text.bind('<KeyRelease>', update_skip_folders)
        
        # Extra ignore
        ttk.Label(parent, text="Extra Ignore:").grid(row=2, column=0, sticky=tk.W, padx=(0, 10), pady=(5, 0))
        ttk.Entry(parent, textvariable=self.extra_ignore).grid(row=2, column=1, sticky=(tk.W, tk.E), pady=2)
        
    def create_tree_advanced_options(self, parent):
        self.create_advanced_options(parent, "tree")
        
        # Folder-only pattern (specific to tree generator)
        ttk.Label(parent, text="Folder-Only Pattern:").grid(row=3, column=0, sticky=tk.W, padx=(0, 10), pady=(5, 0))
        self.folder_only_entry = ttk.Entry(parent, textvariable=self.folder_only)
        self.folder_only_entry.grid(row=3, column=1, sticky=(tk.W, tk.E), pady=2)
        
        info_label = ttk.Label(parent, text="Show folder names but not their contents", style="Info.TLabel")
        info_label.grid(row=4, column=1, sticky=tk.W, pady=(2, 0))
        
    def create_action_buttons(self, parent, tab_type, row):
        btn_frame = ttk.Frame(parent)
        btn_frame.grid(row=row, column=0, sticky=(tk.W, tk.E), pady=(20, 0))
        btn_frame.columnconfigure(0, weight=1)
        
        if tab_type == "context":
            generate_btn = ttk.Button(btn_frame, text="🚀 Generate AI Context", 
                                    command=self.generate_context, style="Modern.TButton")
            color = "#2563eb"
        else:
            generate_btn = ttk.Button(btn_frame, text="🌳 Generate Project Tree", 
                                    command=self.generate_tree, style="Modern.TButton")
            color = "#7c3aed"
            
        generate_btn.grid(row=0, column=0, pady=10)
        
    def create_output_section(self, parent):
        output_frame = ttk.LabelFrame(parent, text="📄 Output", padding="15")
        output_frame.grid(row=3, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        output_frame.columnconfigure(0, weight=1)
        
        # Output controls
        controls_frame = ttk.Frame(output_frame)
        controls_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        controls_frame.columnconfigure(1, weight=1)
        
        ttk.Button(controls_frame, text="Clear", command=self.clear_output).grid(row=0, column=0)
        ttk.Button(controls_frame, text="Copy", command=self.copy_output).grid(row=0, column=1, padx=(10, 0))
        ttk.Button(controls_frame, text="Save", command=self.save_output).grid(row=0, column=2, padx=(10, 0))
        
        # Output text area - fixed height for scrollable interface
        self.output_text = scrolledtext.ScrolledText(output_frame, height=12, wrap=tk.WORD, 
                                                   font=('Consolas', 9), bg='#f8fafc', fg='#1e293b')
        self.output_text.grid(row=1, column=0, sticky=(tk.W, tk.E))
    
    def create_status_bar_fixed(self):
        """Create status bar fixed at the bottom of the window (not scrollable)"""
        # Create status bar frame outside the scrollable area
        status_frame = ttk.Frame(self.root)
        status_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E))
        
        self.status_var = tk.StringVar(value="Ready")
        status_bar = ttk.Label(status_frame, textvariable=self.status_var, style="Info.TLabel", 
                              relief=tk.SUNKEN, padding="5")
        status_bar.grid(row=0, column=0, sticky=(tk.W, tk.E))
        status_frame.columnconfigure(0, weight=1)
        
    def create_status_bar(self, parent):
        # This method is kept for compatibility but status bar is now fixed
        pass
        
    def toggle_advanced_options(self):
        current_tab = self.notebook.index(self.notebook.select())
        
        if current_tab == 0:  # Context tab
            if self.show_advanced.get():
                self.context_advanced_frame.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=(0, 15))
                self.context_advanced_frame.columnconfigure(1, weight=1)
            else:
                self.context_advanced_frame.grid_remove()
        else:  # Tree tab
            if self.show_advanced.get():
                self.tree_advanced_frame.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=(0, 15))
                self.tree_advanced_frame.columnconfigure(1, weight=1)
            else:
                self.tree_advanced_frame.grid_remove()
    
    def set_file_size(self, size_bytes):
        """Set file size and enable the entry field"""
        self.ignore_file_size.set(False)
        self.max_file_size.set(size_bytes)
        self.size_entry.config(state='normal')
        
        # Provide visual feedback
        size_mb = int(size_bytes) / (1024 * 1024)
        self.log_output(f"📏 File size limit set to: {size_mb:.0f}MB ({size_bytes} bytes)")
        self.status_var.set(f"File size limit: {size_mb:.0f}MB")
        self.root.after(3000, lambda: self.status_var.set("Ready"))
    
    def toggle_file_size_limit(self):
        """Toggle file size limit on/off"""
        if self.ignore_file_size.get():
            self.size_entry.config(state='disabled')
            self.log_output("📏 File size limit disabled - will include all text files")
        else:
            self.size_entry.config(state='normal')
            size_mb = int(self.max_file_size.get()) / (1024 * 1024)
            self.log_output(f"📏 File size limit: {size_mb:.1f}MB")
    
    def browse_folder(self):
        folder = filedialog.askdirectory(title="Select Project Folder")
        if folder:
            self.selected_folder.set(folder)
            self.log_output(f"📁 Selected folder: {folder}")
    
    def apply_web_preset(self):
        skip_value = "node_modules,dist,build,.next,.nuxt,static,media,uploads"
        folder_only_value = "node_modules,static,media"
        
        self.skip_folders.set(skip_value)
        self.folder_only.set(folder_only_value)
        
        # Update the visible text widgets
        self.skip_text.delete('1.0', tk.END)
        self.skip_text.insert('1.0', skip_value)
        
        if hasattr(self, 'folder_only_entry'):
            self.folder_only_entry.delete(0, tk.END)
            self.folder_only_entry.insert(0, folder_only_value)
        
        self.log_output("🌐 Applied Web Development preset")
        self.log_output("   Skip: node_modules, dist, build, .next, .nuxt, static, media, uploads")
        self.log_output("   Folder-only: node_modules, static, media")
        self.status_var.set("Web Development preset applied")
        self.root.after(3000, lambda: self.status_var.set("Ready"))
    
    def apply_python_preset(self):
        skip_value = "__pycache__,.pytest_cache,venv,env,.venv,dist,build"
        folder_only_value = "venv,.pytest_cache"
        
        self.skip_folders.set(skip_value)
        self.folder_only.set(folder_only_value)
        
        # Update the visible text widgets
        self.skip_text.delete('1.0', tk.END)
        self.skip_text.insert('1.0', skip_value)
        
        if hasattr(self, 'folder_only_entry'):
            self.folder_only_entry.delete(0, tk.END)
            self.folder_only_entry.insert(0, folder_only_value)
        
        self.log_output("🐍 Applied Python preset")
        self.log_output("   Skip: __pycache__, .pytest_cache, venv, env, .venv, dist, build")
        self.log_output("   Folder-only: venv, .pytest_cache")
        self.status_var.set("Python preset applied")
        self.root.after(3000, lambda: self.status_var.set("Ready"))
    
    def apply_react_preset(self):
        skip_value = "node_modules,dist,build,.next,coverage"
        folder_only_value = "node_modules,.next"
        
        self.skip_folders.set(skip_value)
        self.folder_only.set(folder_only_value)
        
        # Update the visible text widgets
        self.skip_text.delete('1.0', tk.END)
        self.skip_text.insert('1.0', skip_value)
        
        if hasattr(self, 'folder_only_entry'):
            self.folder_only_entry.delete(0, tk.END)
            self.folder_only_entry.insert(0, folder_only_value)
        
        self.log_output("⚛️ Applied React/Next.js preset")
        self.log_output("   Skip: node_modules, dist, build, .next, coverage")
        self.log_output("   Folder-only: node_modules, .next")
        self.status_var.set("React/Next.js preset applied")
        self.root.after(3000, lambda: self.status_var.set("Ready"))
    
    def apply_django_preset(self):
        skip_value = "__pycache__,venv,env,.venv,static,media,migrations"
        folder_only_value = "static,media,migrations"
        
        self.skip_folders.set(skip_value)
        self.folder_only.set(folder_only_value)
        
        # Update the visible text widgets
        self.skip_text.delete('1.0', tk.END)
        self.skip_text.insert('1.0', skip_value)
        
        if hasattr(self, 'folder_only_entry'):
            self.folder_only_entry.delete(0, tk.END)
            self.folder_only_entry.insert(0, folder_only_value)
        
        self.log_output("🎸 Applied Django/Flask preset")
        self.log_output("   Skip: __pycache__, venv, env, .venv, static, media, migrations")
        self.log_output("   Folder-only: static, media, migrations")
        self.status_var.set("Django/Flask preset applied")
        self.root.after(3000, lambda: self.status_var.set("Ready"))
    
    def log_output(self, message):
        self.output_text.insert(tk.END, message + "\n")
        self.output_text.see(tk.END)
        self.root.update_idletasks()
    
    def clear_output(self):
        self.output_text.delete(1.0, tk.END)
    
    def copy_output(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.output_text.get(1.0, tk.END))
        self.status_var.set("Output copied to clipboard")
        self.root.after(3000, lambda: self.status_var.set("Ready"))
    
    def save_output(self):
        filename = filedialog.asksaveasfilename(
            title="Save Output",
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        if filename:
            try:
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write(self.output_text.get(1.0, tk.END))
                self.status_var.set(f"Output saved to {filename}")
                self.root.after(3000, lambda: self.status_var.set("Ready"))
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save file: {e}")
    
    def validate_inputs(self):
        if not self.selected_folder.get():
            messagebox.showerror("Error", "Please select a project folder first.")
            return False
        
        if not os.path.exists(self.selected_folder.get()):
            messagebox.showerror("Error", "Selected folder does not exist.")
            return False
        
        return True
    
    def generate_context(self):
        if not self.validate_inputs():
            return
        
        def run_generation():
            try:
                self.status_var.set("Generating AI context...")
                self.log_output("🔄 Starting AI context generation...")
                
                if MODULES_AVAILABLE:
                    # Use integrated modules
                    self.generate_context_integrated()
                else:
                    # Use subprocess to call scripts
                    self.generate_context_subprocess()
                    
            except Exception as e:
                self.log_output(f"❌ Error: {e}")
                self.status_var.set("Error occurred")
            finally:
                self.status_var.set("Ready")
        
        # Run in separate thread to prevent UI freezing
        threading.Thread(target=run_generation, daemon=True).start()
    
    def generate_context_integrated(self):
        """Generate context using integrated modules"""
        try:
            project_path = Path(self.selected_folder.get())
            output_file = self.context_output_file.get()
            
            # Setup parameters
            ignore_patterns = {
                '__pycache__', '.vscode', '.idea', '.git',
                '.DS_Store', 'venv', 'env', '.venv', 'dist', 'build',
                '.pytest_cache', '.coverage', '*.pyc', '*.pyo', '*.pyd',
                'Thumbs.db', 'node_modules', '.next', '.nuxt',
                '*.log', '*.tmp', '*.temp', '*.cache'
            }
            
            if not self.include_hidden.get():
                ignore_patterns.add('.*')
            
            if self.extra_ignore.get():
                ignore_patterns.update(pattern.strip() for pattern in self.extra_ignore.get().split(','))
            
            skip_folders = []
            if self.skip_folders.get():
                skip_folders = [pattern.strip() for pattern in self.skip_folders.get().split(',')]
            
            # Parse gitignore
            gitignore_patterns = parse_gitignore(project_path / '.gitignore')
            
            # Collect files
            self.log_output("📂 Scanning project files...")
            
            max_size = None
            if not self.ignore_file_size.get() and self.max_file_size.get():
                max_size = int(self.max_file_size.get())
                size_mb = max_size / (1024 * 1024)
                self.log_output(f"📏 File size limit: {size_mb:.1f}MB")
            else:
                self.log_output("📏 No file size limit - including all text files")
            
            files = collect_files(
                project_path,
                ignore_patterns,
                gitignore_patterns,
                project_path,
                max_size,
                skip_folders
            )
            
            if not files:
                self.log_output("⚠️ No files found to export. Check your ignore patterns.")
                return
            
            self.log_output(f"📊 Found {len(files)} text files for AI context")
            
            # Export files
            self.log_output("💾 Generating context file...")
            export_for_ai(files, output_file, include_tree=self.include_tree.get())
            
            # Calculate statistics
            total_size = sum(f['path'].stat().st_size for f in files if f['path'].exists())
            extensions = {}
            for f in files:
                ext = f['path'].suffix.lower() or '[no extension]'
                extensions[ext] = extensions.get(ext, 0) + 1
            
            # Display results
            self.log_output(f"\n✅ AI Context generated successfully!")
            self.log_output(f"📄 Output file: {output_file}")
            self.log_output(f"📊 Total files: {len(files)}")
            self.log_output(f"💾 Total size: {total_size / (1024*1024):.1f} MB")
            self.log_output(f"📁 File types: {dict(sorted(extensions.items(), key=lambda x: x[1], reverse=True))}")
            self.log_output("\n🤖 Ready to feed to your favorite AI tool!")
            
        except Exception as e:
            raise Exception(f"Context generation failed: {e}")
    
    def generate_context_subprocess(self):
        """Generate context using subprocess calls"""
        try:
            cmd = [
                sys.executable, "ai_context_generator.py",
                self.selected_folder.get(),
                "-o", self.context_output_file.get()
            ]
            
            # Add max-size only if not ignored
            if not self.ignore_file_size.get() and self.max_file_size.get():
                cmd.extend(["--max-size", self.max_file_size.get()])
            
            if not self.include_tree.get():
                cmd.append("--no-tree")
            if self.include_hidden.get():
                cmd.append("--include-hidden")
            if self.skip_folders.get():
                cmd.extend(["--skip-folders", self.skip_folders.get()])
            if self.extra_ignore.get():
                cmd.extend(["--extra-ignore", self.extra_ignore.get()])
            
            result = subprocess.run(cmd, capture_output=True, text=True, cwd=os.getcwd())
            
            if result.returncode == 0:
                self.log_output("✅ AI Context generated successfully!")
                self.log_output(result.stdout)
            else:
                self.log_output(f"❌ Error: {result.stderr}")
                
        except FileNotFoundError:
            self.log_output("❌ Error: ai_context_generator.py not found in current directory")
        except Exception as e:
            raise Exception(f"Subprocess generation failed: {e}")
    
    def generate_tree(self):
        if not self.validate_inputs():
            return
        
        def run_generation():
            try:
                self.status_var.set("Generating project tree...")
                self.log_output("🔄 Starting project tree generation...")
                
                if MODULES_AVAILABLE:
                    self.generate_tree_integrated()
                else:
                    self.generate_tree_subprocess()
                    
            except Exception as e:
                self.log_output(f"❌ Error: {e}")
                self.status_var.set("Error occurred")
            finally:
                self.status_var.set("Ready")
        
        threading.Thread(target=run_generation, daemon=True).start()
    
    def generate_tree_integrated(self):
        """Generate tree using integrated modules"""
        try:
            project_path = Path(self.selected_folder.get())
            output_file = self.tree_output_file.get()
            
            # Setup parameters
            ignore_patterns = {
                '__pycache__', '.vscode', '.idea', 
                '.env', '.DS_Store', 'venv', 'env', '.venv', 'dist', 'build',
                '.pytest_cache', '.coverage', '*.pyc', '*.pyo', '*.pyd',
                'Thumbs.db'
            }
            
            ignore_patterns.add('.git')
            
            if not self.include_hidden.get():
                ignore_patterns.add('.*')
            
            if self.extra_ignore.get():
                ignore_patterns.update(pattern.strip() for pattern in self.extra_ignore.get().split(','))
            
            folder_only_patterns = []
            if self.folder_only.get():
                folder_only_patterns = [pattern.strip() for pattern in self.folder_only.get().split(',')]
            
            # Parse gitignore
            gitignore_patterns = []
            if not self.no_gitignore.get():
                gitignore_patterns = tree_parse_gitignore(project_path / '.gitignore')
            
            # Generate tree
            self.log_output("🌳 Building directory tree...")
            
            max_depth = None
            if self.max_depth.get():
                max_depth = int(self.max_depth.get())
            
            tree_lines = [f"# {project_path.name}/", ""]
            tree_lines.extend(generate_tree(
                project_path,
                ignore_patterns=ignore_patterns,
                gitignore_patterns=gitignore_patterns,
                base_path=project_path,
                show_size=self.show_sizes.get(),
                max_depth=max_depth,
                folder_only_patterns=folder_only_patterns
            ))
            
            # Save to file
            output_content = "\n".join(tree_lines)
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(output_content)
            
            # Count stats
            dirs = len([line for line in tree_lines if line.strip().endswith('/')])
            files = len([line for line in tree_lines if line.strip() and not line.strip().endswith('/') and '├──' in line or '└──' in line])
            
            self.log_output(f"\n✅ Project tree generated successfully!")
            self.log_output(f"📄 Output file: {output_file}")
            self.log_output(f"📁 Directories: {dirs}")
            self.log_output(f"📄 Files shown: {files}")
            self.log_output(f"📊 File sizes: {'included' if self.show_sizes.get() else 'excluded'}")
            self.log_output("\n📋 Perfect for documentation and README files!")
            
        except Exception as e:
            raise Exception(f"Tree generation failed: {e}")
    
    def generate_tree_subprocess(self):
        """Generate tree using subprocess calls"""
        try:
            cmd = [
                sys.executable, "project_tree_generator.py",
                self.selected_folder.get(),
                "-o", self.tree_output_file.get()
            ]
            
            if self.show_sizes.get():
                cmd.append("--size")
            if self.max_depth.get():
                cmd.extend(["--depth", self.max_depth.get()])
            if self.extra_ignore.get():
                cmd.extend(["--ignore", self.extra_ignore.get()])
            if self.include_hidden.get():
                cmd.append("--include-hidden")
            if self.no_gitignore.get():
                cmd.append("--no-gitignore")
            if self.folder_only.get():
                cmd.extend(["--folder-only", self.folder_only.get()])
            
            result = subprocess.run(cmd, capture_output=True, text=True, cwd=os.getcwd())
            
            if result.returncode == 0:
                self.log_output("✅ Project tree generated successfully!")
                self.log_output(result.stdout)
            else:
                self.log_output(f"❌ Error: {result.stderr}")
                
        except FileNotFoundError:
            self.log_output("❌ Error: project_tree_generator.py not found in current directory")
        except Exception as e:
            raise Exception(f"Subprocess generation failed: {e}")


def create_desktop_shortcut():
    """Create a desktop shortcut for the application (Windows)"""
    try:
        import winshell
        from win32com.client import Dispatch
        
        desktop = winshell.desktop()
        path = os.path.join(desktop, "AI Context Generator.lnk")
        target = sys.executable
        wDir = os.getcwd()
        icon = sys.executable
        
        shell = Dispatch('WScript.Shell')
        shortcut = shell.CreateShortCut(path)
        shortcut.Targetpath = target
        shortcut.Arguments = __file__
        shortcut.WorkingDirectory = wDir
        shortcut.IconLocation = icon
        shortcut.save()
        
        return True
    except ImportError:
        return False
    except Exception:
        return False


def main():
    # Check if modules are available
    if not MODULES_AVAILABLE:
        print("⚠️  Warning: Could not import ai_context_generator or project_tree_generator modules.")
        print("   The GUI will use subprocess calls instead.")
        print("   Make sure both Python files are in the same directory as this GUI script.\n")
    
    # Create and configure the main window
    root = tk.Tk()
    
    # Set window icon if available
    try:
        if sys.platform.startswith('win'):
            root.iconbitmap(default='python.ico')  # You can add a custom icon file
    except:
        pass
    
    # Create the application
    app = AIContextGeneratorGUI(root)
    
    # Add a menu bar
    menubar = tk.Menu(root)
    root.config(menu=menubar)
    
    # File menu
    file_menu = tk.Menu(menubar, tearoff=0)
    menubar.add_cascade(label="File", menu=file_menu)
    file_menu.add_command(label="Open Folder...", command=app.browse_folder, accelerator="Ctrl+O")
    file_menu.add_separator()
    file_menu.add_command(label="Clear Output", command=app.clear_output, accelerator="Ctrl+L")
    file_menu.add_command(label="Save Output...", command=app.save_output, accelerator="Ctrl+S")
    file_menu.add_separator()
    file_menu.add_command(label="Exit", command=root.quit, accelerator="Ctrl+Q")
    
    # Tools menu
    tools_menu = tk.Menu(menubar, tearoff=0)
    menubar.add_cascade(label="Tools", menu=tools_menu)
    tools_menu.add_command(label="Generate AI Context", command=app.generate_context, accelerator="F5")
    tools_menu.add_command(label="Generate Project Tree", command=app.generate_tree, accelerator="F6")
    
    # Help menu
    help_menu = tk.Menu(menubar, tearoff=0)
    menubar.add_cascade(label="Help", menu=help_menu)
    help_menu.add_command(label="About", command=lambda: show_about_dialog(root))
    
    # Keyboard shortcuts
    root.bind('<Control-o>', lambda e: app.browse_folder())
    root.bind('<Control-l>', lambda e: app.clear_output())
    root.bind('<Control-s>', lambda e: app.save_output())
    root.bind('<Control-q>', lambda e: root.quit())
    root.bind('<F5>', lambda e: app.generate_context())
    root.bind('<F6>', lambda e: app.generate_tree())
    
    # Center window on screen
    root.update_idletasks()
    width = root.winfo_width()
    height = root.winfo_height()
    x = (root.winfo_screenwidth() // 2) - (width // 2)
    y = (root.winfo_screenheight() // 2) - (height // 2)
    root.geometry(f'{width}x{height}+{x}+{y}')
    
    # Welcome message
    app.log_output("🎉 Welcome to AI Context & Tree Generator!")
    app.log_output("📁 Start by selecting a project folder to analyze.")
    if MODULES_AVAILABLE:
        app.log_output("✅ Integrated modules loaded successfully.")
    else:
        app.log_output("⚠️  Using subprocess mode - ensure Python scripts are in the same directory.")
    app.log_output("")
    
    # Start the GUI
    root.mainloop()


def show_about_dialog(parent):
    """Show about dialog"""
    about_text = """AI Context & Tree Generator GUI v1.0

A modern Python/tkinter interface for:
• AI Context Generator - Export projects for AI analysis
• Project Tree Generator - Create directory visualizations

Features:
✅ Modern, intuitive interface
✅ Integrated module support
✅ Subprocess fallback mode
✅ Quick preset configurations
✅ Real-time output display
✅ Advanced filtering options

Perfect for feeding your codebase to ChatGPT, Claude, 
or other AI tools for comprehensive analysis!

Built with Python & tkinter"""
    
    messagebox.showinfo("About", about_text)


def check_dependencies():
    """Check if all required dependencies are available"""
    missing = []
    
    try:
        import tkinter
    except ImportError:
        missing.append("tkinter")
    
    if missing:
        print("❌ Missing required dependencies:")
        for dep in missing:
            print(f"   - {dep}")
        print("\nPlease install missing dependencies and try again.")
        return False
    
    return True


if __name__ == "__main__":
    if not check_dependencies():
        sys.exit(1)
    
    # Try to create desktop shortcut on first run (Windows only)
    if sys.platform.startswith('win'):
        shortcut_created = create_desktop_shortcut()
        if shortcut_created:
            print("✅ Desktop shortcut created!")
    
    main()