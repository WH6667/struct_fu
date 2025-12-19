# src/database.py
import mysql.connector
from mysql.connector import Error
import json
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class Database:
    def __init__(self, config):
        self.config = {
            'host': config.DB_HOST,
            'port': config.DB_PORT,
            'user': config.DB_USER,
            'password': config.DB_PASSWORD,
            'database': config.DB_NAME,
            'charset': 'utf8mb4'
        }
        self.init_database()
    
    def init_database(self):
        """初始化数据库和表结构"""
        try:
            # 创建数据库连接（不带数据库名，用于创建数据库）
            temp_config = self.config.copy()
            database_name = temp_config.pop('database')
            
            connection = mysql.connector.connect(**temp_config)
            cursor = connection.cursor()
            
            # 创建数据库
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS {database_name} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
            connection.commit()
            
            # 切换到目标数据库
            cursor.execute(f"USE {database_name}")
            
            # 创建题库表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS question_banks (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    bank_name VARCHAR(100) NOT NULL,
                    types_of_questions VARCHAR(50) NOT NULL,
                    question TEXT NOT NULL,
                    choice JSON,
                    anser TEXT NOT NULL,
                    jiexi TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_bank_name (bank_name)
                )
            """)
            
            # 创建用户表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    username VARCHAR(50) UNIQUE NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    email VARCHAR(100),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_login TIMESTAMP NULL,
                    is_active BOOLEAN DEFAULT TRUE
                )
            """)
            
            # 创建日志表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS server_logs (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    log_level VARCHAR(20),
                    client_ip VARCHAR(45),
                    action VARCHAR(100),
                    message TEXT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_timestamp (timestamp)
                )
            """)
            
            connection.commit()
            logger.info("✅ 数据库初始化成功")
            
            # 插入默认用户（如果不存在）
            cursor.execute("SELECT COUNT(*) FROM users WHERE username = 'admin'")
            if cursor.fetchone()[0] == 0:
                cursor.execute(
                    "INSERT INTO users (username, password_hash) VALUES (%s, %s)",
                    ('admin', '123456')
                )
                connection.commit()
                logger.info("✅ 创建默认用户: admin/123456")
            
        except Error as e:
            logger.error(f"❌ 数据库初始化失败: {e}")
        finally:
            if 'cursor' in locals():
                cursor.close()
            if 'connection' in locals() and connection.is_connected():
                connection.close()
    
    def get_connection(self):
        """获取数据库连接"""
        try:
            connection = mysql.connector.connect(**self.config)
            return connection
        except Error as e:
            logger.error(f"❌ 数据库连接失败: {e}")
            return None
    
    def get_questions(self, bank_name):
        """获取指定题库的所有题目"""
        questions = []
        connection = self.get_connection()
        
        if not connection:
            return None
        
        try:
            cursor = connection.cursor(dictionary=True)
            query = """
                SELECT types_of_questions, question, choice, anser, jiexi 
                FROM question_banks 
                WHERE bank_name = %s
                ORDER BY id
            """
            cursor.execute(query, (bank_name,))
            records = cursor.fetchall()
            
            for record in records:
                # 解析JSON格式的选项
                if record["choice"]:
                    try:
                        record["choice"] = json.loads(record["choice"])
                    except json.JSONDecodeError:
                        record["choice"] = ["选项解析失败"]
                else:
                    record["choice"] = ["无选项"]
                questions.append(record)
                
        except Error as e:
            logger.error(f"❌ 查询题库失败: {e}")
            return None
        finally:
            cursor.close()
            connection.close()
        
        return questions
    
    def add_question(self, bank_name, question_data):
        """添加题目到题库"""
        connection = self.get_connection()
        
        if not connection:
            return False
        
        try:
            cursor = connection.cursor()
            query = """
                INSERT INTO question_banks 
                (bank_name, types_of_questions, question, choice, anser, jiexi) 
                VALUES (%s, %s, %s, %s, %s, %s)
            """
            
            # 将选项列表转换为JSON字符串
            choice_json = json.dumps(question_data['choice'], ensure_ascii=False)
            
            cursor.execute(query, (
                bank_name,
                question_data['types_of_questions'],
                question_data['question'],
                choice_json,
                question_data['anser'],
                question_data.get('jiexi', '')
            ))
            connection.commit()
            
            logger.info(f"✅ 成功添加题目到题库: {bank_name}")
            return True
            
        except Error as e:
            logger.error(f"❌ 添加题目失败: {e}")
            return False
        finally:
            cursor.close()
            connection.close()
    
    def log_action(self, log_level, client_ip, action, message):
        """记录服务器日志"""
        connection = self.get_connection()
        
        if not connection:
            return
        
        try:
            cursor = connection.cursor()
            query = """
                INSERT INTO server_logs (log_level, client_ip, action, message)
                VALUES (%s, %s, %s, %s)
            """
            cursor.execute(query, (log_level, client_ip, action, message))
            connection.commit()
        except Error as e:
            logger.error(f"❌ 记录日志失败: {e}")
        finally:
            cursor.close()
            connection.close()
