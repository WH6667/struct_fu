# src/server.py
import socket
import threading
import time
from datetime import datetime
import logging
import json

logger = logging.getLogger(__name__)

class ReliableTCPServer:
    def __init__(self, config, auth_manager, handler, database):
        self.config = config
        self.host = config.HOST
        self.port = config.PORT
        self.auth = auth_manager
        self.handler = handler
        self.db = database
        
        self.server_socket = None
        self.running = False
        self.clients = []
        self.lock = threading.Lock()
        
        # 统计信息
        self.stats = {
            'start_time': None,
            'total_connections': 0,
            'active_connections': 0,
            'total_requests': 0
        }
    
    def start(self):
        """启动服务器"""
        if not self._check_port():
            logger.error("❌ 端口被占用，无法启动服务器")
            return False
        
        try:
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.bind((self.host, self.port))
            self.server_socket.listen(20)  # 增加最大连接数
            self.server_socket.settimeout(1.0)
            
            self.running = True
            self.stats['start_time'] = datetime.now()
            
            logger.info("=" * 60)
            logger.info(f"🚀 TCP服务器成功启动！")
            logger.info(f"📍 监听地址: {self.host}:{self.port}")
            logger.info(f"⏰ 启动时间: {self.stats['start_time'].strftime('%Y-%m-%d %H:%M:%S')}")
            logger.info("=" * 60)
            
            # 启动统计信息更新线程
            stats_thread = threading.Thread(target=self._update_stats_thread, daemon=True)
            stats_thread.start()
            
            # 主循环
            while self.running:
                try:
                    client_socket, client_address = self.server_socket.accept()
                    
                    with self.lock:
                        self.stats['total_connections'] += 1
                        self.stats['active_connections'] += 1
                    
                    logger.info(f"✅ 新的客户端连接: {client_address}")
                    
                    # 处理客户端
                    client_thread = threading.Thread(
                        target=self._handle_client,
                        args=(client_socket, client_address),
                        daemon=True
                    )
                    client_thread.start()
                    
                    with self.lock:
                        self.clients.append({
                            'thread': client_thread,
                            'socket': client_socket,
                            'address': client_address,
                            'connected_at': datetime.now(),
                            'last_activity': datetime.now()
                        })
                        
                except socket.timeout:
                    continue
                except Exception as e:
                    logger.error(f"❌ 接受连接时出错: {e}")
                    time.sleep(1)
            
            return True
            
        except Exception as e:
            logger.error(f"❌ 启动服务器失败: {e}")
            return False
        finally:
            if not self.running:
                self._cleanup()
    
    def _check_port(self):
        """检查端口是否可用"""
        try:
            test_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            test_socket.settimeout(1)
            test_socket.bind((self.host, self.port))
            test_socket.close()
            return True
        except socket.error:
            return False
    
    def _handle_client(self, client_socket, client_address):
        """处理单个客户端连接"""
        client_id = f"{client_address[0]}:{client_address[1]}"
        client_info = None
        
        try:
            client_socket.settimeout(300.0)
            
            # 发送欢迎消息
            welcome_msg = {
                "code": self.handler.CODE_SUCCESS,
                "value": f"欢迎连接到题库服务器！\n你的客户端ID: {client_id}\n服务器时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            }
            client_socket.send(json.dumps(welcome_msg).encode('utf-8'))
            
            while True:
                data = client_socket.recv(4096)  # 增加缓冲区大小
                if not data:
                    logger.info(f"🔌 客户端 {client_id} 断开连接")
                    break
                
                with self.lock:
                    self.stats['total_requests'] += 1
                    
                    # 更新客户端最后活动时间
                    for client in self.clients:
                        if client['address'] == client_address:
                            client['last_activity'] = datetime.now()
                            client_info = client
                            break
                
                # 处理请求
                response = self.handler.handle_request(client_address, data)
                client_socket.send(response.encode('utf-8'))
                
        except socket.timeout:
            logger.warning(f"⏰ 客户端 {client_id} 连接超时")
        except ConnectionResetError:
            logger.info(f"🔌 客户端 {client_id} 强制断开连接")
        except Exception as e:
            logger.error(f"❌ 处理客户端 {client_id} 时出错: {e}")
        finally:
            try:
                client_socket.close()
            except:
                pass
            
            with self.lock:
                self.stats['active_connections'] -= 1
                
                # 从客户端列表中移除
                if client_info:
                    self.clients.remove(client_info)
                else:
                    # 如果没找到，尝试通过地址匹配
                    self.clients = [c for c in self.clients if c['address'] != client_address]
            
            logger.info(f"➖ 客户端 {client_id} 连接关闭")
    
    def _update_stats_thread(self):
        """定期更新统计信息的线程"""
        while self.running:
            time.sleep(60)  # 每分钟更新一次
            
            with self.lock:
                # 清理超时连接
                now = datetime.now()
                timeout_clients = [
                    c for c in self.clients 
                    if (now - c['last_activity']).seconds > 300  # 5分钟无活动
                ]
                
                for client in timeout_clients:
                    try:
                        client['socket'].close()
                    except:
                        pass
                    self.clients.remove(client)
                    self.stats['active_connections'] -= 1
                    logger.info(f"🕐 清理超时客户端: {client['address']}")
    
    def get_stats(self):
        """获取服务器统计信息"""
        with self.lock:
            uptime = None
            if self.stats['start_time']:
                uptime = datetime.now() - self.stats['start_time']
            
            active_clients_info = []
            for client in self.clients:
                active_clients_info.append({
                    'address': client['address'][0],
                    'port': client['address'][1],
                    'connected_at': client['connected_at'].strftime('%H:%M:%S'),
                    'last_activity': client['last_activity'].strftime('%H:%M:%S'),
                    'inactive_seconds': (datetime.now() - client['last_activity']).seconds
                })
            
            return {
                'running': self.running,
                'uptime': str(uptime) if uptime else None,
                'total_connections': self.stats['total_connections'],
                'active_connections': self.stats['active_connections'],
                'total_requests': self.stats['total_requests'],
                'active_clients': active_clients_info,
                'token_count': len(self.auth.tokens)
            }
    
    def stop(self):
        """停止服务器"""
        logger.info("🛑 正在停止服务器...")
        self.running = False
        
        # 断开所有客户端连接
        with self.lock:
            for client in self.clients:
                try:
                    client['socket'].close()
                except:
                    pass
        
        time.sleep(1)
        self._cleanup()
        logger.info("✅ 服务器已停止")
    
    def _cleanup(self):
        """清理资源"""
        if self.server_socket:
            try:
                self.server_socket.close()
            except:
                pass
