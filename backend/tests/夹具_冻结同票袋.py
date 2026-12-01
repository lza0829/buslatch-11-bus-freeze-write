"""夹具 · 冻结同票袋。

同票冻结臂：冻结徽章与冻结证据（冻结世代号）同笔写入。
袋内所有夹具都在「徽章 + 证据同笔」的前提下取数，不与缺口袋混放。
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


def 解冻(client, 键: str = 总线键):
    r = client.post("/冻结台/拨杆", json={"总线键": 键, "动作": "解冻"})
    assert r.status_code == 200, r.text
    return r.json()


def 开(client, 号: str = 外设号):
    return client.post("/会话廊/开", json={"外设号": 号})


def 总线(client, 键: str = 总线键):
    rows = client.get("/总线台").json()
    return next(b for b in rows if b["总线键"] == 键)


def 开着会话(client):
    return [s for s in client.get("/会话廊").json() if s["态"] == "开"]


def 冻结证行(键: str = 总线键):
    c = 连接()
    try:
        return [
            dict(r)
            for r in c.execute(
                "SELECT * FROM 冻结证 WHERE 总线键=? AND 动作='冻结' ORDER BY 世代",
                (键,),
            ).fetchall()
        ]
    finally:
        c.close()


def 差异行(键: str, 世代: int):
    c = 连接()
    try:
        r = c.execute(
            "SELECT * FROM 冻结差异账 WHERE 差异键=?",
            (f"{键}#{世代}",),
        ).fetchone()
        return dict(r) if r else None
    finally:
        c.close()
