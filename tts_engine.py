"""
智能朗读引擎模块

提供本地Piper TTS和云端Qwen-TTS两种语音朗读方案。
"""

import os
import sys
import re
import json
import threading
import tempfile
import time
import wave
import io
import hashlib
import requests
from typing import List, Dict, Optional, Tuple, Callable
from dataclasses import dataclass
from enum import Enum
from collections import deque


AUDIO_CACHE_DIR = 'cache/audio_cache'
CONFIG_FILE = 'config/tts_config.json'

QWEN_VOICES = {
    'Cherry': 'Cherry (女声)',
    'Ethan': 'Ethan (男声)',
    'Chelsie': 'Chelsie (女声)',
    'Serena': 'Serena (女声)',
    'Dylan': 'Dylan (北京话)',
    'Jada': 'Jada (上海话)',
    'Sunny': 'Sunny (四川话)',
}


def load_config() -> Dict:
    """加载配置文件"""
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    return {'qwen_api_key': '', 'default_voice': 'Cherry'}


def save_config(config: Dict):
    """保存配置文件"""
    with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
        json.dump(config, f, ensure_ascii=False, indent=2)


class PiperTTS:
    """
    Piper本地TTS引擎
    
    免费离线语音合成，单一音色。
    """
    
    MODEL_NAME = "zh_CN-huayan-medium"
    BASE_LENGTH_SCALE = 1.3
    
    def __init__(self, model_dir: Optional[str] = None):
        self.model_dir = model_dir or self._get_model_dir()
        self._voice = None
        self._is_available = False
        self._init_engine()
    
    def _get_model_dir(self) -> str:
        if getattr(sys, 'frozen', False):
            base = os.path.dirname(sys.executable)
        else:
            base = os.path.dirname(os.path.abspath(__file__))
        return os.path.join(base, 'tts_models')
    
    def _init_engine(self):
        espeak_path = self._setup_espeak()
        if not espeak_path:
            print("警告: 未找到espeak-ng数据目录，Piper可能无法正常工作")
        
        try:
            from piper import PiperVoice
            model_path = os.path.join(self.model_dir, f"{self.MODEL_NAME}.onnx")
            
            if not os.path.exists(model_path):
                print(f"警告: 模型文件不存在: {model_path}")
                return
            
            print(f"加载Piper模型: {model_path}")
            self._voice = PiperVoice.load(model_path)
            self._is_available = True
            print("Piper TTS引擎初始化成功!")
            
        except Exception as e:
            print(f"Piper初始化失败: {e}")
            self._is_available = False
    
    def _setup_espeak(self) -> Optional[str]:
        possible_paths = [
            r"C:\Program Files\eSpeak NG\espeak-ng-data",
            r"C:\Program Files (x86)\eSpeak NG\espeak-ng-data",
            os.path.join(os.environ.get('LOCALAPPDATA', ''), 'eSpeak NG', 'espeak-ng-data'),
        ]
        
        for path in possible_paths:
            if os.path.exists(path):
                os.environ['ESPEAK_DATA_PATH'] = path
                return path
        return None
    
    def is_available(self) -> bool:
        return self._is_available
    
    def synthesize(self, text: str) -> Optional[bytes]:
        if not self._is_available or not self._voice:
            return None
        
        try:
            from piper.config import SynthesisConfig
            
            syn_config = SynthesisConfig(
                speaker_id=0,
                length_scale=self.BASE_LENGTH_SCALE,
                noise_scale=0.667,
                noise_w_scale=0.8,
            )
            
            audio_chunks = list(self._voice.synthesize(text, syn_config=syn_config))
            
            if not audio_chunks:
                return None
            
            chunk = audio_chunks[0]
            sample_rate = chunk.sample_rate if hasattr(chunk, 'sample_rate') else 22050
            
            if hasattr(chunk, 'audio_int16_bytes'):
                raw_audio = chunk.audio_int16_bytes
                return self._create_wav_from_raw(raw_audio, sample_rate)
            
            return None
            
        except Exception as e:
            print(f"语音合成失败: {e}")
            return None
    
    def _create_wav_from_raw(self, raw_audio: bytes, sample_rate: int = 22050) -> bytes:
        buffer = io.BytesIO()
        with wave.open(buffer, 'wb') as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(sample_rate)
            wav_file.writeframes(raw_audio)
        return buffer.getvalue()


