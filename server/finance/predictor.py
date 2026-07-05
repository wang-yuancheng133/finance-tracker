# -*- coding: utf-8 -*-
"""Finance — Prophet 消费预测"""

import logging
from datetime import datetime
from psycopg2.extras import Json

logger = logging.getLogger(__name__)


def generate_prediction(db) -> dict:
    """生成未来6个月月度消费预测"""
    try:
        from prophet import Prophet
        import pandas as pd
    except ImportError:
        logger.warning("Prophet 未安装，使用简单均值预测")
        return _simple_prediction(db)

    # 拉取历史月度数据
    rows = db.execute("""
        SELECT to_char(trade_date, 'YYYY-MM-01')::DATE AS ds,
               SUM(amount) AS y
        FROM fin_transactions
        WHERE type = 1 AND is_duplicate = FALSE
          AND trade_date >= (CURRENT_DATE - INTERVAL '12 months')
        GROUP BY ds
        ORDER BY ds
    """).fetchall()

    if len(rows) < 4:
        return {"error": "数据不足（至少需要4个月）", "predictions": [], "trend": "flat"}

    df = pd.DataFrame([(r['ds'], int(r['y']) / 100.0) for r in rows], columns=['ds', 'y'])
    df['ds'] = pd.to_datetime(df['ds'])

    model = Prophet(
        yearly_seasonality=True,
        weekly_seasonality=False,
        daily_seasonality=False,
        changepoint_prior_scale=0.05,
    )
    model.fit(df)

    future = model.make_future_dataframe(periods=6, freq='ME')
    forecast = model.predict(future)

    preds = []
    for _, row in forecast.tail(6).iterrows():
        preds.append({
            "ds": row['ds'].strftime('%Y-%m'),
            "yhat": round(float(row['yhat']), 2),
            "yhat_lower": round(float(row.get('yhat_lower', 0)), 2),
            "yhat_upper": round(float(row.get('yhat_upper', 0)), 2),
        })

    # 趋势
    first_val = float(forecast.iloc[-6]['yhat'])
    last_val = float(forecast.iloc[-1]['yhat'])
    pct_change = (last_val - first_val) / max(abs(first_val), 1)
    trend = "up" if pct_change > 0.05 else "down" if pct_change < -0.05 else "flat"

    result = {"predictions": preds, "trend": trend}

    # 缓存（先清旧数据再写入）
    db.execute("DELETE FROM fin_predictions WHERE prediction_type='monthly'")
    db.execute(
        """INSERT INTO fin_predictions (prediction_type, params_json, result_json)
           VALUES ('monthly', '{}', %s)""",
        (Json(result),)
    )
    db.commit()

    return result


def _simple_prediction(db) -> dict:
    """无 Prophet 时的线性趋势预测"""
    rows = db.execute("""
        SELECT to_char(trade_date, 'YYYY-MM') AS period,
               SUM(amount) / 100.0 AS y
        FROM fin_transactions
        WHERE type = 1 AND is_duplicate = FALSE
          AND trade_date >= (CURRENT_DATE - INTERVAL '6 months')
        GROUP BY period
        ORDER BY period
    """).fetchall()

    if len(rows) < 3:
        return {"error": "数据不足", "predictions": [], "trend": "flat"}

    values = [float(r['y']) for r in rows]
    avg = sum(values) / len(values)
    slope = 0.0
    trend = "flat"

    # 简单线性趋势
    if len(values) >= 3:
        x = list(range(len(values)))
        n = len(x)
        slope = (n * sum(i * v for i, v in zip(x, values)) - sum(x) * sum(values)) / \
                max(n * sum(i * i for i in x) - sum(x) ** 2, 1)
        if slope > avg * 0.02:
            trend = "up"
        elif slope < -avg * 0.02:
            trend = "down"

    next_month = datetime.now().month
    next_year = datetime.now().year
    preds = []
    last_val = values[-1]
    for i in range(1, 7):
        m = next_month + i
        y = next_year + (m - 1) // 12
        m = (m - 1) % 12 + 1
        yhat = max(0, last_val + slope * i)
        preds.append({
            "ds": f"{y}-{m:02d}",
            "yhat": round(yhat, 2),
            "yhat_lower": round(yhat * 0.8, 2),
            "yhat_upper": round(yhat * 1.2, 2),
        })

    result = {"predictions": preds, "trend": trend}
    db.execute("DELETE FROM fin_predictions WHERE prediction_type='monthly'")
    db.execute(
        "INSERT INTO fin_predictions (prediction_type, params_json, result_json) VALUES ('monthly', '{}', %s)",
        (Json(result),)
    )
    db.commit()
    return result
