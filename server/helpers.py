# -*- coding: utf-8 -*-
"""Flask 响应辅助"""

import logging
import datetime
from flask import jsonify

logger = logging.getLogger(__name__)


def _serialize(obj):
    """递归转换不可序列化的对象（time→str, date→str, Decimal→float）"""
    if isinstance(obj, dict):
        return {k: _serialize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_serialize(v) for v in obj]
    if isinstance(obj, (datetime.time, datetime.date)):
        return str(obj)
    if hasattr(obj, 'isoformat'):
        return obj.isoformat()
    return obj


def ok(data=None):
    return jsonify({"ok": True, "data": _serialize(data)})


def err(msg, status=400):
    return jsonify({"ok": False, "error": msg}), status


def server_error(e, context=""):
    logger.error("[%s] 服务器错误: %s", context, e, exc_info=True)
    return err("服务器内部错误", 500)
