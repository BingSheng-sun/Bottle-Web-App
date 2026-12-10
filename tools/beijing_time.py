from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

# 测试时间处理逻辑
# now = datetime(2026, 12, 8, 9, 59, tzinfo=beijing)
# now = datetime(2026, 12, 8, 10, 0, tzinfo=beijing)

def get_period_start(now):
    beijing = ZoneInfo("Asia/Shanghai")
    now = now.astimezone(beijing)

    period_start = now.replace(hour=10, minute=0, second=0, microsecond=0)

    if now < period_start:
        period_start = period_start - timedelta(days=1)

    return period_start

def format_beijing_time(value):
    if value is None or value == "":
        return ""

    utc_time = datetime.fromisoformat(value)
    beijing_time = utc_time.astimezone(ZoneInfo("Asia/Shanghai"))

    return beijing_time.strftime("%Y-%m-%d %H:%M")

# period_start = get_period_start()

# print("北京时间现在：", now)
# print("本周期开始：", period_start)
# print("对应 UTC：", period_start.astimezone(timezone.utc))
