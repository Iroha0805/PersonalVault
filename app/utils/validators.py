
import re


def validate_username(username):
    """校验用户名格式"""

    if not isinstance(username, str) or not username.strip():
        return False, "用户名不能为空"

    # 用户名只允许中文、英文字母、数字和下划线，长度为 2～20 位
    pattern = r"^[\u4e00-\u9fffA-Za-z0-9_]{2,20}$"

    if not re.fullmatch(pattern, username):
        return False, "用户名必须为 2～20 位，只能包含中文、英文字母、数字和下划线"

    return True, ""


def validate_email(email):
    """校验邮箱格式"""

    if not isinstance(email, str) or not email.strip():
        return False, "邮箱不能为空"

    email = email.strip()

    if len(email) > 254:
        return False, "邮箱长度不能超过 254 位"

    # 使用常见邮箱格式进行基础校验，不代表邮箱地址真实存在
    pattern = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"

    if not re.fullmatch(pattern, email):
        return False, "邮箱格式不正确"

    return True, ""


def validate_password(password):
    """校验密码强度"""

    if not isinstance(password, str) or not password:
        return False, "密码不能为空"

    if not 8 <= len(password) <= 64:
        return False, "密码长度必须为 8～64 位"

    # 密码只允许英文字母和数字
    if not re.fullmatch(r"[A-Za-z0-9]+", password):
        return False, "密码只能包含英文字母和数字"

    # 密码必须同时包含英文字母和数字
    if not re.search(r"[A-Za-z]", password):
        return False, "密码必须包含至少一个英文字母"

    if not re.search(r"[0-9]", password):
        return False, "密码必须包含至少一个数字"

    return True, ""


def validate_password_confirmation(password, confirmation):
    """校验两次输入的密码是否一致"""

    if not isinstance(confirmation, str) or not confirmation:
        return False, "请再次输入密码"

    if password != confirmation:
        return False, "两次输入的密码不一致"

    return True, ""


def normalize_email(email):
    """统一邮箱格式，避免大小写导致重复注册"""

    if not isinstance(email, str):
        return ""

    return email.strip().lower()


def validate_article_title(title):
    """校验文章标题"""

    if not isinstance(title, str) or not title.strip():
        return False, "文章标题不能为空"

    if len(title) > 200:
        return False, "文章标题不能超过 200 个字符"

    return True, ""


def validate_article_content(content):
    """校验文章正文"""

    if not isinstance(content, str) or not content.strip():
        return False, "文章正文不能为空"

    return True, ""


def validate_file_name(filename):
    """校验用户上传的原始文件名"""

    if not isinstance(filename, str) or not filename.strip():
        return False, "文件名不能为空"

    filename = filename.strip()

    # 限制文件名长度，与数据库 original_name 字段保持一致
    if len(filename) > 255:
        return False, "文件名不能超过 255 个字符"

    # 禁止路径分隔符，避免用户通过文件名指定服务器目录
    if "/" in filename or "\\" in filename:
        return False, "文件名不能包含路径分隔符"

    # 禁止特殊路径名称
    if filename in {".", ".."}:
        return False, "文件名不合法"

    # 禁止文件名中包含控制字符
    if any(ord(char) < 32 for char in filename):
        return False, "文件名不能包含控制字符"

    return True, ""