class QwenTTS:
    """
    Qwen云端TTS引擎
    
    高质量多音色语音合成，需要API密钥。
    """
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key
        self._is_available = False
        self._init_cache()
        self._init_engine()
    
    def _init_cache(self):
        if not os.path.exists(AUDIO_CACHE_DIR):
            os.makedirs(AUDIO_CACHE_DIR)
    
    def _init_engine(self):
        if not self.api_key:
            self._is_available = False
            return
        
        try:
            import dashscope
            dashscope.base_http_api_url = 'https://dashscope.aliyuncs.com/api/v1'
            self._is_available = True
            print("Qwen-TTS引擎初始化成功!")
        except ImportError:
            print("警告: dashscope未安装，Qwen-TTS不可用")
            self._is_available = False
    
    def set_api_key(self, api_key: str):
        self.api_key = api_key
        self._init_engine()
    
    def is_available(self) -> bool:
        return self._is_available and bool(self.api_key)
    
    def synthesize(self, text: str, voice: str = 'Cherry') -> Optional[bytes]:
        if not self._is_available or not self.api_key:
            return None
        
        cached_audio = self._load_from_cache(text, voice)
        if cached_audio:
            return cached_audio
        
        try:
            import dashscope
            
            response = dashscope.MultiModalConversation.call(
                model='qwen3-tts-flash',
                api_key=self.api_key,
                text=text,
                voice=voice
            )
            
            if response.status_code == 200:
                audio_info = response.output.audio
                if isinstance(audio_info, dict):
                    audio_url = audio_info.get('url', '')
                else:
                    audio_url = audio_info.url if hasattr(audio_info, 'url') else str(audio_info)
                
                if audio_url:
                    audio_data = self._download_audio(audio_url)
                    if audio_data:
                        self._save_to_cache(text, voice, audio_data)
                    return audio_data
            
            return None
            
        except Exception as e:
            print(f"Qwen-TTS合成失败: {e}")
            return None
    
    def _get_cache_key(self, text: str, voice: str) -> str:
        text_hash = hashlib.md5(f"{voice}_{text}".encode()).hexdigest()
        return f"{voice}_{text_hash}.wav"
    
    def _get_cache_path(self, text: str, voice: str) -> str:
        return os.path.join(AUDIO_CACHE_DIR, self._get_cache_key(text, voice))
    
    def _load_from_cache(self, text: str, voice: str) -> Optional[bytes]:
        cache_path = self._get_cache_path(text, voice)
        if os.path.exists(cache_path):
            with open(cache_path, 'rb') as f:
                return f.read()
        return None
    
    def _save_to_cache(self, text: str, voice: str, audio_data: bytes):
        cache_path = self._get_cache_path(text, voice)
        cache_dir = os.path.dirname(cache_path)
        if not os.path.exists(cache_dir):
            os.makedirs(cache_dir, exist_ok=True)
        with open(cache_path, 'wb') as f:
            f.write(audio_data)
    
    def _download_audio(self, url: str, max_retries: int = 3) -> Optional[bytes]:
        """
        下载音频文件
        
        Args:
            url: 音频文件URL
            max_retries: 最大重试次数
            
        Returns:
            Optional[bytes]: 音频数据，失败返回None
        """
        for attempt in range(max_retries):
            try:
                response = requests.get(url, timeout=60)
                response.raise_for_status()
                return response.content
            except requests.exceptions.Timeout:
                print(f"下载音频超时，第 {attempt + 1}/{max_retries} 次重试...")
                if attempt < max_retries - 1:
                    time.sleep(1)
            except requests.exceptions.RequestException as e:
                print(f"下载音频失败: {e}")
                return None
        
        print(f"下载音频失败: 已重试 {max_retries} 次")
        return None


