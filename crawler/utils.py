"""
蛊真人小说爬虫工具函数模块
提供HTTP请求、HTML解析、文本清理等通用功能
"""
import time
import random
import re
import logging
from typing import Optional, Tuple
import requests
from bs4 import BeautifulSoup
from .config import CrawlerConfig, LOG_FORMAT, LOG_DATE_FORMAT


def setup_logger(name: str = "crawler", level: int = logging.INFO) -> logging.Logger:
    """
    配置并返回日志记录器
    
    Args:
        name: 日志记录器名称
        level: 日志级别
        
    Returns:
        logging.Logger: 配置好的日志记录器
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    if not logger.handlers:
        console_handler = logging.StreamHandler()
        console_handler.setLevel(level)
        formatter = logging.Formatter(LOG_FORMAT, LOG_DATE_FORMAT)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
    
    return logger


logger = setup_logger()


def random_delay(delay_range: Tuple[float, float] = (0.5, 1.0)) -> None:
    """
    随机延迟，避免请求过于频繁
    
    Args:
        delay_range: 延迟时间范围(最小值, 最大值)，单位秒
    """
    delay = random.uniform(delay_range[0], delay_range[1])
    time.sleep(delay)


def fetch_url(
    url: str, 
    config: CrawlerConfig, 
    retry_count: int = 0
) -> Optional[requests.Response]:
    """
    发送HTTP请求获取页面内容，支持重试机制
    
    Args:
        url: 目标URL
        config: 爬虫配置对象
        retry_count: 当前重试次数
        
    Returns:
        Optional[requests.Response]: 响应对象，失败返回None
    """
    try:
        response = requests.get(
            url, 
            headers=config.headers, 
            timeout=config.timeout
        )
        response.encoding = response.apparent_encoding
        return response
    except requests.exceptions.Timeout:
        logger.warning(f"请求超时: {url}")
        if retry_count < config.max_retries:
            logger.info(f"重试第{retry_count + 1}次...")
            time.sleep(2)
            return fetch_url(url, config, retry_count + 1)
        logger.error(f"请求失败，已达最大重试次数: {url}")
        return None
    except requests.exceptions.ConnectionError as e:
        logger.warning(f"连接错误: {url}, 错误: {e}")
        if retry_count < config.max_retries:
            logger.info(f"等待5秒后重试第{retry_count + 1}次...")
            time.sleep(5)
            return fetch_url(url, config, retry_count + 1)
        logger.error(f"连接失败，已达最大重试次数: {url}")
        return None
    except requests.exceptions.RequestException as e:
        logger.error(f"请求异常: {url}, 错误: {e}")
        return None


def parse_html(html_content: str, parser: str = "lxml") -> BeautifulSoup:
    """
    解析HTML内容
    
    Args:
        html_content: HTML字符串
        parser: 解析器类型，默认lxml
        
    Returns:
        BeautifulSoup: 解析后的BeautifulSoup对象
    """
    return BeautifulSoup(html_content, parser)


def clean_text(text: str) -> str:
    """
    清理文本内容，去除多余空白和特殊字符
    
    Args:
        text: 原始文本
        
    Returns:
        str: 清理后的文本
    """
    if not text:
        return ""
    
    lines = text.split('\n')
    cleaned_lines = []
    
    for line in lines:
        line = line.strip()
        line = line.replace('\r', '')
        line = line.replace('\t', '    ')
        if line:
            cleaned_lines.append(line)
    
    return '\n'.join(cleaned_lines)


def clean_content(content: str) -> str:
    """
    清理章节内容，去除广告和无关内容
    
    Args:
        content: 原始章节内容
        
    Returns:
        str: 清理后的章节内容
    """
    if not content:
        return ""
    
    ad_patterns = [
        "本章未完，点击下一页继续阅读",
        "请记住本书首发域名：",
        "手机用户请浏览",
        "百度搜索",
        "无弹窗",
        "笔趣阁",
    ]
    
    lines = content.split('\n')
    cleaned_lines = []
    
    for line in lines:
        line = line.strip()
        skip = False
        for pattern in ad_patterns:
            if pattern in line and len(line) < 50:
                skip = True
                break
        if re.match(r'^第\(\d+/\d+\)页$', line):
            skip = True
        if line.startswith('www.') and len(line) < 30:
            skip = True
        if not skip and line:
            cleaned_lines.append(line)
    
    return '\n'.join(cleaned_lines)


def sanitize_filename(filename: str) -> str:
    """
    清理文件名，移除非法字符
    
    Args:
        filename: 原始文件名
        
    Returns:
        str: 合法的文件名
    """
    illegal_chars = ['<', '>', ':', '"', '/', '\\', '|', '?', '*']
    for char in illegal_chars:
        filename = filename.replace(char, '_')
    return filename.strip()
