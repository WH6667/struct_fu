# src/ui_controller.py
from flask import Flask, render_template, jsonify, request
import threading
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

class UIController:
    def __init__(self, config, server, auth_manager, database):
        self.config = config
        self.server = server
        self.auth = auth_manager
        self.db = database
        
        self.app = Flask(__name__, 
                        static_folder='../static',
                        template_folder='../templates')
        
        self._setup_routes()
        self.flask_thread = None
    
    def _setup_routes(self):
        """设置Flask路由"""
        
        @self.app.route('/')
        def index():
            return render_template('index.html', 
                                 title=self.config.UI_TITLE,
                                 theme=self.config.UI_THEME)
        
        @self.app.route('/api/status')
        def get_status():
            stats = self.server.get_stats()
            return jsonify({
                'success': True,
                'data': stats,
                'timestamp': datetime.now().isoformat()
            })
        
        @self.app.route('/api/start', methods=['POST'])
        def start_server():
            if self.server.running:
                return jsonify({
                    'success': False,
                    'message': '服务器已在运行'
                })
            
            def start_in_thread():
                self.server.start()
            
            thread = threading.Thread(target=start_in_thread, daemon=True)
            thread.start()
            
            return jsonify({
                'success': True,
                'message': '正在启动服务器...'
            })
        
        @self.app.route('/api/stop', methods=['POST'])
        def stop_server():
            if not self.server.running:
                return jsonify({
                    'success': False,
                    'message': '服务器未运行'
                })
            
            def stop_in_thread():
                self.server.stop()
            
            thread = threading.Thread(target=stop_in_thread, daemon=True)
            thread.start()
            
            return jsonify({
                'success': True,
                'message': '正在停止服务器...'
            })
        
        @self.app.route('/api/tokens')
        def get_tokens():
            tokens = []
            for token, data in self.auth.tokens.items():
                tokens.append({
                    'token': token,
                    'username': data['username'],
                    'expiry': data['expiry'].strftime('%Y-%m-%d %H:%M:%S'),
                    'expires_in': (data['expiry'] - datetime.now()).seconds // 3600
                })
            
            return jsonify({
                'success': True,
                'count': len(tokens),
                'tokens': tokens
            })
        
        @self.app.route('/api/revoke-token', methods=['POST'])
        def revoke_token():
            data = request.get_json()
            token = data.get('token')
            
            if token:
                username = self.auth.revoke_token(token)
                if username:
                    return jsonify({
                        'success': True,
                        'message': f'已撤销用户 {username} 的令牌'
                    })
            
            return jsonify({
                'success': False,
                'message': '无效的令牌'
            })
        
        @self.app.route('/api/logs')
        def get_logs():
            # 这里可以添加数据库日志查询
            # 简化版本，返回最近的日志
            connection = self.db.get_connection()
            logs = []
            
            if connection:
                try:
                    cursor = connection.cursor(dictionary=True)
                    query = """
                        SELECT log_level, client_ip, action, message, timestamp
                        FROM server_logs
                        ORDER BY timestamp DESC
                        LIMIT 100
                    """
                    cursor.execute(query)
                    logs = cursor.fetchall()
                    
                    for log in logs:
                        log['timestamp'] = log['timestamp'].strftime('%Y-%m-%d %H:%M:%S')
                    
                    cursor.close()
                except Exception as e:
                    logger.error(f"获取日志失败: {e}")
                finally:
                    connection.close()
            
            return jsonify({
                'success': True,
                'count': len(logs),
                'logs': logs
            })
        
        @self.app.route('/api/banks')
        def get_banks():
            connection = self.db.get_connection()
            banks = []
            
            if connection:
                try:
                    cursor = connection.cursor()
                    query = """
                        SELECT DISTINCT bank_name, COUNT(*) as question_count
                        FROM question_banks
                        GROUP BY bank_name
                        ORDER BY bank_name
                    """
                    cursor.execute(query)
                    banks = cursor.fetchall()
                    
                    banks = [{
                        'name': bank[0],
                        'count': bank[1]
                    } for bank in banks]
                    
                    cursor.close()
                except Exception as e:
                    logger.error(f"获取题库失败: {e}")
                finally:
                    connection.close()
            
            return jsonify({
                'success': True,
                'banks': banks
            })
    
    def start_ui(self, ui_port=5000):
        """启动UI界面"""
        def run_flask():
            self.app.run(
                host='0.0.0.0',
                port=ui_port,
                debug=self.config.DEBUG,
                use_reloader=False
            )
        
        self.flask_thread = threading.Thread(target=run_flask, daemon=True)
        self.flask_thread.start()
        
        logger.info(f"🎨 UI控制界面启动: http://localhost:{ui_port}")
        return True
