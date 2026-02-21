"""
电子书阅读器 - 桌面GUI应用

基于Tkinter的轻量级小说阅读器，支持章节导航、主题切换、背景音乐、智能朗读等功能。
"""
import os
import sys
import json
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from typing import List, Dict, Optional
from dataclasses import dataclass
import threading
import wave
import struct
import math
import tempfile

try:
    from tts_engine import TTSEngine
    TTS_AVAILABLE = True
except ImportError:
    TTS_AVAILABLE = False


@dataclass
class Chapter:
    """
    章节数据类
    
    Attributes:
        index: 章节序号
        title: 章节标题
        content: 章节内容
    """
    index: int
    title: str
    content: str


class SimpleAudioPlayer:
    """
    音频播放器
    
    支持WAV和MP3格式播放
    """
    
    def __init__(self):
        """
        初始化播放器
        """
        self.is_playing = False
        self.volume = 50
        self.saved_volume = 50
        self.music_file = None
        self._stop_flag = False
        self._pygame_initialized = False
        self._init_pygame()
    
    def _init_pygame(self):
        """
        初始化pygame音频
        """
        try:
            import pygame
            pygame.mixer.init()
            self._pygame_initialized = True
        except Exception:
            self._pygame_initialized = False
        
    def load_file(self, filepath: str) -> bool:
        """
        加载音乐文件
        
        Args:
            filepath: 音乐文件路径（支持WAV和MP3格式）
            
        Returns:
            bool: 是否加载成功
        """
        if os.path.exists(filepath):
            ext = filepath.lower().split('.')[-1]
            if ext in ['wav', 'mp3']:
                self.music_file = filepath
                return True
        return False
    
    def play(self) -> bool:
        """
        播放音乐
        
        Returns:
            bool: 是否播放成功
        """
        if self.music_file and not self.is_playing:
            self._stop_flag = False
            self.is_playing = True
            
            if self._pygame_initialized:
                import pygame
                try:
                    pygame.mixer.music.load(self.music_file)
                    pygame.mixer.music.set_volume(self.volume / 100)
                    pygame.mixer.music.play(-1)
                    return True
                except Exception:
                    self.is_playing = False
                    return False
        return False
    
    def stop(self):
        """
        停止播放
        """
        self._stop_flag = True
        self.is_playing = False
        
        if self._pygame_initialized:
            import pygame
            try:
                pygame.mixer.music.stop()
            except Exception:
                pass
    
    def toggle(self) -> bool:
        """
        切换播放/暂停
        
        Returns:
            bool: 当前是否在播放
        """
        if self.is_playing:
            self.stop()
            return False
        else:
            self.play()
            return True
    
    def set_volume(self, volume: int):
        """
        设置音量
        
        Args:
            volume: 音量值（0-100）
        """
        self.volume = max(0, min(100, volume))
        self.saved_volume = self.volume
        if self._pygame_initialized and self.is_playing:
            import pygame
            try:
                pygame.mixer.music.set_volume(self.volume / 100)
            except Exception:
                pass
    
    def lower_volume(self):
        """
        降低音量（用于朗读时）
        """
        self.saved_volume = self.volume
        self.volume = max(5, self.volume // 5)
        if self._pygame_initialized and self.is_playing:
            import pygame
            try:
                pygame.mixer.music.set_volume(self.volume / 100)
            except Exception:
                pass
    
    def restore_volume(self):
        """
        恢复音量（朗读结束后）
        """
        self.volume = self.saved_volume
        if self._pygame_initialized and self.is_playing:
            import pygame
            try:
                pygame.mixer.music.set_volume(self.volume / 100)
            except Exception:
                pass


class ThemeManager:
    """
    主题管理器
    管理阅读器的颜色主题
    """
    
    THEMES = {
        'eye-green': {
            'name': '护眼绿',
            'bg': '#CCE8CF',
            'fg': '#3A3A3A',
            'list_bg': '#B8D8BA',
            'select_bg': '#8FBC8F',
            'button_bg': '#A8D8AA'
        },
        'dark': {
            'name': '深色模式',
            'bg': '#1E1E1E',
            'fg': '#D4D4D4',
            'list_bg': '#2D2D2D',
            'select_bg': '#3C3C3C',
            'button_bg': '#3A3A3A'
        },
        'parchment': {
            'name': '羊皮纸',
            'bg': '#F4ECD8',
            'fg': '#5C4033',
            'list_bg': '#E8DCC8',
            'select_bg': '#D4C4A8',
            'button_bg': '#E0D4B8'
        },
        'white': {
            'name': '雪白',
            'bg': '#FAFAFA',
            'fg': '#1A1A1A',
            'list_bg': '#F0F0F0',
            'select_bg': '#E0E0E0',
            'button_bg': '#E8E8E8'
        }
    }
    
    @classmethod
    def get_theme_names(cls) -> List[str]:
        """
        获取所有主题名称列表
        
        Returns:
            List[str]: 主题名称列表
        """
        return list(cls.THEMES.keys())
    
    @classmethod
    def get_theme_display_name(cls, theme_key: str) -> str:
        """
        获取主题显示名称
        
        Args:
            theme_key: 主题键名
            
        Returns:
            str: 主题显示名称
        """
        return cls.THEMES.get(theme_key, {}).get('name', theme_key)


class NovelReader(tk.Tk):
    """
    小说阅读器主窗口类
    
    提供章节导航、阅读、主题切换、背景音乐等功能。
    """
    
    def __init__(self, book_name: str = "电子书阅读器", author: str = ""):
        """
        初始化阅读器主窗口
        
        Args:
            book_name: 书名
            author: 作者
        """
        super().__init__()
        
        self.book_name = book_name
        self.author = author
        self.chapters: List[Chapter] = []
        self.current_chapter_index = 0
        self.current_theme = 'eye-green'
        self.progress_file = self._get_progress_file_path()
        self.audio_player = SimpleAudioPlayer()
        self.tts_engine = TTSEngine() if TTS_AVAILABLE else None
        self._is_tts_reading = False
        self._tts_mode = None
        
        self._setup_window()
        self._create_widgets()
        self._load_theme()
        self._load_progress()
        self._load_default_music()
        
    def _get_progress_file_path(self) -> str:
        """
        获取进度文件路径
        
        Returns:
            str: 进度文件路径
        """
        if getattr(sys, 'frozen', False):
            base_dir = os.path.dirname(sys.executable)
        else:
            base_dir = os.path.dirname(os.path.abspath(__file__))
        return os.path.join(base_dir, 'config', '.reader_progress.json')
    
    def _setup_window(self):
        """
        设置窗口基本属性
        """
        self.title("轻阅时光-与阅读温柔相伴")
        self.geometry("1200x800")
        self.minsize(800, 600)
        
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        
    def _create_widgets(self):
        """
        创建界面组件
        """
        self._create_menu()
        self._create_toolbar()
        self._create_main_pane()
        self._create_status_bar()
        
    def _create_menu(self):
        """
        创建菜单栏
        """
        menubar = tk.Menu(self)
        
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="打开目录...", command=self._open_directory)
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self._on_close)
        menubar.add_cascade(label="文件", menu=file_menu)
        
        view_menu = tk.Menu(menubar, tearoff=0)
        view_menu.add_command(label="上一章", command=self._prev_chapter)
        view_menu.add_command(label="下一章", command=self._next_chapter)
        view_menu.add_separator()
        view_menu.add_command(label="返回顶部", command=self._scroll_to_top)
        menubar.add_cascade(label="视图", menu=view_menu)
        
        theme_menu = tk.Menu(menubar, tearoff=0)
        for theme_key in ThemeManager.get_theme_names():
            theme_name = ThemeManager.get_theme_display_name(theme_key)
            theme_menu.add_command(
                label=theme_name,
                command=lambda t=theme_key: self._switch_theme(t)
            )
        menubar.add_cascade(label="主题", menu=theme_menu)
        
        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="关于", command=self._show_about)
        menubar.add_cascade(label="帮助", menu=help_menu)
        
        self.config(menu=menubar)
        
    def _create_toolbar(self):
        """
        创建工具栏
        """
        toolbar = ttk.Frame(self)
        toolbar.pack(side=tk.TOP, fill=tk.X, padx=5, pady=2)
        
        ttk.Button(toolbar, text="◀ 上一章", command=self._prev_chapter).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="下一章 ▶", command=self._next_chapter).pack(side=tk.LEFT, padx=2)
        
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=10)
        
        ttk.Label(toolbar, text="主题:").pack(side=tk.LEFT, padx=2)
        self.theme_combo = ttk.Combobox(
            toolbar, 
            values=[ThemeManager.get_theme_display_name(t) for t in ThemeManager.get_theme_names()],
            state='readonly',
            width=10
        )
        self.theme_combo.current(0)
        self.theme_combo.pack(side=tk.LEFT, padx=2)
        self.theme_combo.bind('<<ComboboxSelected>>', self._on_theme_selected)
        
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=10)
        
        ttk.Label(toolbar, text="字体:").pack(side=tk.LEFT, padx=2)
        self.font_family_var = tk.StringVar(value='SimSun')
        self.font_combo = ttk.Combobox(
            toolbar,
            values=['SimSun', 'Microsoft YaHei', 'KaiTi', 'FangSong', 'SimHei', 'LiSu', 'YouYuan'],
            state='readonly',
            width=10,
            textvariable=self.font_family_var
        )
        self.font_combo.current(0)
        self.font_combo.pack(side=tk.LEFT, padx=2)
        self.font_combo.bind('<<ComboboxSelected>>', self._on_font_family_change)
        
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=10)
        
        ttk.Label(toolbar, text="字号:").pack(side=tk.LEFT, padx=2)
        self.font_size_var = tk.IntVar(value=14)
        font_spin = ttk.Spinbox(
            toolbar, 
            from_=10, 
            to=24, 
            width=5,
            textvariable=self.font_size_var,
            command=self._on_font_size_change
        )
        font_spin.pack(side=tk.LEFT, padx=2)
        
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=10)
        
        self.music_btn = ttk.Button(toolbar, text="🎵播放音乐", command=self._toggle_music)
        self.music_btn.pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="选择音乐", command=self._select_music).pack(side=tk.LEFT, padx=2)
        
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=10)
        
        self.local_tts_btn = ttk.Button(toolbar, text="📖本地朗读", command=self._toggle_local_tts)
        self.local_tts_btn.pack(side=tk.LEFT, padx=2)
        
        self.cloud_tts_btn = ttk.Button(toolbar, text="☁云端朗读", command=self._toggle_cloud_tts)
        self.cloud_tts_btn.pack(side=tk.LEFT, padx=2)
        
        self.voice_combo = ttk.Combobox(
            toolbar,
            values=['Cherry (女声)', 'Ethan (男声)', 'Chelsie (女声)', 
                    'Serena (女声)', 'Dylan (北京话)', 'Jada (上海话)', 'Sunny (四川话)'],
            state='readonly',
            width=12
        )
        self.voice_combo.current(0)
        self.voice_combo.pack(side=tk.LEFT, padx=2)
        
        if not TTS_AVAILABLE:
            self.local_tts_btn.configure(state='disabled')
            self.cloud_tts_btn.configure(state='disabled')
        
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.RIGHT, fill=tk.Y, padx=10)
        
        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(toolbar, textvariable=self.search_var, width=20)
        self.search_entry.pack(side=tk.RIGHT, padx=2)
        self.search_entry.insert(0, "搜索...")
        self.search_entry.bind('<FocusIn>', self._on_search_focus_in)
        self.search_entry.bind('<FocusOut>', self._on_search_focus_out)
        self.search_entry.bind('<Return>', self._on_search)
        
        ttk.Button(toolbar, text="🔍", command=self._on_search, width=3).pack(side=tk.RIGHT, padx=2)
        
    def _on_search_focus_in(self, event):
        if self.search_var.get() == "搜索...":
            self.search_var.set("")
    
    def _on_search_focus_out(self, event):
        if not self.search_var.get():
            self.search_var.set("搜索...")
    
    def _on_search(self, event=None):
        keyword = self.search_var.get()
        if keyword and keyword != "搜索...":
            self._search_text(keyword)
    
    def _search_text(self, keyword):
        content = self.content_text.get('1.0', tk.END)
        self.content_text.tag_remove('search_highlight', '1.0', tk.END)
        
        start_pos = '1.0'
        count = 0
        while True:
            pos = self.content_text.search(keyword, start_pos, tk.END)
            if not pos:
                break
            end_pos = f"{pos}+{len(keyword)}c"
            self.content_text.tag_add('search_highlight', pos, end_pos)
            start_pos = end_pos
            count += 1
        
        self.content_text.tag_config('search_highlight', background='yellow', foreground='black')
        
        if count > 0:
            self.status_bar.configure(text=f"找到 {count} 处匹配")
            self.content_text.see('search_highlight.first')
        else:
            self.status_bar.configure(text="未找到匹配内容")
    
    def _create_main_pane(self):
        """
        创建主面板（左侧目录 + 右侧阅读区）
        """
        main_pane = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        main_pane.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        left_frame = ttk.Frame(main_pane, width=250)
        main_pane.add(left_frame, weight=1)
        
        ttk.Label(left_frame, text="目录", font=('Microsoft YaHei', 12, 'bold')).pack(pady=5)
        
        list_frame = ttk.Frame(left_frame)
        list_frame.pack(fill=tk.BOTH, expand=True)
        
        scrollbar = ttk.Scrollbar(list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.chapter_listbox = tk.Listbox(
            list_frame,
            yscrollcommand=scrollbar.set,
            font=('Microsoft YaHei', 10),
            selectmode=tk.SINGLE,
            activestyle='none'
        )
        self.chapter_listbox.pack(fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.chapter_listbox.yview)
        
        self.chapter_listbox.bind('<<ListboxSelect>>', self._on_chapter_select)
        self.chapter_listbox.bind('<Double-Button-1>', self._on_chapter_double_click)
        
        left_nav_frame = ttk.Frame(left_frame)
        left_nav_frame.pack(fill=tk.X, pady=10)
        
        ttk.Button(left_nav_frame, text="◀ 上一章", command=self._prev_chapter).pack(side=tk.LEFT, padx=5)
        ttk.Button(left_nav_frame, text="下一章 ▶", command=self._next_chapter).pack(side=tk.RIGHT, padx=5)
        
        right_frame = ttk.Frame(main_pane)
        main_pane.add(right_frame, weight=4)
        
        self.chapter_title_label = ttk.Label(
            right_frame, 
            text="", 
            font=('Microsoft YaHei', 16, 'bold'),
            anchor='center'
        )
        self.chapter_title_label.pack(fill=tk.X, pady=10)
        
        text_frame = ttk.Frame(right_frame)
        text_frame.pack(fill=tk.BOTH, expand=True)
        
        text_scrollbar_y = ttk.Scrollbar(text_frame)
        text_scrollbar_y.pack(side=tk.RIGHT, fill=tk.Y)
        
        text_scrollbar_x = ttk.Scrollbar(text_frame, orient=tk.HORIZONTAL)
        text_scrollbar_x.pack(side=tk.BOTTOM, fill=tk.X)
        
        self.content_text = tk.Text(
            text_frame,
            wrap=tk.WORD,
            font=('SimSun', 14),
            padx=20,
            pady=10,
            yscrollcommand=text_scrollbar_y.set,
            xscrollcommand=text_scrollbar_x.set,
            cursor='arrow',
            state=tk.DISABLED
        )
        self.content_text.pack(fill=tk.BOTH, expand=True)
        
        text_scrollbar_y.config(command=self.content_text.yview)
        text_scrollbar_x.config(command=self.content_text.xview)
        
        nav_frame = ttk.Frame(right_frame)
        nav_frame.pack(fill=tk.X, pady=10)
        
        ttk.Button(nav_frame, text="◀ 上一章", command=self._prev_chapter).pack(side=tk.LEFT, padx=20)
        self.chapter_info_label = ttk.Label(nav_frame, text="", font=('Microsoft YaHei', 10))
        self.chapter_info_label.pack(side=tk.LEFT, expand=True)
        ttk.Button(nav_frame, text="下一章 ▶", command=self._next_chapter).pack(side=tk.RIGHT, padx=20)
        
    def _create_status_bar(self):
        """
        创建状态栏
        """
        self.status_bar = ttk.Label(self, text="就绪", relief=tk.SUNKEN, anchor=tk.W)
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        
    def load_chapters(self, chapters: List[Chapter]):
        """
        加载章节列表
        
        Args:
            chapters: 章节列表
        """
        self.chapters = chapters
        self.chapter_listbox.delete(0, tk.END)
        
        for chapter in chapters:
            display_text = f"第{chapter.index}章 {chapter.title}"
            self.chapter_listbox.insert(tk.END, display_text)
        
        if chapters:
            self._load_progress()
            self._display_chapter(self.current_chapter_index)
            self._update_status()
            
    def load_from_directory(self, directory: str):
        """
        从目录加载小说章节
        
        Args:
            directory: 目录路径
        """
        chapters = self._parse_directory(directory)
        if chapters:
            self.load_chapters(chapters)
            messagebox.showinfo("成功", f"已加载 {len(chapters)} 个章节")
        else:
            messagebox.showerror("错误", "未找到有效的章节文件")
            
    def _parse_directory(self, directory: str) -> List[Chapter]:
        """
        解析目录下的txt文件
        
        Args:
            directory: 目录路径
            
        Returns:
            List[Chapter]: 章节列表
        """
        import re
        
        if not os.path.isdir(directory):
            return []
        
        txt_files = [f for f in os.listdir(directory) if f.endswith('.txt')]
        
        def sort_key(filename):
            match = re.match(r'(\d+)', filename)
            if match:
                return int(match.group(1))
            return float('inf')
        
        txt_files.sort(key=sort_key)
        
        chapters = []
        for idx, filename in enumerate(txt_files, start=1):
            filepath = os.path.join(directory, filename)
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    content = f.read()
            except UnicodeDecodeError:
                with open(filepath, 'r', encoding='gbk') as f:
                    content = f.read()
            
            title = self._extract_title(filename, content)
            cleaned_content = self._clean_content(content)
            
            chapters.append(Chapter(
                index=idx,
                title=title,
                content=cleaned_content
            ))
        
        return chapters
    
    def _extract_title(self, filename: str, content: str) -> str:
        """
        从文件名或内容中提取标题
        
        Args:
            filename: 文件名
            content: 文件内容
            
        Returns:
            str: 章节标题
        """
        import re
        
        title_match = re.search(r'【章节标题】\s*\n?(.+?)(?:\n|$)', content)
        if title_match:
            return title_match.group(1).strip()
        
        chapter_match = re.search(r'第[一二三四五六七八九十百千万零\d]+[章节回]', content)
        if chapter_match:
            return chapter_match.group(0)
        
        name_match = re.match(r'\d+[_-](.+?)\.txt', filename)
        if name_match:
            return name_match.group(1).strip()
        
        return os.path.splitext(filename)[0]
    
    def _clean_content(self, content: str) -> str:
        """
        清理章节内容
        
        Args:
            content: 原始内容
            
        Returns:
            str: 清理后的内容
        """
        import re
        
        content = re.sub(r'【章节标题】.*?\n', '', content, flags=re.DOTALL)
        
        lines = content.split('\n')
        cleaned_lines = []
        for line in lines:
            line = line.strip()
            if line:
                cleaned_lines.append(line)
        
        return '\n\n'.join(cleaned_lines)
    
    def _display_chapter(self, index: int):
        """
        显示指定章节
        
        Args:
            index: 章节索引
        """
        if not self.chapters or index < 0 or index >= len(self.chapters):
            return
        
        self.current_chapter_index = index
        chapter = self.chapters[index]
        
        self.chapter_title_label.configure(text=f"第{chapter.index}章 {chapter.title}")
        
        self.content_text.config(state=tk.NORMAL)
        self.content_text.delete('1.0', tk.END)
        self.content_text.insert('1.0', chapter.content)
        self.content_text.config(state=tk.DISABLED)
        
        self.chapter_listbox.selection_clear(0, tk.END)
        self.chapter_listbox.selection_set(index)
        self.chapter_listbox.see(index)
        
        self._update_status()
    
    def _update_status(self):
        """
        更新状态栏
        """
        if self.chapters:
            total = len(self.chapters)
            current = self.current_chapter_index + 1
            self.chapter_info_label.configure(text=f"{current}/{total}")
        else:
            self.chapter_info_label.configure(text="0/0")
    
    def _prev_chapter(self):
        """
        上一章
        """
        if self.current_chapter_index > 0:
            self._display_chapter(self.current_chapter_index - 1)
    
    def _next_chapter(self):
        """
        下一章
        """
        if self.chapters and self.current_chapter_index < len(self.chapters) - 1:
            self._display_chapter(self.current_chapter_index + 1)
    
    def _on_chapter_select(self, event):
        """
        章节选择事件处理
        """
        selection = self.chapter_listbox.curselection()
        if selection:
            index = selection[0]
            self._display_chapter(index)
    
    def _on_chapter_double_click(self, event):
        """
        章节双击事件处理
        """
        self._on_chapter_select(event)
    
    def _scroll_to_top(self):
        """
        返回顶部
        """
        self.content_text.see('1.0')
    
    def _switch_theme(self, theme_key: str):
        """
        切换主题
        
        Args:
            theme_key: 主题键名
        """
        self.current_theme = theme_key
        theme = ThemeManager.THEMES.get(theme_key, {})
        
        bg = theme.get('bg', '#FFFFFF')
        fg = theme.get('fg', '#000000')
        list_bg = theme.get('list_bg', '#F0F0F0')
        select_bg = theme.get('select_bg', '#E0E0E0')
        
        self.configure(bg=bg)
        self.content_text.configure(bg=bg, fg=fg)
        self.chapter_listbox.configure(bg=list_bg, fg=fg, selectbackground=select_bg)
        
        self.theme_combo.set(ThemeManager.get_theme_display_name(theme_key))
    
    def _on_theme_selected(self, event):
        """
        主题选择事件处理
        """
        display_name = self.theme_combo.get()
        for key, value in ThemeManager.THEMES.items():
            if value.get('name') == display_name:
                self._switch_theme(key)
                break
    
    def _on_font_family_change(self, event=None):
        """
        字体改变事件处理
        
        Args:
            event: 事件对象
        """
        font_family = self.font_family_var.get()
        font_size = self.font_size_var.get()
        self.content_text.configure(font=(font_family, font_size))
    
    def _on_font_size_change(self):
        """
        字号改变事件处理
        """
        font_family = self.font_family_var.get()
        font_size = self.font_size_var.get()
        self.content_text.configure(font=(font_family, font_size))
    
    def _toggle_music(self):
        """
        切换音乐播放
        """
        if self.audio_player.is_playing:
            self.audio_player.stop()
            self.music_btn.configure(text="🎵 播放音乐")
        else:
            if not self.audio_player.music_file:
                messagebox.showwarning("提示", "未找到音乐文件，请导入！")
                return
            if self.audio_player.play():
                self.music_btn.configure(text="⏸ 暂停音乐")
            else:
                messagebox.showerror("错误", "无法播放音乐文件")
    
    def _select_music(self):
        """
        选择音乐文件
        """
        filepath = filedialog.askopenfilename(
            title="选择音乐文件",
            filetypes=[("音频文件", "*.wav *.mp3"), ("所有文件", "*.*")]
        )
        if filepath:
            if self.audio_player.load_file(filepath):
                messagebox.showinfo("成功", "音乐文件已加载")
            else:
                messagebox.showerror("错误", "无法加载音乐文件")
    
    def _load_default_music(self):
        """
        加载默认音乐
        """
        music_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'music')
        if os.path.exists(music_dir):
            music_files = [f for f in os.listdir(music_dir) if f.endswith(('.wav', '.mp3'))]
            if music_files:
                self.audio_player.load_file(os.path.join(music_dir, music_files[0]))
    
    def _toggle_local_tts(self):
        """
        切换本地TTS朗读状态
        """
        if not self.tts_engine:
            messagebox.showwarning("提示", "TTS功能不可用")
            return
        
        if self._is_tts_reading:
            self._stop_tts()
        else:
            self._start_tts(use_local=True)
    
    def _toggle_cloud_tts(self):
        """
        切换云端TTS朗读状态
        """
        if not self.tts_engine:
            messagebox.showwarning("提示", "TTS功能不可用")
            return
        
        if not self.tts_engine.is_cloud_available():
            self._show_api_key_dialog()
            return
        
        if self._is_tts_reading:
            self._stop_tts()
        else:
            self._start_tts(use_local=False)
    
    def _show_api_key_dialog(self):
        """
        显示API密钥配置对话框
        """
        dialog = tk.Toplevel(self)
        dialog.title("配置Qwen-TTS API密钥")
        dialog.geometry("400x150")
        dialog.transient(self)
        dialog.grab_set()
        
        ttk.Label(dialog, text="请输入阿里云DashScope API密钥:").pack(pady=10)
        
        api_key_var = tk.StringVar(value=self.tts_engine.get_api_key() if self.tts_engine else '')
        entry = ttk.Entry(dialog, textvariable=api_key_var, width=50, show='*')
        entry.pack(pady=5)
        
        ttk.Label(dialog, text="获取密钥: https://help.aliyun.com/zh/model-studio/get-api-key", 
                  foreground='blue').pack(pady=5)
        
        def save_and_close():
            api_key = api_key_var.get().strip()
            if api_key and self.tts_engine:
                self.tts_engine.set_api_key(api_key)
                messagebox.showinfo("成功", "API密钥已保存")
            dialog.destroy()
        
        ttk.Button(dialog, text="保存", command=save_and_close).pack(pady=10)
    
    def _start_tts(self, use_local: bool = True):
        """
        开始朗读当前章节
        
        Args:
            use_local: 是否使用本地引擎
        """
        mode = "本地" if use_local else "云端"
        print(f"=== 开始{mode}朗读 ===")
        
        if not self.tts_engine:
            messagebox.showwarning("提示", "TTS功能不可用")
            return
        
        if use_local and not self.tts_engine.is_local_available():
            messagebox.showwarning("提示", "本地TTS引擎不可用，请检查Piper模型")
            return
        
        if not use_local and not self.tts_engine.is_cloud_available():
            self._show_api_key_dialog()
            return
        
        if not self.chapters or self.current_chapter_index >= len(self.chapters):
            return
        
        chapter = self.chapters[self.current_chapter_index]
        text = chapter.content
        
        if not text.strip():
            messagebox.showinfo("提示", "当前章节内容为空")
            return
        
        self._is_tts_reading = True
        self._tts_mode = 'local' if use_local else 'cloud'
        
        if use_local:
            self.local_tts_btn.configure(text="⏹ 停止")
            self.cloud_tts_btn.configure(state='disabled')
        else:
            self.cloud_tts_btn.configure(text="⏹ 停止")
            self.local_tts_btn.configure(state='disabled')
        
        if self.audio_player.is_playing:
            self.audio_player.lower_volume()
        
        self.status_bar.configure(text=f"正在朗读({mode}): 第{chapter.index}章 {chapter.title}")
        
        def on_progress(current, total):
            self.after(0, lambda: self.status_bar.configure(
                text=f"朗读进度({mode}): {current}/{total} 片段"
            ))
        
        def on_segment_start(segment_text):
            self.after(0, lambda: self._highlight_text(segment_text))
        
        self.tts_engine.set_progress_callback(on_progress)
        self.tts_engine.set_segment_start_callback(on_segment_start)
        
        voice = 'Cherry'
        if not use_local:
            voice_display = self.voice_combo.get()
            voice = voice_display.split(' ')[0]
        
        if use_local:
            self.tts_engine.read_local(text)
        else:
            self.tts_engine.read_cloud(text, voice)
        
        def check_reading():
            if self.tts_engine.is_reading():
                self.after(500, check_reading)
            else:
                self._stop_tts()
        
        self.after(500, check_reading)
    
    def _highlight_text(self, text):
        """
        高亮显示正在朗读的文本
        
        Args:
            text: 要高亮的文本
        """
        self.content_text.tag_remove('reading_highlight', '1.0', tk.END)
        
        search_text = text[:50] if len(text) > 50 else text
        pos = self.content_text.search(search_text, '1.0', tk.END)
        
        if pos:
            end_pos = f"{pos}+{len(text)}c"
            self.content_text.tag_add('reading_highlight', pos, end_pos)
            self.content_text.tag_config('reading_highlight', background='#FFEB3B', foreground='black')
            self.content_text.see(pos)
    
    def _stop_tts(self):
        """
        停止朗读
        """
        if self.tts_engine:
            self.tts_engine.stop()
        
        self._is_tts_reading = False
        self.local_tts_btn.configure(text="📖 本地朗读", state='normal')
        self.cloud_tts_btn.configure(text="☁云端朗读", state='normal')
        
        if self.audio_player.is_playing:
            self.audio_player.restore_volume()
        
        self._update_status()
    
    def _play_audio_data(self, audio_data: bytes):
        """
        播放音频数据
        
        Args:
            audio_data: WAV格式音频数据
        """
        try:
            with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as f:
                temp_path = f.name
                f.write(audio_data)
            
            import winsound
            winsound.PlaySound(temp_path, winsound.SND_FILENAME)
            
            try:
                os.unlink(temp_path)
            except Exception:
                pass
            
        except Exception as e:
            print(f"播放音频失败: {e}")
        
    def _load_theme(self):
        """
        加载主题设置
        """
        self._switch_theme(self.current_theme)
        
    def _save_progress(self):
        """
        保存阅读进度
        """
        progress = {
            'chapter_index': self.current_chapter_index,
            'theme': self.current_theme,
            'font_size': self.font_size_var.get()
        }
        try:
            with open(self.progress_file, 'w', encoding='utf-8') as f:
                json.dump(progress, f, ensure_ascii=False)
        except Exception:
            pass
            
    def _load_progress(self):
        """
        加载阅读进度
        """
        try:
            if os.path.exists(self.progress_file):
                with open(self.progress_file, 'r', encoding='utf-8') as f:
                    progress = json.load(f)
                
                self.current_chapter_index = progress.get('chapter_index', 0)
                self.current_theme = progress.get('theme', 'eye-green')
                font_size = progress.get('font_size', 14)
                self.font_size_var.set(font_size)
                
                if self.chapters:
                    if self.current_chapter_index >= len(self.chapters):
                        self.current_chapter_index = 0
                    self._display_chapter(self.current_chapter_index)
        except Exception:
            pass
            
    def _open_directory(self):
        """
        打开目录选择对话框
        """
        from tkinter import filedialog
        directory = filedialog.askdirectory(title="选择小说目录")
        if directory:
            self.load_from_directory(directory)
            
    def _show_about(self):
        """
        显示关于对话框
        """
        messagebox.showinfo(
            "关于",
            "轻阅时光 电子书阅读器\n\n"
            "作者: 郭晓磊\n"
            "版本: 1.0.0\n\n"
            "功能特性:\n"
            "- 目录导航和翻页\n"
            "- 自定义背景音乐\n"
            "- 阅读文字高亮\n"
            "- 多种护眼主题\n"
            "- 多种音色阅读\n"
            "- 阅读进度记忆"
        )
        
    def _on_close(self):
        """
        窗口关闭事件处理
        """
        self.audio_player.stop()
        self._stop_tts()
        self._save_progress()
        self.destroy()


def main():
    """
    主函数入口
    """
    app = NovelReader()
    
    if getattr(sys, 'frozen', False):
        base_path = sys._MEIPASS
    else:
        base_path = os.path.dirname(os.path.abspath(__file__))
    
    data_dir = os.path.join(base_path, 'output')
    if os.path.exists(data_dir):
        app.load_from_directory(data_dir)
    
    app.mainloop()


if __name__ == '__main__':
    main()
