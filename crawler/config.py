"""
蛊真人小说爬虫配置模块
定义爬虫的各项参数配置
"""
from dataclasses import dataclass
from typing import Dict, Tuple
import os


@dataclass
class CrawlerConfig:
    """
    爬虫配置类
    包含爬虫运行所需的所有配置参数
    
    Attributes:
        base_url: 目标小说目录页URL
        output_dir: 输出目录路径
        max_workers: 最大并发线程数
        request_delay: 请求延迟范围(最小值, 最大值)
        timeout: 请求超时时间(秒)
        max_retries: 最大重试次数
        headers: HTTP请求头
    """
    base_url: str = "https://www.mdzw.com/73/73917/"
    output_dir: str = "./output/蛊真人"
    max_workers: int = 5
    request_delay: Tuple[float, float] = (0.5, 1.0)
    timeout: int = 30
    max_retries: int = 3
    headers: Dict[str, str] = None
    
    def __post_init__(self):
        if self.headers is None:
            self.headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                "Accept-Encoding": "gzip, deflate",
                "Connection": "keep-alive"
            }
    
    def get_absolute_output_dir(self) -> str:
        """
        获取绝对输出目录路径
        
        Returns:
            str: 绝对路径形式的输出目录
        """
        return os.path.abspath(self.output_dir)


@dataclass
class SelectorConfig:
    """
    CSS选择器配置类
    定义用于解析HTML页面的CSS选择器
    
    Attributes:
        chapter_list: 章节列表选择器
        pagination: 分页链接选择器
        chapter_title: 章节标题选择器
        chapter_content: 章节内容选择器
        next_page: 下一页链接选择器
    """
    chapter_list: str = ".book_list2 li a"
    pagination: str = ".pagination .page-item a"
    chapter_title: str = "h1"
    chapter_content: str = "article"
    next_page: str = "#next1"


BOOK_INFO = {
    "name": "蛊真人",
    "author": "蛊真人",
    "status": "连载中",
    "total_chapters": 2388
}

PROGRESS_FILE = "progress.json"

LOG_FORMAT = "[%(asctime)s] %(levelname)s: %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
