# -*- coding: utf-8 -*-
"""Finance Tracker 服务端配置"""

import os
import logging

logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] %(levelname)-5s %(name)s: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
)

PORT = int(os.environ.get('FINANCE_PORT', 5000))

# PostgreSQL（共用 trading-XX 的 timescaledb 实例）
PG_HOST = os.environ.get('PG_HOST', 'timescaledb')
PG_PORT = int(os.environ.get('PG_PORT', 5432))
PG_DATABASE = os.environ.get('PG_DATABASE', 'finance')
PG_USER = os.environ.get('PG_USER', 'trading')
PG_PASSWORD = os.environ['PG_PASSWORD']

# Flask Secret Key
_SECRET_KEY = os.environ.get('SECRET_KEY')
if not _SECRET_KEY:
    import secrets
    _SECRET_KEY = secrets.token_hex(32)
    logging.warning("SECRET_KEY 未设置，已生成随机密钥")
SECRET_KEY = _SECRET_KEY

# LLM 自动分类（DeepSeek）
LLM_API_KEY = os.environ.get('LLM_API_KEY', '')
LLM_MODEL = os.environ.get('LLM_MODEL', 'deepseek-v4-flash')

CORS_ORIGINS = os.environ.get('CORS_ORIGINS', 'http://localhost:5190')
