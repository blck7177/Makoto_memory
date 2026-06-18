"""
Authentication Manager
处理密码哈希、会话令牌生成、邀请码生成等认证相关功能
"""

import bcrypt
import secrets
import string
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
import logging

logger = logging.getLogger(__name__)


class AuthManager:
    """认证管理器"""
    
    @staticmethod
    def hash_password(password: str) -> str:
        """
        使用bcrypt哈希密码
        
        Args:
            password: 明文密码
            
        Returns:
            哈希后的密码字符串
        """
        salt = bcrypt.gensalt(rounds=12)  # 使用12轮salt
        hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
        return hashed.decode('utf-8')
    
    @staticmethod
    def verify_password(password: str, password_hash: str) -> bool:
        """
        验证密码是否正确
        
        Args:
            password: 明文密码
            password_hash: 存储的密码哈希
            
        Returns:
            密码是否匹配
        """
        try:
            return bcrypt.checkpw(
                password.encode('utf-8'), 
                password_hash.encode('utf-8')
            )
        except Exception as e:
            logger.error(f"Password verification error: {e}")
            return False
    
    @staticmethod
    def generate_session_token() -> str:
        """
        生成安全的随机会话令牌
        
        Returns:
            URL安全的会话令牌
        """
        return secrets.token_urlsafe(32)
    
    @staticmethod
    def generate_invite_code() -> str:
        """
        生成人类友好的邀请码
        格式: MKTO-XXXX-XXXX
        
        Returns:
            邀请码字符串
        """
        chars = string.ascii_uppercase + string.digits
        # 避免容易混淆的字符 (0/O, 1/I/L)
        chars = chars.replace('0', '').replace('O', '').replace('1', '').replace('I', '').replace('L', '')
        
        part1 = ''.join(secrets.choice(chars) for _ in range(4))
        part2 = ''.join(secrets.choice(chars) for _ in range(4))
        
        return f"MKTO-{part1}-{part2}"
    
    @staticmethod
    def mask_identifier(identifier: str, id_type: str = "auto") -> str:
        """
        遮蔽邮箱或用户名以保护隐私
        
        Args:
            identifier: 用户标识符（邮箱或用户名）
            id_type: 标识符类型 ("email", "username", "auto")
            
        Returns:
            遮蔽后的标识符
        """
        if id_type == "auto":
            id_type = "email" if "@" in identifier else "username"
        
        if id_type == "email" and "@" in identifier:
            local, domain = identifier.split("@", 1)
            if len(local) > 2:
                masked = local[0] + "*" * (len(local) - 2) + local[-1]
            elif len(local) == 2:
                masked = local[0] + "*"
            else:
                masked = "*"
            return f"{masked}@{domain}"
        else:
            # 用户名遮蔽
            if len(identifier) > 2:
                return identifier[0] + "*" * (len(identifier) - 2) + identifier[-1]
            elif len(identifier) == 2:
                return identifier[0] + "*"
            else:
                return "*"
    
    @staticmethod
    def validate_password_strength(password: str) -> tuple[bool, str]:
        """
        验证密码强度
        
        Args:
            password: 待验证的密码
            
        Returns:
            (是否通过, 错误消息)
        """
        if len(password) < 8:
            return False, "Password must be at least 8 characters long"
        
        if len(password) > 128:
            return False, "Password must be less than 128 characters"
        
        # 可选：添加更多密码强度规则
        # has_upper = any(c.isupper() for c in password)
        # has_lower = any(c.islower() for c in password)
        # has_digit = any(c.isdigit() for c in password)
        # has_special = any(c in "!@#$%^&*()-_=+[]{}|;:,.<>?" for c in password)
        
        return True, ""
    
    @staticmethod
    def calculate_session_expiry(remember_me: bool = False) -> datetime:
        """
        计算会话过期时间
        
        Args:
            remember_me: 是否记住登录状态
            
        Returns:
            过期时间
        """
        if remember_me:
            # 记住我：30天
            return datetime.utcnow() + timedelta(days=30)
        else:
            # 默认：72小时
            return datetime.utcnow() + timedelta(hours=72)
    
    @staticmethod
    def is_valid_identifier(identifier: str) -> tuple[str, bool]:
        """
        验证并识别标识符类型
        
        Args:
            identifier: 用户输入的标识符
            
        Returns:
            (类型, 是否有效) - 类型为 "email" 或 "username"
        """
        # 去除前后空格
        identifier = identifier.strip()
        
        if not identifier:
            return "", False
        
        # 检查是否为邮箱
        if "@" in identifier:
            # 简单的邮箱验证
            parts = identifier.split("@")
            if len(parts) == 2 and parts[0] and parts[1] and "." in parts[1]:
                return "email", True
            return "email", False
        
        # 用户名验证
        if 2 <= len(identifier) <= 20:
            # 允许字母、数字、下划线、短横线、中文字符
            import unicodedata
            if all(c.isalnum() or c in "_-" or 
                   unicodedata.category(c).startswith('L') for c in identifier):
                return "username", True
        
        return "username", False
    
    @staticmethod
    def format_invite_code(code: str) -> str:
        """
        格式化邀请码（移除空格，转大写）
        
        Args:
            code: 原始邀请码输入
            
        Returns:
            格式化后的邀请码
        """
        # 移除所有空格并转大写
        return code.replace(" ", "").replace("-", "").upper()
    
    @staticmethod
    def validate_invite_code_format(code: str) -> bool:
        """
        验证邀请码格式
        
        Args:
            code: 邀请码
            
        Returns:
            格式是否正确
        """
        # 标准格式：MKTO-XXXX-XXXX
        if len(code) != 14:
            return False
        
        if not code.startswith("MKTO-"):
            return False
        
        parts = code.split("-")
        if len(parts) != 3:
            return False
        
        # 检查后两部分是否为4个字符的字母数字
        return all(len(part) == 4 and part.isalnum() for part in parts[1:])