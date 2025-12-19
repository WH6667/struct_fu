# src/auth.py
import hashlib
import secrets
from datetime import datetime, timedelta
import threading
import logging

logger = logging.getLogger(__name__)

class AuthManager:
    def __init__(self, config, database):
        self.config = config
        self.db = database
        self.tokens = {}  # token: {'username': str, 'expiry': datetime}
        self.token_counter = 1000
        self.lock = threading.Lock()
    
    def hash_password(self, password):
        """哈希密码（实际生产环境应使用更安全的方案）"""
        return hashlib.sha256(password.encode()).hexdigest()
    
    def authenticate(self, username, password):
        """验证用户凭据"""
        connection = self.db.get_connection()
        
        if not connection:
            return False
        
        try:
            cursor = connection.cursor(dictionary=True)
            query = "SELECT id, password_hash FROM users WHERE username = %s AND is_active = TRUE"
            cursor.execute(query, (username,))
            user = cursor.fetchone()
            
            if user and user['password_hash'] == password:
                # 更新最后登录时间
                update_query = "UPDATE users SET last_login = %s WHERE id = %s"
                cursor.execute(update_query, (datetime.now(), user['id']))
                connection.commit()
                
                logger.info(f"✅ 用户登录成功: {username}")
                return True
                
        except Exception as e:
            logger.error(f"❌ 认证失败: {e}")
        finally:
            cursor.close()
            connection.close()
        
        return False
    
    def generate_token(self, username):
        """生成新的访问令牌"""
        with self.lock:
            token = self.token_counter
            self.token_counter += 1
            
            expiry = datetime.now() + timedelta(hours=self.config.TOKEN_EXPIRY_HOURS)
            self.tokens[token] = {
                'username': username,
                'expiry': expiry
            }
            
            # 清理过期令牌
            self._clean_expired_tokens()
            
            logger.info(f"🆔 生成令牌: {token} for {username}")
            return token
    
    def validate_token(self, token):
        """验证令牌有效性"""
        if token not in self.tokens:
            return False
        
        token_data = self.tokens[token]
        if datetime.now() > token_data['expiry']:
            del self.tokens[token]
            return False
        
        return True
    
    def get_username_from_token(self, token):
        """从令牌获取用户名"""
        if self.validate_token(token):
            return self.tokens[token]['username']
        return None
    
    def revoke_token(self, token):
        """撤销令牌"""
        if token in self.tokens:
            username = self.tokens[token]['username']
            del self.tokens[token]
            logger.info(f"🗑️ 撤销令牌: {token} for {username}")
            return username
        return None
    
    def _clean_expired_tokens(self):
        """清理过期令牌"""
        now = datetime.now()
        expired_tokens = [t for t, data in self.tokens.items() if now > data['expiry']]
        
        for token in expired_tokens:
            del self.tokens[token]
        
        if expired_tokens:
            logger.info(f"🧹 清理了 {len(expired_tokens)} 个过期令牌")
