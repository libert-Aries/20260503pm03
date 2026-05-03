#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
屏幕截图贴图小工具
功能：
- 自定义选区截图、全屏截图
- 截图后简易涂鸦：画线、文字、矩形框
- 置顶贴图使截图悬浮于所有窗口最上方
- 支持一键保存、复制到剪贴板
- 历史截图记录列表功能，可以直接复制历史截图记录中的截图文件
- 支持撤销功能
"""

import tkinter as tk
from tkinter import ttk, messagebox, colorchooser, simpledialog, filedialog
from PIL import Image, ImageTk, ImageDraw, ImageGrab, ImageFont
import io
import os
import win32clipboard
from datetime import datetime
import copy


class ScreenshotTool:
    def __init__(self, root):
        self.root = root
        self.root.title("屏幕截图贴图小工具")
        self.root.geometry("900x650")
        self.root.resizable(True, True)
        
        # 截图相关变量
        self.current_image = None
        self.display_scale = 1.0
        self.display_offset_x = 0
        self.display_offset_y = 0
        
        # 历史记录路径
        self.history_path = os.path.join(os.path.expanduser("~"), "screenshot_history")
        self.history_files = []
        
        # 涂鸦相关变量
        self.drawing_mode = None
        self.start_x = None
        self.start_y = None
        self.temp_item = None
        self.draw_color = "red"
        self.draw_width = 2
        self.font_size = 12
        
        # 涂鸦数据（所有坐标基于原始图片尺寸）
        self.draw_items = []
        self.undo_stack = []
        
        # 贴图窗口列表
        self.sticky_windows = []
        
        # 确保历史目录存在
        if not os.path.exists(self.history_path):
            os.makedirs(self.history_path)
        
        # 加载默认字体
        self._load_default_font()
        
        # 创建UI
        self.create_ui()
        self.load_history()
    
    def _load_default_font(self):
        try:
            font_paths = [
                "C:/Windows/Fonts/msyh.ttc",
                "C:/Windows/Fonts/arial.ttf",
                "/System/Library/Fonts/Helvetica.ttc",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
            ]
            
            self.default_font = None
            self.font_name = "Arial"
            
            for font_path in font_paths:
                if os.path.exists(font_path):
                    try:
                        self.default_font = ImageFont.truetype(font_path, self.font_size)
                        self.bold_font = ImageFont.truetype(font_path, self.font_size * 10 // 10)
                        if "msyh" in font_path:
                            self.font_name = "微软雅黑"
                        elif "arial" in font_path.lower():
                            self.font_name = "Arial"
                        else:
                            self.font_name = "Default"
                        break
                    except:
                        continue
            
            if self.default_font is None:
                self.default_font = ImageFont.load_default()
                self.bold_font = ImageFont.load_default()
                self.font_name = "Default"
        except:
            self.default_font = ImageFont.load_default()
            self.bold_font = ImageFont.load_default()
            self.font_name = "Default"
    
    def create_ui(self):
        menu_bar = tk.Menu(self.root)
        self.root.config(menu=menu_bar)
        
        file_menu = tk.Menu(menu_bar, tearoff=0)
        menu_bar.add_cascade(label="文件", menu=file_menu)
        file_menu.add_command(label="全屏截图", command=self.fullscreen_screenshot)
        file_menu.add_command(label="选区截图", command=self.area_screenshot)
        file_menu.add_separator()
        file_menu.add_command(label="保存当前截图", command=self.save_screenshot)
        file_menu.add_command(label="复制到剪贴板", command=self.copy_to_clipboard)
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self.root.quit)
        
        edit_menu = tk.Menu(menu_bar, tearoff=0)
        menu_bar.add_cascade(label="编辑", menu=edit_menu)
        edit_menu.add_command(label="撤销 (Ctrl+Z)", command=self.undo_action, accelerator="Ctrl+Z")
        edit_menu.add_separator()
        edit_menu.add_command(label="选择颜色", command=self.choose_color)
        edit_menu.add_separator()
        edit_menu.add_command(label="清除所有涂鸦", command=self.clear_drawing)
        
        self.root.bind("<Control-z>", lambda e: self.undo_action())
        
        toolbar = ttk.Frame(self.root)
        toolbar.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Button(toolbar, text="全屏截图", command=self.fullscreen_screenshot).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="选区截图", command=self.area_screenshot).pack(side=tk.LEFT, padx=2)
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, padx=5, fill=tk.Y)
        
        ttk.Button(toolbar, text="画线", command=lambda: self.set_drawing_mode("line")).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="矩形", command=lambda: self.set_drawing_mode("rectangle")).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="文字", command=lambda: self.set_drawing_mode("text")).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="撤销", command=self.undo_action).pack(side=tk.LEFT, padx=2)
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, padx=5, fill=tk.Y)
        
        ttk.Button(toolbar, text="选择颜色", command=self.choose_color).pack(side=tk.LEFT, padx=2)
        
        ttk.Label(toolbar, text="线宽:").pack(side=tk.LEFT, padx=2)
        self.width_var = tk.StringVar(value="2")
        width_combo = ttk.Combobox(toolbar, textvariable=self.width_var, values=["1", "2", "3", "4", "5", "8", "10"], width=3)
        width_combo.pack(side=tk.LEFT, padx=2)
        width_combo.bind("<<ComboboxSelected>>", lambda e: self.set_width())
        
        ttk.Label(toolbar, text="字号:").pack(side=tk.LEFT, padx=2)
        self.font_size_var = tk.StringVar(value="12")
        font_combo = ttk.Combobox(toolbar, textvariable=self.font_size_var, values=["8", "10", "12", "14", "16", "18", "20", "24", "28", "32", "36", "48"], width=3)
        font_combo.pack(side=tk.LEFT, padx=2)
        font_combo.bind("<<ComboboxSelected>>", lambda e: self.set_font_size())
        
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, padx=5, fill=tk.Y)
        ttk.Button(toolbar, text="保存", command=self.save_screenshot).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="复制", command=self.copy_to_clipboard).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="贴图", command=self.create_sticky_window).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="清除涂鸦", command=self.clear_drawing).pack(side=tk.LEFT, padx=2)
        
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        left_frame = ttk.LabelFrame(main_frame, text="截图显示区")
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))
        
        self.canvas = tk.Canvas(left_frame, bg="lightgray", scrollregion=(0, 0, 0, 0))
        self.canvas.pack(fill=tk.BOTH, expand=True)
        
        scrollbar_y = ttk.Scrollbar(left_frame, orient=tk.VERTICAL, command=self.canvas.yview)
        scrollbar_y.pack(side=tk.RIGHT, fill=tk.Y)
        scrollbar_x = ttk.Scrollbar(left_frame, orient=tk.HORIZONTAL, command=self.canvas.xview)
        scrollbar_x.pack(side=tk.BOTTOM, fill=tk.X)
        
        self.canvas.config(yscrollcommand=scrollbar_y.set, xscrollcommand=scrollbar_x.set)
        
        self.canvas.bind("<Button-1>", self.on_mouse_down)
        self.canvas.bind("<B1-Motion>", self.on_mouse_move)
        self.canvas.bind("<ButtonRelease-1>", self.on_mouse_up)
        
        self.canvas.bind("<Configure>", self.on_canvas_resize)
        
        right_frame = ttk.LabelFrame(main_frame, text="历史截图记录")
        right_frame.pack(side=tk.RIGHT, fill=tk.Y)
        
        list_frame = ttk.Frame(right_frame)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        columns = ("filename", "size", "date")
        self.history_tree = ttk.Treeview(list_frame, columns=columns, show="headings", selectmode="browse")
        self.history_tree.heading("filename", text="文件名")
        self.history_tree.heading("size", text="大小")
        self.history_tree.heading("date", text="日期")
        
        self.history_tree.column("filename", width=150)
        self.history_tree.column("size", width=60)
        self.history_tree.column("date", width=120)
        
        self.history_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        history_scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.history_tree.yview)
        history_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.history_tree.config(yscrollcommand=history_scrollbar.set)
        
        history_btn_frame = ttk.Frame(right_frame)
        history_btn_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Button(history_btn_frame, text="加载", command=self.load_selected_history).pack(side=tk.LEFT, padx=2)
        ttk.Button(history_btn_frame, text="复制", command=self.copy_selected_history).pack(side=tk.LEFT, padx=2)
        ttk.Button(history_btn_frame, text="删除", command=self.delete_selected_history).pack(side=tk.LEFT, padx=2)
        ttk.Button(history_btn_frame, text="刷新", command=self.load_history).pack(side=tk.LEFT, padx=2)
        
        self.history_tree.bind("<Double-1>", lambda e: self.load_selected_history())
        
        self.status_var = tk.StringVar(value="就绪")
        status_bar = ttk.Label(self.root, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W)
        status_bar.pack(side=tk.BOTTOM, fill=tk.X)
    
    def set_drawing_mode(self, mode):
        self.drawing_mode = mode
        modes = {"line": "画线模式", "rectangle": "矩形模式", "text": "文字模式", None: "选择模式"}
        self.status_var.set(f"当前: {modes[mode]}")
    
    def set_width(self):
        try:
            self.draw_width = int(self.width_var.get())
        except ValueError:
            self.draw_width = 2
    
    def set_font_size(self):
        try:
            self.font_size = int(self.font_size_var.get())
            self._reload_font()
        except ValueError:
            self.font_size = 12
    
    def _reload_font(self):
        try:
            font_paths = [
                "C:/Windows/Fonts/msyh.ttc",
                "C:/Windows/Fonts/arial.ttf",
                "/System/Library/Fonts/Helvetica.ttc",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
            ]
            
            for font_path in font_paths:
                if os.path.exists(font_path):
                    try:
                        self.default_font = ImageFont.truetype(font_path, self.font_size)
                        break
                    except:
                        continue
            
            if self.default_font is None or not hasattr(self.default_font, 'getbbox'):
                self.default_font = ImageFont.load_default()
        except:
            self.default_font = ImageFont.load_default()
    
    def choose_color(self):
        color = colorchooser.askcolor(title="选择画笔颜色", initialcolor=self.draw_color)
        if color[1]:
            self.draw_color = color[1]
    
    def _to_display_coord(self, original_x, original_y):
        return (
            original_x * self.display_scale + self.display_offset_x,
            original_y * self.display_scale + self.display_offset_y
        )
    
    def _to_original_coord(self, display_x, display_y):
        return (
            (display_x - self.display_offset_x) / self.display_scale,
            (display_y - self.display_offset_y) / self.display_scale
        )
    
    def fullscreen_screenshot(self):
        self.root.withdraw()
        self.root.after(200, self._do_fullscreen_screenshot)
    
    def _do_fullscreen_screenshot(self):
        try:
            screenshot = ImageGrab.grab()
            self.current_image = screenshot
            self.display_image(screenshot)
            self.clear_drawing()
            self.undo_stack = []
            self.status_var.set("全屏截图完成")
        finally:
            self.root.deiconify()
    
    def area_screenshot(self):
        self.root.withdraw()
        self.root.after(200, self._start_area_selection)
    
    def _start_area_selection(self):
        self.select_window = tk.Toplevel()
        self.select_window.attributes("-fullscreen", True)
        self.select_window.attributes("-alpha", 0.3)
        self.select_window.attributes("-topmost", True)
        self.select_window.configure(bg="black")
        
        self.select_canvas = tk.Canvas(self.select_window, bg="black", highlightthickness=0)
        self.select_canvas.pack(fill=tk.BOTH, expand=True)
        
        self.select_start_x = None
        self.select_start_y = None
        self.select_rect = None
        
        self.select_canvas.bind("<Button-1>", self._select_on_down)
        self.select_canvas.bind("<B1-Motion>", self._select_on_move)
        self.select_canvas.bind("<ButtonRelease-1>", self._select_on_up)
        self.select_window.bind("<Escape>", lambda e: self._cancel_selection())
    
    def _select_on_down(self, event):
        self.select_start_x = event.x
        self.select_start_y = event.y
    
    def _select_on_move(self, event):
        if self.select_start_x is None:
            return
        
        if self.select_rect:
            self.select_canvas.delete(self.select_rect)
        
        self.select_rect = self.select_canvas.create_rectangle(
            self.select_start_x, self.select_start_y, event.x, event.y,
            outline="white", width=2, dash=(5, 5)
        )
    
    def _select_on_up(self, event):
        if self.select_start_x is None:
            return
        
        end_x, end_y = event.x, event.y
        
        x1 = min(self.select_start_x, end_x)
        y1 = min(self.select_start_y, end_y)
        x2 = max(self.select_start_x, end_x)
        y2 = max(self.select_start_y, end_y)
        
        self.select_window.destroy()
        
        try:
            screenshot = ImageGrab.grab(bbox=(x1, y1, x2, y2))
            self.current_image = screenshot
            self.display_image(screenshot)
            self.clear_drawing()
            self.undo_stack = []
            self.status_var.set(f"选区截图完成: {x2-x1}x{y2-y1}")
        finally:
            self.root.deiconify()
    
    def _cancel_selection(self):
        if hasattr(self, 'select_window'):
            self.select_window.destroy()
        self.root.deiconify()
        self.status_var.set("取消截图")
    
    def on_canvas_resize(self, event=None):
        if self.current_image:
            self.display_image(self.current_image)
    
    def display_image(self, image):
        self.canvas.delete("all")
        
        if image is None:
            return
        
        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()
        
        if canvas_width < 10 or canvas_height < 10:
            canvas_width = 600
            canvas_height = 400
        
        img_width, img_height = image.size
        scale = min(canvas_width / img_width, canvas_height / img_height, 1.0)
        self.display_scale = scale
        
        display_width = int(img_width * scale)
        display_height = int(img_height * scale)
        
        self.display_offset_x = (canvas_width - display_width) // 2
        self.display_offset_y = (canvas_height - display_height) // 2
        
        if scale < 1.0:
            display_image = image.resize((display_width, display_height), Image.Resampling.LANCZOS)
        else:
            display_image = image.copy()
        
        self.tk_image = ImageTk.PhotoImage(display_image)
        
        img_item = self.canvas.create_image(
            self.display_offset_x, self.display_offset_y, 
            anchor=tk.NW, image=self.tk_image
        )
        
        self.canvas.config(scrollregion=self.canvas.bbox(img_item))
        
        self.redraw_all_items()
    
    def on_mouse_down(self, event):
        if not self.current_image or not self.drawing_mode:
            return
        
        display_x = self.canvas.canvasx(event.x)
        display_y = self.canvas.canvasy(event.y)
        
        original_x, original_y = self._to_original_coord(display_x, display_y)
        
        img_width, img_height = self.current_image.size
        if original_x < 0 or original_x > img_width or original_y < 0 or original_y > img_height:
            return
        
        self.start_x = original_x
        self.start_y = original_y
        
        if self.drawing_mode == "text":
            text = simpledialog.askstring("输入文字", "请输入要添加的文字:")
            if text:
                display_draw_x, display_draw_y = self._to_display_coord(original_x, original_y)
                
                item = self.canvas.create_text(
                    display_draw_x, display_draw_y, 
                    text=text, fill=self.draw_color, 
                    font=(self.font_name, self.font_size, "bold"), 
                    anchor=tk.NW
                )
                
                draw_item = {
                    "type": "text",
                    "x": original_x,
                    "y": original_y,
                    "text": text,
                    "color": self.draw_color,
                    "font_size": self.font_size,
                    "canvas_item": item
                }
                
                self.draw_items.append(draw_item)
                self.undo_stack.append(copy.deepcopy(draw_item))
                self.status_var.set(f"已添加文字: {text}")
    
    def on_mouse_move(self, event):
        if not self.current_image or not self.drawing_mode or self.drawing_mode == "text":
            return
        
        if self.start_x is None:
            return
        
        display_x = self.canvas.canvasx(event.x)
        display_y = self.canvas.canvasy(event.y)
        
        current_x, current_y = self._to_original_coord(display_x, display_y)
        
        display_start_x, display_start_y = self._to_display_coord(self.start_x, self.start_y)
        
        if self.temp_item:
            self.canvas.delete(self.temp_item)
        
        if self.drawing_mode == "line":
            self.temp_item = self.canvas.create_line(
                display_start_x, display_start_y, display_x, display_y,
                fill=self.draw_color, width=int(self.draw_width * self.display_scale)
            )
        elif self.drawing_mode == "rectangle":
            self.temp_item = self.canvas.create_rectangle(
                display_start_x, display_start_y, display_x, display_y,
                outline=self.draw_color, width=int(self.draw_width * self.display_scale)
            )
    
    def on_mouse_up(self, event):
        if not self.current_image or not self.drawing_mode or self.drawing_mode == "text":
            return
        
        if self.start_x is None:
            return
        
        display_x = self.canvas.canvasx(event.x)
        display_y = self.canvas.canvasy(event.y)
        
        end_x, end_y = self._to_original_coord(display_x, display_y)
        
        if self.temp_item:
            self.canvas.delete(self.temp_item)
            self.temp_item = None
        
        display_start_x, display_start_y = self._to_display_coord(self.start_x, self.start_y)
        display_end_x, display_end_y = self._to_display_coord(end_x, end_y)
        
        if self.drawing_mode == "line":
            item = self.canvas.create_line(
                display_start_x, display_start_y, display_end_x, display_end_y,
                fill=self.draw_color, width=int(self.draw_width * self.display_scale)
            )
            
            draw_item = {
                "type": "line",
                "x1": self.start_x,
                "y1": self.start_y,
                "x2": end_x,
                "y2": end_y,
                "color": self.draw_color,
                "width": self.draw_width,
                "canvas_item": item
            }
            
            self.draw_items.append(draw_item)
            self.undo_stack.append(copy.deepcopy(draw_item))
            self.status_var.set("已添加线条")
            
        elif self.drawing_mode == "rectangle":
            item = self.canvas.create_rectangle(
                display_start_x, display_start_y, display_end_x, display_end_y,
                outline=self.draw_color, width=int(self.draw_width * self.display_scale)
            )
            
            draw_item = {
                "type": "rectangle",
                "x1": min(self.start_x, end_x),
                "y1": min(self.start_y, end_y),
                "x2": max(self.start_x, end_x),
                "y2": max(self.start_y, end_y),
                "color": self.draw_color,
                "width": self.draw_width,
                "canvas_item": item
            }
            
            self.draw_items.append(draw_item)
            self.undo_stack.append(copy.deepcopy(draw_item))
            self.status_var.set("已添加矩形")
        
        self.start_x = None
        self.start_y = None
    
    def redraw_all_items(self):
        for item in self.draw_items:
            if "canvas_item" in item and item["canvas_item"]:
                self.canvas.delete(item["canvas_item"])
                item["canvas_item"] = None
        
        for item in self.draw_items:
            if item["type"] == "line":
                x1, y1 = self._to_display_coord(item["x1"], item["y1"])
                x2, y2 = self._to_display_coord(item["x2"], item["y2"])
                
                canvas_item = self.canvas.create_line(
                    x1, y1, x2, y2,
                    fill=item["color"], width=int(item["width"] * self.display_scale)
                )
                item["canvas_item"] = canvas_item
                
            elif item["type"] == "rectangle":
                x1, y1 = self._to_display_coord(item["x1"], item["y1"])
                x2, y2 = self._to_display_coord(item["x2"], item["y2"])
                
                canvas_item = self.canvas.create_rectangle(
                    x1, y1, x2, y2,
                    outline=item["color"], width=int(item["width"] * self.display_scale)
                )
                item["canvas_item"] = canvas_item
                
            elif item["type"] == "text":
                x, y = self._to_display_coord(item["x"], item["y"])
                font_size = item.get("font_size", 12)
                
                canvas_item = self.canvas.create_text(
                    x, y, text=item["text"], 
                    fill=item["color"], 
                    font=(self.font_name, font_size, "bold"), 
                    anchor=tk.NW
                )
                item["canvas_item"] = canvas_item
    
    def undo_action(self):
        if not self.draw_items:
            self.status_var.set("没有可撤销的操作")
            return
        
        removed_item = self.draw_items.pop()
        
        if "canvas_item" in removed_item and removed_item["canvas_item"]:
            self.canvas.delete(removed_item["canvas_item"])
        
        self.status_var.set("已撤销上一步操作")
    
    def clear_drawing(self):
        for item in self.draw_items:
            if "canvas_item" in item and item["canvas_item"]:
                self.canvas.delete(item["canvas_item"])
        
        self.draw_items = []
        self.undo_stack = []
        self.temp_item = None
        self.status_var.set("已清除所有涂鸦")
    
    def get_final_image(self):
        if not self.current_image:
            return None
        
        img = self.current_image.copy()
        
        if self.draw_items:
            draw = ImageDraw.Draw(img)
            
            for item in self.draw_items:
                if item["type"] == "line":
                    draw.line(
                        [(item["x1"], item["y1"]), (item["x2"], item["y2"])], 
                        fill=item["color"], 
                        width=item["width"]
                    )
                    
                elif item["type"] == "rectangle":
                    draw.rectangle(
                        [(item["x1"], item["y1"]), (item["x2"], item["y2"])], 
                        outline=item["color"], 
                        width=item["width"]
                    )
                    
                elif item["type"] == "text":
                    font_size = item.get("font_size", 12)
                    
                    try:
                        font = None
                        font_paths = [
                            "C:/Windows/Fonts/msyh.ttc",
                            "C:/Windows/Fonts/arial.ttf",
                        ]
                        
                        for font_path in font_paths:
                            if os.path.exists(font_path):
                                try:
                                    font = ImageFont.truetype(font_path, font_size)
                                    break
                                except:
                                    continue
                        
                        if font is None:
                            font = ImageFont.load_default()
                            
                        draw.text((item["x"], item["y"]), item["text"], fill=item["color"], font=font)
                    except:
                        draw.text((item["x"], item["y"]), item["text"], fill=item["color"])
        
        return img
    
    def save_screenshot(self):
        if not self.current_image:
            messagebox.showwarning("警告", "没有可保存的截图")
            return
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_name = f"screenshot_{timestamp}.png"
        
        history_path = os.path.join(self.history_path, default_name)
        final_image = self.get_final_image()
        
        if final_image:
            final_image.save(history_path, "PNG")
            self.status_var.set(f"已保存到: {history_path}")
            self.load_history()
        
        file_path = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG图片", "*.png"), ("JPEG图片", "*.jpg"), ("所有文件", "*.*")],
            initialfile=default_name
        )
        
        if file_path:
            if final_image:
                final_image.save(file_path)
                self.status_var.set(f"已保存到: {file_path}")
    
    def copy_to_clipboard(self):
        if not self.current_image:
            messagebox.showwarning("警告", "没有可复制的截图")
            return
        
        try:
            final_image = self.get_final_image()
            if final_image:
                output = io.BytesIO()
                final_image.convert("RGB").save(output, "BMP")
                data = output.getvalue()[14:]
                output.close()
                
                win32clipboard.OpenClipboard()
                win32clipboard.EmptyClipboard()
                win32clipboard.SetClipboardData(win32clipboard.CF_DIB, data)
                win32clipboard.CloseClipboard()
                
                self.status_var.set("已复制到剪贴板")
                messagebox.showinfo("成功", "截图已复制到剪贴板")
        except Exception as e:
            messagebox.showerror("错误", f"复制到剪贴板失败: {str(e)}")
    
    def create_sticky_window(self):
        if not self.current_image:
            messagebox.showwarning("警告", "没有可贴图的截图")
            return
        
        sticky = tk.Toplevel(self.root)
        sticky.title("贴图窗口")
        sticky.attributes("-topmost", True)
        sticky.resizable(True, True)
        
        final_image = self.get_final_image()
        
        canvas_frame = ttk.Frame(sticky)
        canvas_frame.pack(fill=tk.BOTH, expand=True)
        
        sticky_canvas = tk.Canvas(canvas_frame, bg="lightgray")
        sticky_canvas.pack(fill=tk.BOTH, expand=True)
        
        scrollbar_y_sticky = ttk.Scrollbar(canvas_frame, orient=tk.VERTICAL, command=sticky_canvas.yview)
        scrollbar_y_sticky.pack(side=tk.RIGHT, fill=tk.Y)
        scrollbar_x_sticky = ttk.Scrollbar(canvas_frame, orient=tk.HORIZONTAL, command=sticky_canvas.xview)
        scrollbar_x_sticky.pack(side=tk.BOTTOM, fill=tk.X)
        
        sticky_canvas.config(yscrollcommand=scrollbar_y_sticky.set, xscrollcommand=scrollbar_x_sticky.set)
        
        def update_sticky_display():
            sticky_canvas.delete("all")
            
            canvas_width = sticky_canvas.winfo_width()
            canvas_height = sticky_canvas.winfo_height()
            
            if canvas_width < 10 or canvas_height < 10:
                canvas_width = 400
                canvas_height = 300
            
            img_width, img_height = final_image.size
            scale = min(canvas_width / img_width, canvas_height / img_height, 1.0)
            
            display_width = int(img_width * scale)
            display_height = int(img_height * scale)
            
            offset_x = (canvas_width - display_width) // 2
            offset_y = (canvas_height - display_height) // 2
            
            if scale < 1.0:
                display_img = final_image.resize((display_width, display_height), Image.Resampling.LANCZOS)
            else:
                display_img = final_image.copy()
            
            sticky.tk_sticky_image = ImageTk.PhotoImage(display_img)
            
            img_item = sticky_canvas.create_image(offset_x, offset_y, anchor=tk.NW, image=sticky.tk_sticky_image)
            sticky_canvas.config(scrollregion=sticky_canvas.bbox(img_item))
        
        sticky.final_image = final_image
        sticky.update_sticky_display = update_sticky_display
        
        sticky_canvas.bind("<Configure>", lambda e: update_sticky_display())
        
        btn_frame = ttk.Frame(sticky)
        btn_frame.pack(fill=tk.X)
        
        def close_sticky():
            if sticky in self.sticky_windows:
                self.sticky_windows.remove(sticky)
            sticky.destroy()
        
        ttk.Button(btn_frame, text="关闭", command=close_sticky).pack(side=tk.RIGHT, padx=5, pady=5)
        ttk.Button(btn_frame, text="置顶切换", command=lambda: self.toggle_topmost(sticky)).pack(side=tk.RIGHT, padx=5, pady=5)
        
        self.sticky_windows.append(sticky)
        self.status_var.set("已创建贴图窗口")
        
        sticky.after(100, update_sticky_display)
    
    def toggle_topmost(self, window):
        is_topmost = window.attributes("-topmost")
        window.attributes("-topmost", not is_topmost)
        status = "已置顶" if not is_topmost else "已取消置顶"
        self.status_var.set(f"贴图窗口{status}")
    
    def load_history(self):
        for item in self.history_tree.get_children():
            self.history_tree.delete(item)
        
        if not os.path.exists(self.history_path):
            return
        
        files = []
        for f in os.listdir(self.history_path):
            if f.lower().endswith(('.png', '.jpg', '.jpeg', '.bmp', '.gif')):
                filepath = os.path.join(self.history_path, f)
                try:
                    size = os.path.getsize(filepath)
                    mtime = os.path.getmtime(filepath)
                    files.append((f, size, mtime))
                except:
                    continue
        
        files.sort(key=lambda x: x[2], reverse=True)
        
        for f, size, mtime in files:
            size_str = self._format_size(size)
            date_str = datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M")
            self.history_tree.insert("", tk.END, values=(f, size_str, date_str))
        
        self.history_files = files
        self.status_var.set(f"已加载 {len(files)} 条历史记录")
    
    def _format_size(self, size):
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024:
                return f"{size:.0f}{unit}"
            size /= 1024
        return f"{size:.1f}TB"
    
    def get_selected_history_file(self):
        selection = self.history_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请先选择一个历史记录")
            return None
        
        item = selection[0]
        values = self.history_tree.item(item, "values")
        if not values:
            return None
        
        filename = values[0]
        return os.path.join(self.history_path, filename)
    
    def load_selected_history(self):
        filepath = self.get_selected_history_file()
        if not filepath:
            return
        
        try:
            image = Image.open(filepath)
            self.current_image = image
            self.display_image(image)
            self.clear_drawing()
            self.undo_stack = []
            self.status_var.set(f"已加载: {os.path.basename(filepath)}")
        except Exception as e:
            messagebox.showerror("错误", f"加载图片失败: {str(e)}")
    
    def copy_selected_history(self):
        filepath = self.get_selected_history_file()
        if not filepath:
            return
        
        try:
            image = Image.open(filepath)
            output = io.BytesIO()
            image.convert("RGB").save(output, "BMP")
            data = output.getvalue()[14:]
            output.close()
            
            win32clipboard.OpenClipboard()
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardData(win32clipboard.CF_DIB, data)
            win32clipboard.CloseClipboard()
            
            self.status_var.set(f"已复制到剪贴板: {os.path.basename(filepath)}")
            messagebox.showinfo("成功", f"历史截图已复制到剪贴板")
        except Exception as e:
            messagebox.showerror("错误", f"复制失败: {str(e)}")
    
    def delete_selected_history(self):
        filepath = self.get_selected_history_file()
        if not filepath:
            return
        
        if messagebox.askyesno("确认删除", f"确定要删除此文件吗？\n{os.path.basename(filepath)}"):
            try:
                os.remove(filepath)
                self.load_history()
                self.status_var.set(f"已删除: {os.path.basename(filepath)}")
            except Exception as e:
                messagebox.showerror("错误", f"删除失败: {str(e)}")


def main():
    root = tk.Tk()
    
    try:
        pass
    except:
        pass
    
    app = ScreenshotTool(root)
    root.mainloop()


if __name__ == "__main__":
    main()