class SimpleTextSplitter:
    """
    简单文本分割器
    
    将长文本按句子分割成适合TTS处理的小片段。
    """
    
    MAX_SEGMENT_LENGTH = 150
    
    def split(self, text: str) -> List[str]:
        result = []
        current = ""
        i = 0
        
        while i < len(text):
            char = text[i]
            current += char
            
            if char in '。！？':
                if i + 1 < len(text) and text[i + 1] in '"」』"':
                    current += text[i + 1]
                    i += 1
                
                if current.strip():
                    result.append(current.strip())
                current = ""
            
            elif len(current) >= self.MAX_SEGMENT_LENGTH:
                if char in '，、；':
                    if current.strip():
                        result.append(current.strip())
                    current = ""
            
            i += 1
        
        if current.strip():
            result.append(current.strip())
        
        return result


class TTSEngine:
    """
    TTS引擎管理器
    
    统一管理本地和云端TTS引擎。
    """
    
    def __init__(self):
        self.config = load_config()
        self.piper = PiperTTS()
        self.qwen = QwenTTS(self.config.get('qwen_api_key', ''))
        self.splitter = SimpleTextSplitter()
        
        self._is_reading = False
        self._stop_flag = False
        self._current_thread: Optional[threading.Thread] = None
        self._on_progress: Optional[Callable[[int, int], None]] = None
        self._on_segment_start: Optional[Callable[[str], None]] = None
    
    def is_local_available(self) -> bool:
        return self.piper.is_available()
    
    def is_cloud_available(self) -> bool:
        return self.qwen.is_available()
    
    def set_api_key(self, api_key: str):
        self.config['qwen_api_key'] = api_key
        save_config(self.config)
        self.qwen.set_api_key(api_key)
    
    def get_api_key(self) -> str:
        return self.config.get('qwen_api_key', '')
    
    def set_progress_callback(self, callback: Callable[[int, int], None]):
        self._on_progress = callback
    
    def set_segment_start_callback(self, callback: Callable[[str], None]):
        self._on_segment_start = callback
    
    def read_local(self, text: str):
        self._read(text, use_local=True)
    
    def read_cloud(self, text: str, voice: str = 'Cherry'):
        self._read(text, use_local=False, voice=voice)
    
    def _read(self, text: str, use_local: bool = True, voice: str = 'Cherry'):
        self._stop_flag = False
        self._is_reading = True
        
        self._current_thread = threading.Thread(
            target=self._read_thread,
            args=(text, use_local, voice),
            daemon=False
        )
        self._current_thread.start()
    
    def _read_thread(self, text: str, use_local: bool, voice: str):
        segments = self.splitter.split(text)
        total = len(segments)
        
        for i, segment in enumerate(segments):
            if self._stop_flag:
                break
            
            if self._on_progress:
                self._on_progress(i + 1, total)
            
            if self._on_segment_start:
                self._on_segment_start(segment)
            
            if use_local:
                audio = self.piper.synthesize(segment)
            else:
                audio = self.qwen.synthesize(segment, voice)
            
            if audio and not self._stop_flag:
                self._play_audio_sync(audio)
        
        self._is_reading = False
    
    def _play_audio_sync(self, audio_data: bytes):
        """
        同步播放音频数据
        
        Args:
            audio_data: WAV格式的音频数据
        """
        import tempfile
        
        with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as f:
            temp_path = f.name
            f.write(audio_data)
        
        try:
            import pygame
            if not pygame.mixer.get_init():
                try:
                    pygame.mixer.init()
                except pygame.error as e:
                    print(f"pygame初始化失败: {e}")
                    return
            
            pygame.mixer.music.load(temp_path)
            pygame.mixer.music.play()
            
            while pygame.mixer.music.get_busy():
                if self._stop_flag:
                    pygame.mixer.music.stop()
                    break
                time.sleep(0.05)
        except Exception as e:
            print(f"播放音频失败: {e}")
        finally:
            try:
                os.unlink(temp_path)
            except Exception:
                pass
    
    def stop(self):
        self._stop_flag = True
        self._is_reading = False
    
    def is_reading(self) -> bool:
        return self._is_reading
    
    def get_available_voices(self) -> Dict[str, str]:
        return QWEN_VOICES.copy()
