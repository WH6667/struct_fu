# src/handlers.py
import json
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class RequestHandler:
    # 操作码定义
    CODE_LOGIN = 0
    CODE_LOGOUT = 1
    CODE_QUESTION_REQUIRE = 2
    CODE_TIME = 3
    CODE_MESSAGE = 4
    CODE_QUIT = 5
    CODE_HELP = 6
    CODE_ADD_QUESTION = 7  # 新增：添加题目
    
    # 结果码
    UL_SUCCESS = 1
    UL_LOGOUT_SUCCESS = 0
    UL_FAILURE = -1
    CODE_SUCCESS = 100
    CODE_ERROR = 200
    QR_SUCCESS = 2
    QR_FAILURE = -2
    AQ_SUCCESS = 3  # 添加题目成功
    AQ_FAILURE = -3  # 添加题目失败
    
    def __init__(self, auth_manager, database):
        self.auth = auth_manager
        self.db = database
    
    def handle_request(self, client_address, data):
        """处理客户端请求"""
        try:
            message = json.loads(data.decode('utf-8'))
            code = message.get("code")
            value = message.get("value", "")
            
            logger.info(f"📨 [{client_address}] 操作码={code}, 参数={value[:50]}")
            
            # 记录日志到数据库
            self.db.log_action('INFO', client_address[0], f'CODE_{code}', str(value)[:200])
            
            # 根据操作码分发给对应的处理器
            if code == self.CODE_LOGIN:
                return self._handle_login(value)
            elif code == self.CODE_LOGOUT:
                return self._handle_logout(value)
            elif code == self.CODE_QUESTION_REQUIRE:
                return self._handle_question_require(value)
            elif code == self.CODE_ADD_QUESTION:
                return self._handle_add_question(value)
            elif code == self.CODE_TIME:
                return self._handle_time()
            elif code == self.CODE_MESSAGE:
                return self._handle_message(value)
            elif code == self.CODE_HELP:
                return self._handle_help()
            elif code == self.CODE_QUIT:
                return self._handle_quit()
            else:
                return self._handle_error("无效的操作码")
                
        except json.JSONDecodeError:
            logger.error(f"❌ JSON解析失败: {data}")
            return self._handle_error("无效的JSON格式")
        except Exception as e:
            logger.error(f"❌ 处理请求时发生错误: {e}")
            return self._handle_error(f"服务器内部错误: {str(e)}")
    
    def _handle_login(self, value):
        """处理登录请求"""
        try:
            if not isinstance(value, dict):
                raise TypeError("登录参数必须是字典格式")
            
            username = value.get("username")
            password = value.get("password")
            
            if not username or not password:
                raise KeyError("缺少username或password字段")
            
            if self.auth.authenticate(username, password):
                token = self.auth.generate_token(username)
                response = {
                    "code": self.UL_SUCCESS,
                    "value": {
                        "token": token,
                        "username": username,
                        "message": "登录成功"
                    }
                }
            else:
                response = {
                    "code": self.UL_FAILURE,
                    "value": "用户名或密码错误"
                }
                
        except (TypeError, KeyError) as e:
            response = {
                "code": self.CODE_ERROR,
                "value": f"参数错误: {str(e)}"
            }
        
        return json.dumps(response, ensure_ascii=False)
    
    def _handle_logout(self, value):
        """处理登出请求"""
        try:
            token = int(value)
            username = self.auth.revoke_token(token)
            
            if username:
                response = {
                    "code": self.UL_LOGOUT_SUCCESS,
                    "value": f"用户 {username} 已登出"
                }
            else:
                response = {
                    "code": self.CODE_ERROR,
                    "value": "无效的令牌"
                }
                
        except ValueError:
            response = {
                "code": self.CODE_ERROR,
                "value": "令牌格式错误"
            }
        
        return json.dumps(response, ensure_ascii=False)
    
    def _handle_question_require(self, value):
        """处理题库请求"""
        try:
            token_str, bank_name = value.split(":", 1)
            token = int(token_str)
            
            # 验证令牌
            if not self.auth.validate_token(token):
                response = {
                    "code": self.QR_FAILURE,
                    "value": "无效的令牌或令牌已过期，请重新登录"
                }
                return json.dumps(response, ensure_ascii=False)
            
            # 从数据库获取题目
            questions = self.db.get_questions(bank_name)
            
            if questions is None:
                response = {
                    "code": self.QR_FAILURE,
                    "value": "查询题库时发生数据库错误"
                }
            elif not questions:
                response = {
                    "code": self.QR_FAILURE,
                    "value": f"题库「{bank_name}」不存在或为空"
                }
            else:
                # 生成HTML格式的题库
                html_content = self._generate_question_html(bank_name, questions)
                response = {
                    "code": self.QR_SUCCESS,
                    "value": html_content
                }
                
        except ValueError:
            response = {
                "code": self.QR_FAILURE,
                "value": "参数格式错误，正确格式：令牌:题库名称"
            }
        
        return json.dumps(response, ensure_ascii=False)
    
    def _handle_add_question(self, value):
        """处理添加题目请求"""
        try:
            if not isinstance(value, dict):
                raise TypeError("参数必须是字典格式")
            
            token = value.get("token")
            bank_name = value.get("bank_name")
            question_data = value.get("question_data")
            
            if not all([token, bank_name, question_data]):
                raise KeyError("缺少必要参数")
            
            # 验证令牌
            if not self.auth.validate_token(int(token)):
                response = {
                    "code": self.AQ_FAILURE,
                    "value": "无效的令牌，请重新登录"
                }
                return json.dumps(response, ensure_ascii=False)
            
            # 添加题目到数据库
            if self.db.add_question(bank_name, question_data):
                response = {
                    "code": self.AQ_SUCCESS,
                    "value": f"成功添加题目到题库「{bank_name}」"
                }
            else:
                response = {
                    "code": self.AQ_FAILURE,
                    "value": "添加题目失败，请检查数据库连接"
                }
                
        except (TypeError, KeyError) as e:
            response = {
                "code": self.AQ_FAILURE,
                "value": f"参数错误: {str(e)}"
            }
        
        return json.dumps(response, ensure_ascii=False)
    
    def _handle_time(self):
        """处理时间请求"""
        current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        response = {
            "code": self.CODE_SUCCESS,
            "value": current_time
        }
        return json.dumps(response, ensure_ascii=False)
    
    def _handle_message(self, value):
        """处理消息回显"""
        response = {
            "code": self.CODE_SUCCESS,
            "value": f"收到消息: {value}"
        }
        return json.dumps(response, ensure_ascii=False)
    
    def _handle_help(self):
        """处理帮助请求"""
        help_text = """
操作码说明:
-----------
0: 登录 (格式: {"code":0,"value":{"username":"xxx","password":"xxx"}})
1: 登出 (格式: {"code":1,"value":"令牌"})
2: 请求题库 (格式: {"code":2,"value":"令牌:题库名称"})
3: 获取时间 (格式: {"code":3,"value":""})
4: 发送消息 (格式: {"code":4,"value":"消息内容"})
5: 退出连接 (格式: {"code":5,"value":""})
6: 获取帮助 (格式: {"code":6,"value":""})
7: 添加题目 (格式: {"code":7,"value":{
    "token":"令牌",
    "bank_name":"题库名称",
    "question_data":{
        "types_of_questions":"题型",
        "question":"题干",
        "choice":["选项1","选项2",...],
        "anser":"答案",
        "jiexi":"解析"
    }
}})
        """
        response = {
            "code": self.CODE_SUCCESS,
            "value": help_text
        }
        return json.dumps(response, ensure_ascii=False)
    
    def _handle_quit(self):
        """处理退出请求"""
        response = {
            "code": self.CODE_SUCCESS,
            "value": "再见！"
        }
        return json.dumps(response, ensure_ascii=False)
    
    def _handle_error(self, message):
        """处理错误"""
        response = {
            "code": self.CODE_ERROR,
            "value": message
        }
        return json.dumps(response, ensure_ascii=False)
    
    def _generate_question_html(self, bank_name, questions):
        """生成题库HTML页面"""
        html_content = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>题库：{bank_name}</title>
    <style>
        body {{
            font-family: 'Microsoft YaHei', 'Segoe UI', Arial, sans-serif;
            max-width: 1200px;
            margin: 20px auto;
            padding: 0 20px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
        }}
        .container {{
            background: white;
            border-radius: 15px;
            padding: 30px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.15);
        }}
        .bank-title {{
            color: #6c5ce7;
            text-align: center;
            font-size: 2.5em;
            margin-bottom: 30px;
            padding-bottom: 15px;
            border-bottom: 3px solid #6c5ce7;
            text-shadow: 2px 2px 4px rgba(0,0,0,0.1);
        }}
        .question-item {{
            margin: 25px 0;
            padding: 25px;
            border: 2px solid #e0e0e0;
            border-radius: 12px;
            background: linear-gradient(145deg, #f8f9fa, #ffffff);
            transition: all 0.3s ease;
        }}
        .question-item:hover {{
            transform: translateY(-5px);
            box-shadow: 0 15px 30px rgba(108, 92, 231, 0.15);
            border-color: #6c5ce7;
        }}
        .question-type {{
            display: inline-block;
            background: linear-gradient(45deg, #6c5ce7, #a29bfe);
            color: white;
            padding: 8px 20px;
            border-radius: 25px;
            font-size: 16px;
            font-weight: bold;
            margin-bottom: 15px;
            box-shadow: 0 4px 6px rgba(108, 92, 231, 0.2);
        }}
        .question-stem {{
            font-size: 1.2em;
            line-height: 1.6;
            color: #2d3436;
            margin: 15px 0;
            font-weight: 500;
        }}
        .options-container {{
            margin: 20px 0;
        }}
        .option-item {{
            background: #f1f2f6;
            margin: 8px 0;
            padding: 12px 20px;
            border-radius: 8px;
            border-left: 4px solid #6c5ce7;
            transition: all 0.3s;
            list-style: none;
            position: relative;
            padding-left: 45px;
        }}
        .option-item:hover {{
            background: #dfe6e9;
            transform: translateX(5px);
        }}
        .option-number {{
            position: absolute;
            left: 15px;
            top: 50%;
            transform: translateY(-50%);
            background: #6c5ce7;
            color: white;
            width: 25px;
            height: 25px;
            border-radius: 50%;
            text-align: center;
            line-height: 25px;
            font-weight: bold;
        }}
        .answer-box {{
            background: linear-gradient(45deg, #00b894, #00cec9);
            color: white;
            padding: 15px;
            border-radius: 10px;
            margin: 15px 0;
            display: flex;
            align-items: center;
            gap: 10px;
        }}
        .analysis-box {{
            background: linear-gradient(45deg, #fd79a8, #e84393);
            color: white;
            padding: 15px;
            border-radius: 10px;
            margin: 15px 0;
        }}
        .label {{
            font-weight: bold;
            font-size: 1.1em;
        }}
        .value {{
            flex-grow: 1;
            font-size: 1.1em;
        }}
        .footer {{
            text-align: center;
            margin-top: 40px;
            color: #636e72;
            font-size: 0.9em;
        }}
        @media (max-width: 768px) {{
            .container {{
                padding: 15px;
            }}
            .bank-title {{
                font-size: 1.8em;
            }}
            .question-item {{
                padding: 15px;
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <h1 class="bank-title">📚 题库：{bank_name}</h1>
        <div class="stats">
            <p style="text-align: center; color: #636e72; margin-bottom: 30px;">
                共 {len(questions)} 道题目 | 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
            </p>
        </div>
"""
        
        # 遍历每个题目
        for idx, q in enumerate(questions, 1):
            html_content += f"""
        <div class="question-item">
            <div class="question-type">📝 {q['types_of_questions']}</div>
            <div class="question-stem">
                <strong>第{idx}题：</strong>{q['question']}
            </div>
            <div class="options-container">
                <ul>
            """
            
            # 遍历选项
            for opt_idx, option in enumerate(q["choice"], 1):
                html_content += f"""
                    <li class="option-item">
                        <span class="option-number">{opt_idx}</span>
                        {option}
                    </li>
                """
            
            html_content += f"""
                </ul>
            </div>
            <div class="answer-box">
                <span class="label">✅ 答案：</span>
                <span class="value">{q['anser']}</span>
            </div>
            <div class="analysis-box">
                <span class="label">💡 解析：</span>
                <span class="value">{q.get('jiexi', '暂无解析')}</span>
            </div>
        </div>
"""
        
        # 闭合HTML
        html_content += """
        <div class="footer">
            <p>© 2023 题库管理系统 | 服务器端生成</p>
        </div>
    </div>
</body>
</html>
"""
        
        return html_content
