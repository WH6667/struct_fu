# app.py
from src.utils import setup_logging, print_banner
from config import Config
from src.database import Database
from src.auth import AuthManager
from src.handlers import RequestHandler
from src.server import ReliableTCPServer
from src.ui_controller import UIController
import threading
import time

def main():
    # 设置日志
    logger = setup_logging()
    print_banner()
    
    # 加载配置
    config = Config()
    logger.info("✅ 配置加载成功")
    
    # 初始化数据库
    db = Database(config)
    logger.info("✅ 数据库初始化完成")
    
    # 初始化认证管理器
    auth = AuthManager(config, db)
    logger.info("✅ 认证系统初始化完成")
    
    # 初始化请求处理器
    handler = RequestHandler(auth, db)
    logger.info("✅ 请求处理器初始化完成")
    
    # 初始化服务器
    server = ReliableTCPServer(config, auth, handler, db)
    logger.info("✅ TCP服务器初始化完成")
    
    # 初始化UI控制器
    ui = UIController(config, server, auth, db)
    
    try:
        # 启动服务器（在新线程中）
        server_thread = threading.Thread(target=server.start, daemon=True)
        server_thread.start()
        
        logger.info("⏳ 正在启动服务器...")
        time.sleep(2)  # 给服务器一点启动时间
        
        # 启动UI界面
        ui.start_ui(ui_port=5000)
        
        logger.info("✨ 系统启动完成！")
        logger.info("🌐 控制面板: http://localhost:5000")
        logger.info("📡 服务器端口: 12245")
        logger.info("📝 按 Ctrl+C 停止系统")
        
        # 保持主线程运行
        while True:
            time.sleep(1)
            
    except KeyboardInterrupt:
        logger.info("\n\n🛑 接收到停止信号，正在关闭系统...")
        
        # 停止服务器
        if server.running:
            server.stop()
        
        logger.info("👋 系统已安全停止")
    except Exception as e:
        logger.error(f"❌ 系统运行错误: {e}")

if __name__ == "__main__":
    main()
