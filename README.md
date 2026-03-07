# 小说阅读器项目

基于Python的桌面小说阅读器应用，支持章节导航、主题切换、背景音乐、智能朗读等功能。

## 项目结构

```
<<<<<<< HEAD
LiteReader
=======
LiteReader/
>>>>>>> 6d859e9a8a25684881fe39c2a6471c12110ee65c
├── reader_app.py          # 主应用程序入口
├── tts_engine.py          # TTS语音合成引擎
├── README.md              # 项目说明文档
├── requirements.txt       # Python依赖包列表
├── .gitignore            # Git忽略文件配置
├── config/               # 配置文件目录
│   ├── tts_config.json   # TTS配置文件
│   └── .reader_progress.json # 阅读进度文件
├── cache/                # 缓存目录
│   └── audio_cache/      # 音频缓存目录
├── crawler/              # 爬虫模块目录
│   ├── __init__.py       # 包初始化文件
│   ├── config.py         # 爬虫配置文件
│   ├── crawler.py        # 小说爬虫主程序
│   └── utils.py          # 爬虫工具函数
├── output/               # 输出目录（小说文件）
└── tts_models/           # TTS模型文件目录
```

## 功能特性

### 1. 阅读功能（核心功能）
- 支持目录导航
- 支持翻页阅读
- 多种护眼主题（护眼绿、深色模式、羊皮纸、雪白）
- 阅读进度记忆
- 文本搜索功能

### 2. 语音朗读（特色功能）
- 本地TTS引擎（Piper，免费离线）
- 云端TTS引擎（Qwen-TTS，需API密钥）
- 支持多种音色：
  - Cherry（女声）
  - Ethan（男声）
  - Chelsie（女声）
  - Serena（女声）
  - Dylan（北京话）
  - Jada（上海话）
  - Sunny（四川话）
- 朗读时文本高亮显示
- 背景音乐与朗读音量自动调节

### 3. 背景音乐（特色功能）
- 支持WAV和MP3格式
- 音量调节
- 播放/暂停控制

### 4. 界面定制（特色功能）
- 字号调节（10-24）
- 字体调节（默认微软雅黑）
- 主题切换
- 响应式布局

### 5. 小说爬虫（配套模块）
- 支持多线程并发爬取
- 自动解析章节内容
- 进度保存与断点续传
- 支持自定义选择器配置
- 智能重试机制
- 详细的爬取日志

## 安装依赖

```bash
pip install -r requirements.txt
```

主要依赖：
- `piper-tts` - 本地TTS引擎
- `dashscope` - 阿里云Qwen-TTS API
- `pygame` - 音频播放
- `requests` - 网络请求
- `tkinter` - GUI界面（Python内置）

## 使用方法

### 启动应用

```bash
python reader_app.py
```

### 使用小说爬虫

```bash
python crawler/crawler.py
```

爬虫功能：
- 自动从指定网站爬取小说章节
- 支持断点续传
- 保存爬取进度到配置文件
- 章节文件保存到output目录

### 配置云端TTS

1. 点击"☁️ 云端朗读"按钮
2. 在弹出的对话框中输入阿里云DashScope API密钥
3. 获取密钥：https://help.aliyun.com/zh/model-studio/get-api-key

### 加载小说

1. 点击"文件" -> "打开目录"
2. 选择包含小说章节文件的目录
3. 章节文件命名格式：`序号_章节标题.txt`

### 使用朗读功能

1. 选择要朗读的章节
2. 选择音色（云端TTS）
3. 点击"📖 本地朗读"或"☁️ 云端朗读"按钮
4. 朗读时会自动高亮当前文本
5. 背景音乐音量会自动降低

## 配置文件

### tts_config.json

```json
{
  "qwen_api_key": "your-api-key-here",
  "default_voice": "Cherry"
}
```

### .reader_progress.json

```json
{
  "chapter_index": 0,
  "theme": "eye-green",
  "font_size": 14
}
```

## 注意事项

1. 本地TTS需要下载Piper模型文件
2. 云端TTS需要有效的API密钥
3. 背景音乐文件需放在项目目录或指定路径
4. 章节文件编码建议使用UTF-8
5. debug.log文件由系统使用，不建议手动删除

## 开发说明

### 代码规范

- 所有函数需添加函数级注释
- 使用类型提示（Type Hints）
- 遵循PEP 8代码风格
- 使用中文注释

### 目录规范

- `config/` - 配置文件
  - `tts_config.json` - TTS配置
  - `.reader_progress.json` - 阅读进度
- `cache/` - 缓存文件
  - `audio_cache/` - 音频缓存
- `crawler/` - 爬虫模块
  - `__init__.py` - 包初始化文件
  - `config.py` - 爬虫配置
  - `crawler.py` - 爬虫主程序
  - `utils.py` - 爬虫工具函数

## 版本历史

### v1.0.0
- 重构项目目录结构
- 将爬虫工具函数整合到 crawler 模块
- 移除冗余的 tests、utils 目录
- 修复模块导入路径问题
- 更新 README 文档

### v0.2.0
- 更新requirements.txt，添加所有必要的依赖包
- 完善README文档，补充爬虫模块说明

### v0.1.0
- 修复音频缓存目录创建失败的问题
- 修复朗读时文本高亮功能
- 实现背景音乐和朗读音量自动调节
- 更新Qwen-TTS音色列表，使用官方支持的音色
- 优化项目目录结构，符合代码文件规范

### v0.0.1
- 基础阅读功能
- 本地和云端TTS支持
- 背景音乐播放
- 主题切换
- 文本搜索
- 音量自动调节

## 许可证

本项目仅供学习交流使用。
