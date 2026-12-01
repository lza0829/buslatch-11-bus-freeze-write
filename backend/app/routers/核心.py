from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.db import 连接
from app.modules import 总线外设闩, 总线冻结写

api = APIRouter()


def 行(r):
    return dict(r) if r is not None else None


@api.get("/健康")
def 健康():
    return {"ok": True, "服务": "总线闩"}


@api.get("/总览")
def 总览():
    c = 连接()
    try:
        return 总线外设闩.总览(c)
    finally:
        c.close()


@api.get("/空桩")
def 空桩列表():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 空桩 ORDER BY 名").fetchall()]
    c.close()
    return rows


@api.get("/板卡册")
def 列板卡():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 板卡册 ORDER BY 板号").fetchall()]
    c.close()
    return rows


@api.get("/总线台")
def 列总线():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 总线台 ORDER BY 总线键").fetchall()]
    c.close()
    return rows


@api.get("/外设册")
def 列外设():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 外设册 ORDER BY 外设号").fetchall()]
    c.close()
    return rows


@api.get("/租约簿")
def 列租约():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 租约簿 ORDER BY 开时 DESC").fetchall()]
    c.close()
    return rows


@api.get("/会话廊")
def 列会话():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 会话廊 ORDER BY 开时 DESC, 会话号").fetchall()]
    c.close()
    return rows


@api.get("/冲突账")
def 列冲突():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 冲突账 ORDER BY 记时 DESC").fetchall()]
    c.close()
    return rows


class 开会话入(BaseModel):
    外设号: str
    幂等键: str = ""


@api.post("/会话廊/开")
def 开会话(body: 开会话入):
    c = 连接()
    try:
        return 总线外设闩.开会话(c, body.外设号, body.幂等键)
    except 总线外设闩.闩异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


class 关会话入(BaseModel):
    会话号: str


@api.post("/会话廊/关")
def 关会话(body: 关会话入):
    c = 连接()
    try:
        return 总线外设闩.关会话(c, body.会话号)
    except 总线外设闩.闩异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.post("/演示/复位")
def 演示复位():
    c = 连接()
    try:
        return 总线外设闩.演示复位(c)
    finally:
        c.close()


@api.post("/演示/占线")
def 演示占线():
    c = 连接()
    try:
        return 总线外设闩.演示占线(c)
    except 总线外设闩.闩异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.get("/总线验")
def 总线验():
    c = 连接()
    try:
        v = 总线外设闩.核证(c)
        f = 总线冻结写.核证(c)
        v["冻结"] = f
        v["核对位"] = bool(v["核对位"]) and bool(f["核对位"])
        v["问题"] = list(v["问题"]) + list(f["问题"])
        return v
    finally:
        c.close()


# ── 维护窗冻结台 ────────────────────────────────────────────────────────


class 拨杆入(BaseModel):
    总线键: str
    动作: str


@api.get("/冻结台")
def 冻结台():
    """冻结台页眉「维护窗」只读；列出各总线徽章与可开灯。"""
    c = 连接()
    try:
        rows = [行(r) for r in c.execute("SELECT * FROM 总线台 ORDER BY 总线键").fetchall()]
        for r in rows:
            try:
                r.update(总线冻结写.缺口灯(c, r["总线键"]))
            except 总线冻结写.冻结异常:
                pass
        return {"页眉": "维护窗", "只读": True, "总线": rows}
    finally:
        c.close()


@api.post("/冻结台/拨杆")
def 冻结台拨杆(body: 拨杆入):
    c = 连接()
    try:
        return 总线冻结写.拨杆(c, body.总线键, body.动作)
    except 总线冻结写.冻结异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.get("/冻结台/核证")
def 冻结台核证():
    c = 连接()
    try:
        return 总线冻结写.核证(c)
    finally:
        c.close()
