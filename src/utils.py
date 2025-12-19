# src/utils.py
import logging
import sys
from datetime import datetime
import io


class UnicodeStreamHandler(logging.StreamHandler):
    """处理Unicode编码的日志处理器"""

    def emit(self, record):
        try:
            msg = self.format(record)
            # 尝试使用UTF-8编码，如果失败则使用GBK
            try:
                self.stream.write(msg + self.terminator)
            except UnicodeEncodeError:
                # 移除或替换无法编码的Unicode字符
                msg = msg.encode('utf-8', 'ignore').decode('utf-8')
                self.stream.write(msg + self.terminator)
            self.flush()
        except Exception:
            self.handleError(record)


def setup_logging():
    """配置日志系统"""
    # 创建自定义处理器
    handler = UnicodeStreamHandler(sys.stdout)

    # 设置格式
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    handler.setFormatter(formatter)

    # 配置根日志记录器
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)

    # 移除所有现有处理器
    for hdlr in root_logger.handlers[:]:
        root_logger.removeHandler(hdlr)

    # 添加我们的处理器
    root_logger.addHandler(handler)

    # 文件处理器（UTF-8编码）
    file_handler = logging.FileHandler(
        f'server_{datetime.now().strftime("%Y%m%d")}.log',
        encoding='utf-8'
    )
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)

    return logging.getLogger(__name__)


def print_banner():
    """打印启动横幅（使用ASCII字符）"""
    banner = """
╔══════════════════════════════════════════════════════════╗
║              TCP Server Management System v1.0           ║
║                    Purple Theme Control Center           ║
╚══════════════════════════════════════════════════════════╝
    """
    print(banner)
