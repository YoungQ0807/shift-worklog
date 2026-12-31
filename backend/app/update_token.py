"""给 update.ps1 读取在线更新令牌，标准输出只写令牌。"""

from .update_service import effective_token


if __name__ == "__main__":
    if token := effective_token():
        print(token)
