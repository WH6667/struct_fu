-- init_database.sql
-- 创建数据库
CREATE DATABASE IF NOT EXISTS question_bank_db 
CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE question_bank_db;

-- 创建题库表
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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 创建用户表
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    email VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_login TIMESTAMP NULL,
    is_active BOOLEAN DEFAULT TRUE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 创建日志表
CREATE TABLE IF NOT EXISTS server_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    log_level VARCHAR(20),
    client_ip VARCHAR(45),
    action VARCHAR(100),
    message TEXT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_timestamp (timestamp)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 插入默认用户
INSERT IGNORE INTO users (username, password_hash) VALUES 
('admin', '123456'),
('test', 'test123');

-- -- 插入示例题库数据
-- INSERT INTO question_banks (bank_name, types_of_questions, question, choice, anser, jiexi) VALUES
-- ('medical', '单选题', '人体最大的器官是什么？', 
--  '["皮肤", "肝脏", "肺", "心脏"]', 
--  '皮肤', 
--  '皮肤是人体最大的器官，覆盖全身表面，保护内部组织。'),
-- ('medical', '多选题', '下列哪些属于消化系统器官？', 
--  '["胃", "肝脏", "心脏", "大肠"]', 
--  '胃,肝脏,大肠', 
--  '消化系统包括口腔、食道、胃、小肠、大肠、肝脏、胰腺等器官。'),
-- ('math', '计算题', '计算 2 + 3 × 4 的值', 
--  '["14", "20", "24", "12"]', 
--  '14', 
--  '根据运算优先级，先乘除后加减，所以 3×4=12，然后 2+12=14。');
