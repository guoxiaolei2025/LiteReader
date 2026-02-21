"""
蛊真人小说爬虫主程序
用于爬取矛盾中文网上的《蛊真人》小说全文
"""
import os
import json
import re
import signal
import sys
from dataclasses import dataclass, asdict
from typing import List, Dict, Optional, Tuple
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

from .config import CrawlerConfig, SelectorConfig, BOOK_INFO, PROGRESS_FILE
from .utils import (
    fetch_url, parse_html, clean_content, clean_text, 
    sanitize_filename, random_delay, logger, setup_logger
)
from bs4 import BeautifulSoup


@dataclass
class ChapterInfo:
    """
    章节信息数据类
    
    Attributes:
        chapter_id: 章节ID
        title: 章节标题
        url: 章节URL
        index: 章节序号
        is_multi_page: 是否多页章节
        page_count: 页数
    """
    chapter_id: str
    title: str
    url: str
    index: int
    is_multi_page: bool = False
    page_count: int = 1


class ProgressManager:
    """
    进度管理器
    负责记录和管理爬取进度，支持断点续爬
    """
    
    def __init__(self, progress_file: str = PROGRESS_FILE):
        """
        初始化进度管理器
        
        Args:
            progress_file: 进度文件路径
        """
        self.progress_file = progress_file
        self.progress_data = self._load_progress()
        self._lock = threading.Lock()
    
    def _load_progress(self) -> Dict:
        """
        加载进度文件
        
        Returns:
            Dict: 进度数据字典
        """
        if os.path.exists(self.progress_file):
            try:
                with open(self.progress_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError) as e:
                logger.warning(f"加载进度文件失败: {e}，将创建新进度文件")
        
        return {
            "book_name": BOOK_INFO["name"],
            "total_chapters": BOOK_INFO["total_chapters"],
            "completed_chapters": [],
            "last_updated": None,
            "status": "in_progress"
        }
    
    def save_progress(self) -> None:
        """
        保存进度到文件
        """
        with self._lock:
            self.progress_data["last_updated"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            try:
                with open(self.progress_file, 'w', encoding='utf-8') as f:
                    json.dump(self.progress_data, f, ensure_ascii=False, indent=2)
            except IOError as e:
                logger.error(f"保存进度文件失败: {e}")
    
    def mark_chapter_completed(self, chapter: ChapterInfo) -> None:
        """
        标记章节已完成
        
        Args:
            chapter: 章节信息对象
        """
        with self._lock:
            completed_info = {
                "chapter_id": chapter.chapter_id,
                "title": chapter.title,
                "completed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            self.progress_data["completed_chapters"].append(completed_info)
        self.save_progress()
    
    def get_completed_chapter_ids(self) -> set:
        """
        获取已完成章节ID集合
        
        Returns:
            set: 已完成章节ID集合
        """
        return {c["chapter_id"] for c in self.progress_data["completed_chapters"]}
    
    def get_pending_chapters(self, all_chapters: List[ChapterInfo]) -> List[ChapterInfo]:
        """
        获取待爬取的章节列表
        
        Args:
            all_chapters: 所有章节列表
            
        Returns:
            List[ChapterInfo]: 待爬取章节列表
        """
        completed_ids = self.get_completed_chapter_ids()
        return [c for c in all_chapters if c.chapter_id not in completed_ids]
    
    def get_progress_count(self) -> int:
        """
        获取已完成章节数量
        
        Returns:
            int: 已完成章节数量
        """
        return len(self.progress_data["completed_chapters"])
    
    def set_status(self, status: str) -> None:
        """
        设置爬取状态
        
        Args:
            status: 状态字符串
        """
        with self._lock:
            self.progress_data["status"] = status
        self.save_progress()


class CatalogParser:
    """
    目录解析器
    负责解析目录页，获取所有章节链接
    """
    
    def __init__(self, config: CrawlerConfig, selector: SelectorConfig):
        """
        初始化目录解析器
        
        Args:
            config: 爬虫配置对象
            selector: 选择器配置对象
        """
        self.config = config
        self.selector = selector
        self.base_url = config.base_url
    
    def get_total_pages(self) -> int:
        """
        获取目录总页数
        
        Returns:
            int: 总页数
        """
        response = fetch_url(self.base_url, self.config)
        if not response:
            logger.error("无法获取目录首页")
            return 1
        
        soup = parse_html(response.text)
        
        page_links = soup.select(self.selector.pagination)
        max_page = 1
        for link in page_links:
            href = link.get('href', '')
            match = re.search(r'index_(\d+)\.html', href)
            if match:
                page_num = int(match.group(1))
                max_page = max(max_page, page_num)
        
        logger.info(f"检测到目录总页数: {max_page}")
        return max_page
    
    def parse_catalog_page(self, page_num: int) -> List[ChapterInfo]:
        """
        解析单页目录
        
        Args:
            page_num: 页码
            
        Returns:
            List[ChapterInfo]: 章节信息列表
        """
        if page_num == 1:
            url = self.base_url
        else:
            url = f"{self.base_url}index_{page_num}.html"
        
        response = fetch_url(url, self.config)
        if not response:
            logger.warning(f"无法获取目录页: {url}")
            return []
        
        soup = parse_html(response.text)
        chapter_links = soup.select(self.selector.chapter_list)
        
        chapters = []
        for link in chapter_links:
            href = link.get('href', '')
            title = link.get_text(strip=True)
            
            if href and title:
                chapter_id_match = re.search(r'/(\d+)\.html', href)
                if chapter_id_match:
                    chapter_id = chapter_id_match.group(1)
                    full_url = f"https://www.mdzw.com{href}" if href.startswith('/') else href
                    
                    chapters.append(ChapterInfo(
                        chapter_id=chapter_id,
                        title=title,
                        url=full_url,
                        index=0
                    ))
        
        return chapters
    
    def get_all_chapters(self) -> List[ChapterInfo]:
        """
        获取所有章节信息
        
        Returns:
            List[ChapterInfo]: 所有章节信息列表
        """
        total_pages = self.get_total_pages()
        all_chapters = []
        
        for page_num in range(1, total_pages + 1):
            logger.info(f"正在解析目录页 {page_num}/{total_pages}")
            chapters = self.parse_catalog_page(page_num)
            all_chapters.extend(chapters)
            random_delay(self.config.request_delay)
        
        for idx, chapter in enumerate(all_chapters, start=1):
            chapter.index = idx
        
        logger.info(f"共获取 {len(all_chapters)} 个章节")
        return all_chapters


class ChapterFetcher:
    """
    章节内容获取器
    负责获取单个章节的完整内容
    """
    
    def __init__(self, config: CrawlerConfig, selector: SelectorConfig):
        """
        初始化章节获取器
        
        Args:
            config: 爬虫配置对象
            selector: 选择器配置对象
        """
        self.config = config
        self.selector = selector
    
    def fetch_chapter(self, chapter: ChapterInfo) -> Tuple[str, str]:
        """
        获取章节完整内容
        
        Args:
            chapter: 章节信息对象
            
        Returns:
            Tuple[str, str]: (章节标题, 章节内容)
        """
        response = fetch_url(chapter.url, self.config)
        if not response:
            logger.error(f"无法获取章节: {chapter.url}")
            return chapter.title, ""
        
        soup = parse_html(response.text)
        
        title_elem = soup.select_one(self.selector.chapter_title)
        title = title_elem.get_text(strip=True) if title_elem else chapter.title
        
        content_parts = []
        
        content_elem = soup.select_one(self.selector.chapter_content)
        if content_elem:
            content_parts.append(content_elem.get_text(separator='\n'))
        
        next_page_url = self._get_next_page_url(soup, chapter.url)
        page_count = 1
        
        while next_page_url:
            page_count += 1
            random_delay(self.config.request_delay)
            
            response = fetch_url(next_page_url, self.config)
            if not response:
                break
            
            soup = parse_html(response.text)
            content_elem = soup.select_one(self.selector.chapter_content)
            if content_elem:
                content_parts.append(content_elem.get_text(separator='\n'))
            
            next_page_url = self._get_next_page_url(soup, next_page_url)
        
        if page_count > 1:
            chapter.is_multi_page = True
            chapter.page_count = page_count
            logger.debug(f"章节 {chapter.index} 共 {page_count} 页")
        
        full_content = '\n'.join(content_parts)
        cleaned_content = clean_content(full_content)
        
        return title, cleaned_content
    
    def _get_next_page_url(self, soup: BeautifulSoup, current_url: str) -> Optional[str]:
        """
        获取下一页URL（同一章节的分页）
        
        Args:
            soup: BeautifulSoup对象
            current_url: 当前页面URL
            
        Returns:
            Optional[str]: 下一页URL，无则返回None
        """
        next_link = soup.select_one(self.selector.next_page)
        if next_link:
            href = next_link.get('href', '')
            if href:
                chapter_id_match = re.search(r'/(\d+)(?:_\d+)?\.html', current_url)
                if chapter_id_match:
                    current_chapter_id = chapter_id_match.group(1)
                    if f'{current_chapter_id}_' in href:
                        full_url = f"https://www.mdzw.com{href}" if href.startswith('/') else href
                        return full_url
        return None


class FileStorage:
    """
    文件存储器
    负责将章节内容保存到文件
    """
    
    def __init__(self, output_dir: str):
        """
        初始化文件存储器
        
        Args:
            output_dir: 输出目录路径
        """
        self.output_dir = output_dir
        self._ensure_output_dir()
    
    def _ensure_output_dir(self) -> None:
        """
        确保输出目录存在
        """
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)
            logger.info(f"创建输出目录: {self.output_dir}")
    
    def save_chapter(self, chapter: ChapterInfo, title: str, content: str) -> str:
        """
        保存章节到文件
        
        Args:
            chapter: 章节信息对象
            title: 章节标题
            content: 章节内容
            
        Returns:
            str: 保存的文件路径
        """
        safe_title = sanitize_filename(title)
        filename = f"{chapter.index:04d}_{safe_title}.txt"
        filepath = os.path.join(self.output_dir, filename)
        
        formatted_content = self._format_content(title, content)
        
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(formatted_content)
            return filepath
        except IOError as e:
            logger.error(f"保存文件失败: {filepath}, 错误: {e}")
            return ""
    
    def _format_content(self, title: str, content: str) -> str:
        """
        格式化章节内容
        
        Args:
            title: 章节标题
            content: 章节内容
            
        Returns:
            str: 格式化后的内容
        """
        return f"【章节标题】\n{title}\n\n【正文内容】\n{content}\n\n【本章完】\n"
    
    def merge_all_chapters(self, total_chapters: int) -> str:
        """
        合并所有章节为单文件
        
        Args:
            total_chapters: 总章节数
            
        Returns:
            str: 合并文件路径
        """
        merged_filename = f"{BOOK_INFO['name']}_完整版.txt"
        merged_filepath = os.path.join(self.output_dir, merged_filename)
        
        try:
            with open(merged_filepath, 'w', encoding='utf-8') as outfile:
                outfile.write(f"{BOOK_INFO['name']}\n")
                outfile.write(f"作者: {BOOK_INFO['author']}\n")
                outfile.write(f"状态: {BOOK_INFO['status']}\n")
                outfile.write(f"总章节数: {total_chapters}\n")
                outfile.write("=" * 50 + "\n\n")
                
                for i in range(1, total_chapters + 1):
                    pattern = f"{i:04d}_*.txt"
                    import glob
                    matching_files = glob.glob(os.path.join(self.output_dir, pattern))
                    
                    if matching_files:
                        with open(matching_files[0], 'r', encoding='utf-8') as infile:
                            outfile.write(infile.read())
                            outfile.write("\n" + "=" * 50 + "\n\n")
            
            logger.info(f"合并文件已创建: {merged_filepath}")
            return merged_filepath
        except IOError as e:
            logger.error(f"合并文件失败: {e}")
            return ""


class NovelCrawler:
    """
    小说爬虫主类
    整合所有模块，执行爬取任务
    """
    
    def __init__(self, config: CrawlerConfig = None):
        """
        初始化爬虫
        
        Args:
            config: 爬虫配置对象，为None时使用默认配置
        """
        self.config = config or CrawlerConfig()
        self.selector = SelectorConfig()
        self.progress_manager = ProgressManager()
        self.catalog_parser = CatalogParser(self.config, self.selector)
        self.chapter_fetcher = ChapterFetcher(self.config, self.selector)
        self.file_storage = FileStorage(self.config.get_absolute_output_dir())
        self._stop_flag = False
        self._setup_signal_handlers()
    
    def _setup_signal_handlers(self) -> None:
        """
        设置信号处理器，支持优雅退出
        """
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _signal_handler(self, signum, frame) -> None:
        """
        信号处理函数
        
        Args:
            signum: 信号编号
            frame: 当前栈帧
        """
        logger.info("收到中断信号，正在优雅退出...")
        self._stop_flag = True
        self.progress_manager.set_status("paused")
    
    def _fetch_single_chapter(self, chapter: ChapterInfo) -> bool:
        """
        爬取单个章节
        
        Args:
            chapter: 章节信息对象
            
        Returns:
            bool: 是否成功
        """
        if self._stop_flag:
            return False
        
        try:
            title, content = self.chapter_fetcher.fetch_chapter(chapter)
            
            if not content:
                logger.warning(f"章节 {chapter.index} 内容为空: {chapter.title}")
                return False
            
            filepath = self.file_storage.save_chapter(chapter, title, content)
            
            if filepath:
                self.progress_manager.mark_chapter_completed(chapter)
                logger.info(
                    f"第 {chapter.index}/{self.progress_manager.progress_data['total_chapters']} 章 "
                    f"完成: {title}"
                )
                return True
            return False
        except Exception as e:
            logger.error(f"爬取章节 {chapter.index} 时发生错误: {e}")
            return False
    
    def run(self, start_from: int = None, max_chapters: int = None) -> None:
        """
        运行爬虫
        
        Args:
            start_from: 从第几章开始（用于测试）
            max_chapters: 最多爬取多少章（用于测试）
        """
        logger.info(f"开始爬取《{BOOK_INFO['name']}》")
        logger.info(f"目标URL: {self.config.base_url}")
        
        all_chapters = self.catalog_parser.get_all_chapters()
        
        if not all_chapters:
            logger.error("未能获取任何章节信息")
            return
        
        pending_chapters = self.progress_manager.get_pending_chapters(all_chapters)
        
        if start_from is not None:
            pending_chapters = [c for c in pending_chapters if c.index >= start_from]
        
        if max_chapters is not None:
            pending_chapters = pending_chapters[:max_chapters]
        
        if not pending_chapters:
            logger.info("所有章节已爬取完成")
            self.progress_manager.set_status("completed")
            return
        
        completed_count = self.progress_manager.get_progress_count()
        total_count = len(all_chapters)
        logger.info(f"已完成: {completed_count}/{total_count} 章，待爬取: {len(pending_chapters)} 章")
        
        self.progress_manager.set_status("in_progress")
        
        success_count = 0
        fail_count = 0
        
        with ThreadPoolExecutor(max_workers=self.config.max_workers) as executor:
            futures = {
                executor.submit(self._fetch_single_chapter, chapter): chapter 
                for chapter in pending_chapters
            }
            
            for future in as_completed(futures):
                if self._stop_flag:
                    executor.shutdown(wait=False, cancel_futures=True)
                    break
                
                chapter = futures[future]
                try:
                    if future.result():
                        success_count += 1
                    else:
                        fail_count += 1
                except Exception as e:
                    logger.error(f"章节 {chapter.index} 执行异常: {e}")
                    fail_count += 1
                
                random_delay(self.config.request_delay)
        
        final_completed = self.progress_manager.get_progress_count()
        logger.info(f"爬取完成！本次成功: {success_count}, 失败: {fail_count}")
        logger.info(f"总进度: {final_completed}/{total_count}")
        
        if final_completed >= total_count:
            self.progress_manager.set_status("completed")
            logger.info("所有章节爬取完成！")
            self.file_storage.merge_all_chapters(total_count)


def main():
    """
    主函数入口
    """
    import argparse
    
    parser = argparse.ArgumentParser(description="蛊真人小说爬虫")
    parser.add_argument("--start", type=int, help="从第几章开始爬取")
    parser.add_argument("--max", type=int, help="最多爬取多少章")
    parser.add_argument("--workers", type=int, default=5, help="并发线程数")
    parser.add_argument("--delay", type=float, default=0.5, help="请求延迟(秒)")
    
    args = parser.parse_args()
    
    config = CrawlerConfig(
        max_workers=args.workers,
        request_delay=(args.delay, args.delay + 0.5)
    )
    
    crawler = NovelCrawler(config)
    crawler.run(start_from=args.start, max_chapters=args.max)


if __name__ == "__main__":
    main()
