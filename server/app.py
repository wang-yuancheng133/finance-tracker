# -*- coding: utf-8 -*-
"""Finance Tracker — Flask API Server"""

import logging
from flask import Flask
from flask_cors import CORS
from config import PORT, SECRET_KEY, CORS_ORIGINS
from helpers import ok, err
from db import get_db

logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config['SECRET_KEY'] = SECRET_KEY
CORS(app, origins=CORS_ORIGINS)

# ─── 注册 Blueprint ─────────────────────────────────────────

from api.finance_bp import finance_bp
from api.finance_import import finance_import_bp
from api.finance_analysis import finance_analysis_bp

app.register_blueprint(finance_bp)
app.register_blueprint(finance_import_bp)
app.register_blueprint(finance_analysis_bp)


# ─── 健康检查 ─────────────────────────────────────────────────

@app.route('/api/health')
def api_health():
    from datetime import datetime
    return ok({"status": "ok", "time": datetime.now().isoformat()})


# ─── 启动 ─────────────────────────────────────────────────────

if __name__ == '__main__':
    logger.info("Finance Tracker API starting (Port: %s)", PORT)
    logger.info("DB: PostgreSQL @ %s:%s/%s", __import__('config').PG_HOST,
                __import__('config').PG_PORT, __import__('config').PG_DATABASE)
    # 预热数据库连接
    with app.app_context():
        get_db()
        logger.info("数据库连接就绪")
    app.run(host='0.0.0.0', port=PORT, debug=False)
