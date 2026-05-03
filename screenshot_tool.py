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
"""

import tkinter as tk
from tkinter import ttk, messagebox, colorchooser, simpledialog, filedialog
from PIL import Image, ImageTk, ImageDraw, ImageGrab
import io
import os
import win32clipboard
from datetime import datetime


class ScreenshotTool:
    def __init__(self, root):
        self.root = root
        self.root.title("屏幕截图贴图小工具")
        self.root.geometry("800x600")
        self.root.resizable(True, True)
        
        # 截图相关变量
        self.current_image = None
        self.tk_image = None
        self.history_path = os.path.join(os.path.expanduser("~"), "screenshot_history")
        self.history_files = []
        
        # 涂鸦相关变量
        self.drawing_mode = None
        self.start_x = None
        self.start_y = None
        self.temp_item = None
        self.draw_color = "red"
        self.draw_width = 2
        self.draw_items = []
        
        # 贴图窗口列表
        self.sticky_windows = []
        
        # 确保历史目录存在
        if not os.path.exists(self.history_path):
            os.makedirs(self.history_path)
        
        # 创建UI
        self.create_ui()
        self.load_history()
    
    def create_ui(self):
        # 主菜单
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
        edit_menu.add_command(label="选择颜色", command=self.choose_color)
        edit_menu.add_separator()
        edit_menu.add_command(label="清除所有涂鸦", command=self.clear_drawing)
        
        # 工具栏
        toolbar = ttk.Frame(self.root)
        toolbar.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Button(toolbar, text="全屏截图", command=self.fullscreen_screenshot).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="选区截图", command=self.area_screenshot).pack(side=tk.LEFT, padx=2)
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, padx=5, fill=tk.Y)
        
        ttk.Button(toolbar, text="画线", command=lambda: self.set_drawing_mode("line")).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="矩形", command=lambda: self.set_drawing_mode("rectangle")).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="文字", command=lambda: self.set_drawing_mode("text")).pack(side=tk.LEFT, padx=2)
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, padx=5, fill=tk.Y)
        
        ttk.Button(toolbar, text="选择颜色", command=self.choose_color).pack(side=tk.LEFT, padx=2)
        
        # 画笔宽度
        ttk.Label(toolbar, text="线宽:").pack(side=tk.LEFT, padx=2)
        self.width_var = tk.StringVar(value="2")
        width_combo = ttk.Combobox(toolbar, textvariable=self.width_var, values=["1", "2", "3", "4", "5", "8", "10"], width=3)
        width_combo.pack(side=tk.LEFT, padx=2)
        width_combo.bind("<<ComboboxSelected>>", lambda e: self.set_width())
        
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, padx=5, fill=tk.Y)
        ttk.Button(toolbar, text="保存", command=self.save_screenshot).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="复制", command=self.copy_to_clipboard).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="贴图", command=self.create_sticky_window).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="清除涂鸦", command=self.clear_drawing).pack(side=tk.LEFT, padx=2)
        
        # 主内容区域
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # 左侧：截图显示区域
        left_frame = ttk.LabelFrame(main_frame, text="截图显示区")
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))
        
        # 创建画布
        self.canvas = tk.Canvas(left_frame, bg="lightgray", scrollregion=(0, 0, 0, 0))
        self.canvas.pack(fill=tk.BOTH, expand=True)
        
        # 添加滚动条
        scrollbar_y = ttk.Scrollbar(left_frame, orient=tk.VERTICAL, command=self.canvas.yview)
        scrollbar_y.pack(side=tk.RIGHT, fill=tk.Y)
        scrollbar_x = ttk.Scrollbar(left_frame, orient=tk.HORIZONTAL, command=self.canvas.xview)
        scrollbar_x.pack(side=tk.BOTTOM, fill=tk.X)
        
        self.canvas.config(yscrollcommand=scrollbar_y.set, xscrollcommand=scrollbar_x.set)
        
        # 绑定鼠标事件
        self.canvas.bind("<Button-1>", self.on_mouse_down)
        self.canvas.bind("<B1-Motion>", self.on_mouse_move)
        self.canvas.bind("<ButtonRelease-1>", self.on_mouse_up)
        
        # 右侧：历史记录列表
        right_frame = ttk.LabelFrame(main_frame, text="历史截图记录")
        right_frame.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 历史记录列表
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
        
        # 历史记录滚动条
        history_scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.history_tree.yview)
        history_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.history_tree.config(yscrollcommand=history_scrollbar.set)
        
        # 历史记录操作按钮
        history_btn_frame = ttk.Frame(right_frame)
        history_btn_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Button(history_btn_frame, text="加载", command=self.load_selected_history).pack(side=tk.LEFT, padx=2)
        ttk.Button(history_btn_frame, text="复制", command=self.copy_selected_history).pack(side=tk.LEFT, padx=2)
        ttk.Button(history_btn_frame, text="删除", command=self.delete_selected_history).pack(side=tk.LEFT, padx=2)
        ttk.Button(history_btn_frame, text="刷新", command=self.load_history).pack(side=tk.LEFT, padx=2)
        
        # 绑定双击事件
        self.history_tree.bind("<Double-1>", lambda e: self.load_selected_history())
        
        # 底部状态栏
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
    
    def choose_color(self):
        color = colorchooser.askcolor(title="选择画笔颜色", initialcolor=self.draw_color)
        if color[1]:
            self.draw_color = color[1]
    
    def fullscreen_screenshot(self):
        self.root.withdraw()
        self.root.after(200, self._do_fullscreen_screenshot)
    
    def _do_fullscreen_screenshot(self):
        try:
            screenshot = ImageGrab.grab()
            self.current_image = screenshot
            self.display_image(screenshot)
            self.clear_drawing()
            self.status_var.set("全屏截图完成")
        finally:
            self.root.deiconify()
    
    def area_screenshot(self):
        self.root.withdraw()
        self.root.after(200, self._start_area_selection)
    
    def _start_area_selection(self):
        # 创建全屏透明选择窗口
        self.select_window = tk.Toplevel()
        self.select_window.attributes("-fullscreen", True)
        self.select_window.attributes("-alpha", 0.3)
        self.select_window.attributes("-topmost", True)
        self.select_window.configure(bg="black")
        
        # 创建画布
        self.select_canvas = tk.Canvas(self.select_window, bg="black", highlightthickness=0)
        self.select_canvas.pack(fill=tk.BOTH, expand=True)
        
        # 变量
        self.select_start_x = None
        self.select_start_y = None
        self.select_rect = None
        
        # 绑定事件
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
        
        # 确保坐标顺序
        x1 = min(self.select_start_x, end_x)
        y1 = min(self.select_start_y, end_y)
        x2 = max(self.select_start_x, end_x)
        y2 = max(self.select_start_y, end_y)
        
        # 关闭选择窗口
        self.select_window.destroy()
        
        # 截图
        try:
            screenshot = ImageGrab.grab(bbox=(x1, y1, x2, y2))
            self.current_image = screenshot
            self.display_image(screenshot)
            self.clear_drawing()
            self.status_var.set(f"选区截图完成: {x2-x1}x{y2-y1}")
        finally:
            self.root.deiconify()
    
    def _cancel_selection(self):
        if hasattr(self, 'select_window'):
            self.select_window.destroy()
        self.root.deiconify()
        self.status_var.set("取消截图")
    
    def display_image(self, image):
        # 清除画布
        self.canvas.delete("all")
        
        # 调整图像大小以适应画布
        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()
        
        if canvas_width < 10 or canvas_height < 10:
            # 画布还未初始化
            self.tk_image = ImageTk.PhotoImage(image)
            img_item = self.canvas.create_image(0, 0, anchor=tk.NW, image=self.tk_image)
            self.canvas.config(scrollregion=self.canvas.bbox(img_item))
            return
        
        # 计算缩放比例
        img_width, img_height = image.size
        scale = min(canvas_width / img_width, canvas_height / img_height, 1.0)
        
        if scale < 1.0:
            new_width = int(img_width * scale)
            new_height = int(img_height * scale)
            image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        # 显示图像
        self.tk_image = ImageTk.PhotoImage(image)
        img_item = self.canvas.create_image(0, 0, anchor=tk.NW, image=self.tk_image)
        self.canvas.config(scrollregion=self.canvas.bbox(img_item))
        
        # 重绘涂鸦
        self.redraw_all_items()
    
    def on_mouse_down(self, event):
        if not self.current_image or not self.drawing_mode:
            return
        
        # 获取画布坐标
        x = self.canvas.canvasx(event.x)
        y = self.canvas.canvasy(event.y)
        
        self.start_x = x
        self.start_y = y
        
        if self.drawing_mode == "text":
            text = simpledialog.askstring("输入文字", "请输入要添加的文字:")
            if text:
                item = self.canvas.create_text(x, y, text=text, fill=self.draw_color, 
                                                font=("Arial", 12, "bold"), anchor=tk.NW)
                self.draw_items.append({
                    "type": "text",
                    "x": x,
                    "y": y,
                    "text": text,
                    "color": self.draw_color,
                    "canvas_item": item
                })
                self.status_var.set(f"已添加文字: {text}")
    
    def on_mouse_move(self, event):
        if not self.current_image or not self.drawing_mode or self.drawing_mode == "text":
            return
        
        if self.start_x is None:
            return
        
        x = self.canvas.canvasx(event.x)
        y = self.canvas.canvasy(event.y)
        
        if self.temp_item:
            self.canvas.delete(self.temp_item)
        
        if self.drawing_mode == "line":
            self.temp_item = self.canvas.create_line(
                self.start_x, self.start_y, x, y,
                fill=self.draw_color, width=self.draw_width
            )
        elif self.drawing_mode == "rectangle":
            self.temp_item = self.canvas.create_rectangle(
                self.start_x, self.start_y, x, y,
                outline=self.draw_color, width=self.draw_width
            )
    
    def on_mouse_up(self, event):
        if not self.current_image or not self.drawing_mode or self.drawing_mode == "text":
            return
        
        if self.start_x is None:
            return
        
        x = self.canvas.canvasx(event.x)
        y = self.canvas.canvasy(event.y)
        
        # 删除临时绘制的图形
        if self.temp_item:
            self.canvas.delete(self.temp_item)
            self.temp_item = None
        
        # 绘制最终图形并保存
        if self.drawing_mode == "line":
            item = self.canvas.create_line(
                self.start_x, self.start_y, x, y,
                fill=self.draw_color, width=self.draw_width
            )
            self.draw_items.append({
                "type": "line",
                "x1": self.start_x,
                "y1": self.start_y,
                "x2": x,
                "y2": y,
                "color": self.draw_color,
                "width": self.draw_width,
                "canvas_item": item
            })
            self.status_var.set("已添加线条")
        elif self.drawing_mode == "rectangle":
            item = self.canvas.create_rectangle(
                self.start_x, self.start_y, x, y,
                outline=self.draw_color, width=self.draw_width
            )
            self.draw_items.append({
                "type": "rectangle",
                "x1": self.start_x,
                "y1": self.start_y,
                "x2": x,
                "y2": y,
                "color": self.draw_color,
                "width": self.draw_width,
                "canvas_item": item
            })
            self.status_var.set("已添加矩形")
        
        self.start_x = None
        self.start_y = None
    
    def redraw_all_items(self):
        # 清除画布上的所有涂鸦项引用
        for item in self.draw_items:
            if "canvas_item" in item:
                item["canvas_item"] = None
        
        # 重新绘制所有涂鸦
        for item in self.draw_items:
            if item["type"] == "line":
                canvas_item = self.canvas.create_line(
                    item["x1"], item["y1"], item["x2"], item["y2"],
                    fill=item["color"], width=item["width"]
                )
                item["canvas_item"] = canvas_item
            elif item["type"] == "rectangle":
                canvas_item = self.canvas.create_rectangle(
                    item["x1"], item["y1"], item["x2"], item["y2"],
                    outline=item["color"], width=item["width"]
                )
                item["canvas_item"] = canvas_item
            elif item["type"] == "text":
                canvas_item = self.canvas.create_text(
                    item["x"], item["y"], text=item["text"], 
                    fill=item["color"], font=("Arial", 12, "bold"), anchor=tk.NW
                )
                item["canvas_item"] = canvas_item
    
    def clear_drawing(self):
        # 清除画布上的涂鸦
        for item in self.draw_items:
            if item["canvas_item"]:
                self.canvas.delete(item["canvas_item"])
        
        self.draw_items = []
        self.temp_item = None
        self.status_var.set("已清除所有涂鸦")
    
    def get_final_image(self):
        if not self.current_image:
            return None
        
        # 创建图像副本
        img = self.current_image.copy()
        
        # 如果有涂鸦，需要绘制到图像上
        if self.draw_items:
            draw = ImageDraw.Draw(img)
            
            # 计算缩放比例
            display_img = self.tk_image
            if display_img:
                display_width = display_img.width()
                display_height = display_img.height()
                original_width, original_height = self.current_image.size
                
                scale_x = original_width / display_width
                scale_y = original_height / display_height
            else:
                scale_x = 1.0
                scale_y = 1.0
            
            for item in self.draw_items:
                if item["type"] == "line":
                    x1 = item["x1"] * scale_x
                    y1 = item["y1"] * scale_y
                    x2 = item["x2"] * scale_x
                    y2 = item["y2"] * scale_y
                    draw.line([(x1, y1), (x2, y2)], fill=item["color"], width=int(item["width"] * max(scale_x, scale_y)))
                elif item["type"] == "rectangle":
                    x1 = item["x1"] * scale_x
                    y1 = item["y1"] * scale_y
                    x2 = item["x2"] * scale_x
                    y2 = item["y2"] * scale_y
                    draw.rectangle([(x1, y1), (x2, y2)], outline=item["color"], width=int(item["width"] * max(scale_x, scale_y)))
                elif item["type"] == "text":
                    # 文字绘制稍微复杂，这里简化处理
                    x = item["x"] * scale_x
                    y = item["y"] * scale_y
                    # Pillow的文字绘制需要字体对象，这里简化
                    draw.text((x, y), item["text"], fill=item["color"])
        
        return img
    
    def save_screenshot(self):
        if not self.current_image:
            messagebox.showwarning("警告", "没有可保存的截图")
            return
        
        # 生成默认文件名
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_name = f"screenshot_{timestamp}.png"
        
        # 保存到历史目录
        history_path = os.path.join(self.history_path, default_name)
        final_image = self.get_final_image()
        if final_image:
            final_image.save(history_path, "PNG")
            self.status_var.set(f"已保存到: {history_path}")
            self.load_history()
        
        # 让用户选择保存位置
        file_path = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG图片", "*.png"), ("JPEG图片", "*.jpg"), ("所有文件", "*.*")],
            initialfile=default_name
        )
        
        if file_path:
            final_image = self.get_final_image()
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
                # 转换为DIB格式复制到剪贴板
                output = io.BytesIO()
                final_image.convert("RGB").save(output, "BMP")
                data = output.getvalue()[14:]  # 跳过BMP文件头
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
        
        # 创建贴图窗口
        sticky = tk.Toplevel(self.root)
        sticky.title("贴图窗口")
        sticky.attributes("-topmost", True)
        sticky.resizable(True, True)
        
        # 获取最终图像
        final_image = self.get_final_image()
        
        # 创建显示图像的Label
        tk_img = ImageTk.PhotoImage(final_image)
        label = tk.Label(sticky, image=tk_img)
        label.image = tk_img  # 保持引用
        label.pack(fill=tk.BOTH, expand=True)
        
        # 添加关闭按钮
        btn_frame = ttk.Frame(sticky)
        btn_frame.pack(fill=tk.X)
        
        ttk.Button(btn_frame, text="关闭", command=sticky.destroy).pack(side=tk.RIGHT, padx=5, pady=5)
        ttk.Button(btn_frame, text="置顶切换", command=lambda: self.toggle_topmost(sticky)).pack(side=tk.RIGHT, padx=5, pady=5)
        
        self.sticky_windows.append(sticky)
        self.status_var.set("已创建贴图窗口")
    
    def toggle_topmost(self, window):
        is_topmost = window.attributes("-topmost")
        window.attributes("-topmost", not is_topmost)
        status = "已置顶" if not is_topmost else "已取消置顶"
        self.status_var.set(f"贴图窗口{status}")
    
    def load_history(self):
        # 清空列表
        for item in self.history_tree.get_children():
            self.history_tree.delete(item)
        
        # 获取历史文件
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
        
        # 按时间排序（最新的在前）
        files.sort(key=lambda x: x[2], reverse=True)
        
        # 添加到列表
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
            self.status_var.set(f"已加载: {os.path.basename(filepath)}")
        except Exception as e:
            messagebox.showerror("错误", f"加载图片失败: {str(e)}")
    
    def copy_selected_history(self):
        filepath = self.get_selected_history_file()
        if not filepath:
            return
        
        try:
            image = Image.open(filepath)
            # 转换为DIB格式复制到剪贴板
            output = io.BytesIO()
            image.convert("RGB").save(output, "BMP")
            data = output.getvalue()[14:]  # 跳过BMP文件头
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
    
    # 设置窗口图标（如果有的话）
    try:
        # 这里可以设置自定义图标
        pass
    except:
        pass
    
    app = ScreenshotTool(root)
    root.mainloop()


if __name__ == "__main__":
    main()
