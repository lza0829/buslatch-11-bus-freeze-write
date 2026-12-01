"""夹具 · 冻结缺口袋。

缺口冻结臂的取数：允许触达开写，但必须钉冻结缺口并熄灭可开灯；
缺证（证据被抽）不准成新开会话。全局只贯彻同票冻结臂时，
缺口袋用例按已拍冻结架构收口——整拒、徽章保持亮。
"""
from app.db import 连接

总线键 = "板甲:SPI0"
外设号 = "外设闪存"


def 复位(client):
    r = client.post("/演示/复位")
    assert r.status_code == 200
    return r.json()


def 冻结(client, 键: str = 总线键):
    r = client.post("/冻结台/拨杆", json={"总线键": 键, "动作": "冻结"})
    assert r.status_code == 200, r.text
    return r.json()


def 抽证(键: str = 总线键):
    """从库底抽掉冻结证据，模拟「抽掉冻结证后再开」。"""
    c = 连接()
    try:
        n = c.execute(
            "DELETE FROM 冻结证 WHERE 总线键=? AND 动作='冻结'", (键,)
        ).rowcount
        c.commit()
        return n
    finally:
        c.close()


def 强改(键: str, **字段):
    """直接改库造半截态，绕过接口校验。"""
    c = 连接()
    try:
        列 = ", ".join(f"{k}=?" for k in 字段)
        c.execute(
            f"UPDATE 总线台 SET {列} WHERE 总线键=?", (*字段.values(), 键)
        )
        c.commit()
    finally:
        c.close()


def 开(client, 号: str = 外设号):
    return client.post("/会话廊/开", json={"外设号": 号})


def 总线(client, 键: str = 总线键):
    rows = client.get("/总线台").json()
    return next(b for b in rows if b["总线键"] == 键)


def 灯(client, 键: str = 总线键):
    rows = client.get("/冻结台").json()["总线"]
    return next(b for b in rows if b["总线键"] == 键)


def 开着会话(client):
    return [s for s in client.get("/会话廊").json() if s["态"] == "开"]
