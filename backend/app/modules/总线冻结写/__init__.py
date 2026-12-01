"""总线冻结写 · 维护窗「同票冻结臂」。

架构两条可落路，全局只贯彻一条：同票冻结臂。

- 冻结徽章与冻结证据（冻结世代号）同笔写入；抽掉冻结证后再开整拒；
  占线成功不得空加。
- 冻结窗内宣称占线成功即错。

硬约束：

- 冻结徽章写入与开写同票：徽章亮即拒开，不区分证据在不在。
- 冻结与解冻拨杆交错：强制失败闭，不排队偷改。
- 半截冻结徽章（徽章已写、证据未落）：回滚到未冻水位。
- 滑杆改冻结整忽略：只认拨杆的冻结/解冻两端。
- 禁用按钮不算冻结证。
- 维护故事线禁止借用拨出审计灯字段。

核证回：冻结徽章、开会话计数、证据有无、核对位。

收束：冻结窗拒开；解冻新租约；冻结世代入键；滑杆丢弃；
蓝徽与占用灯分色；抽证后可开灯假亮红；解冻必须清冻结世代。
"""

from __future__ import annotations

from app.modules.总线外设闩 import 新号, 现在

错码_总线已冻结 = "总线已冻结"
错码_冻结证缺失 = "冻结证缺失"
错码_冻结拨杆交错 = "冻结拨杆交错"
错码_解冻世代未清 = "解冻世代未清"
错码_占用中不可冻结 = "总线占用中不可冻结"

# 拨杆只有两端合法；滑杆其它取值整忽略。
拨杆端 = ("冻结", "解冻")


class 冻结异常(Exception):
    pass


def 初始化(c) -> None:
    """补齐冻结面。老库升级走 ADD COLUMN；徽章与证据同笔由事务保证。"""
    cols = {r["name"] for r in c.execute("PRAGMA table_info(总线台)").fetchall()}
    if "冻结世代" not in cols:
        c.execute("ALTER TABLE 总线台 ADD COLUMN 冻结世代 INTEGER NOT NULL DEFAULT 0")
    if "冻结记时" not in cols:
        c.execute("ALTER TABLE 总线台 ADD COLUMN 冻结记时 TEXT NOT NULL DEFAULT ''")
    c.executescript(
        """
CREATE TABLE IF NOT EXISTS 冻结证 (
  冻结号 TEXT PRIMARY KEY,
  总线键 TEXT NOT NULL,
  世代 INTEGER NOT NULL,
  动作 TEXT NOT NULL,
  记时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 冻结差异账 (
  差异键 TEXT PRIMARY KEY,
  总线键 TEXT NOT NULL,
  冻结世代 INTEGER NOT NULL,
  错码 TEXT NOT NULL,
  记时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 拨杆闸 (
  总线键 TEXT PRIMARY KEY,
  进行中 INTEGER NOT NULL DEFAULT 0,
  记时 TEXT NOT NULL
);
"""
    )
    c.commit()


# ── 徽章 / 证据读面 ────────────────────────────────────────────────────


def 徽章亮(c, 总线键: str) -> bool:
    r = c.execute("SELECT 冻结 FROM 总线台 WHERE 总线键=?", (总线键,)).fetchone()
    return bool(r) and r["冻结"] == "是"


def 冻结世代(c, 总线键: str) -> int:
    r = c.execute("SELECT 冻结世代 FROM 总线台 WHERE 总线键=?", (总线键,)).fetchone()
    return int(r["冻结世代"]) if r else 0


def 有证(c, 总线键: str, 世代: int) -> bool:
    r = c.execute(
        "SELECT 1 FROM 冻结证 WHERE 总线键=? AND 世代=? AND 动作='冻结'",
        (总线键, 世代),
    ).fetchone()
    return r is not None


def 拨杆占用(c, 总线键: str) -> bool:
    r = c.execute("SELECT 进行中 FROM 拨杆闸 WHERE 总线键=?", (总线键,)).fetchone()
    return bool(r) and int(r["进行中"]) == 1


def _开闸(c, 总线键: str) -> None:
    """冻结与解冻拨杆交错：他方进行中强制失败闭，不排队偷改。"""
    if 拨杆占用(c, 总线键):
        c.rollback()
        raise 冻结异常(错码_冻结拨杆交错)
    c.execute(
        "INSERT OR REPLACE INTO 拨杆闸(总线键,进行中,记时) VALUES(?,1,?)",
        (总线键, 现在()),
    )


def _总线(c, 总线键: str):
    b = c.execute("SELECT * FROM 总线台 WHERE 总线键=?", (总线键,)).fetchone()
    if not b:
        raise 冻结异常("总线不存在")
    return b


def _记差异(c, 总线键: str, 世代: int, 错码: str) -> None:
    """冻结差异键 = 总线键 + 冻结世代。"""
    try:
        c.execute(
            "INSERT OR REPLACE INTO 冻结差异账(差异键,总线键,冻结世代,错码,记时) VALUES(?,?,?,?,?)",
            (f"{总线键}#{世代}", 总线键, 世代, 错码, 现在()),
        )
    except Exception:
        pass


# ── 冻结 / 解冻 拨杆 ───────────────────────────────────────────────────


def 冻结(c, 总线键: str) -> dict:
    """维护窗打亮蓝徽：徽章与证据同笔；半截失败回未冻水位。"""
    我落闸 = False
    try:
        _开闸(c, 总线键)
        我落闸 = True
        b = _总线(c, 总线键)
        # 占用中进维护窗会把在开会话留在冻结窗内，整拒。
        if b["占用态"] == "占用":
            raise 冻结异常(错码_占用中不可冻结)
        if b["冻结"] == "是":
            if not 有证(c, 总线键, int(b["冻结世代"])):
                raise 冻结异常(错码_冻结证缺失)
            c.commit()
            return {**dict(b), "徽章": "蓝", "幂等": True}
        世代 = int(b["冻结世代"]) + 1
        ts = 现在()
        冻结号 = 新号("冻")
        # 同票：徽章、世代、证据一笔事务，任一失败整笔回滚。
        c.execute(
            "UPDATE 总线台 SET 冻结='是', 冻结世代=?, 冻结记时=?, 更新时=? WHERE 总线键=?",
            (世代, ts, ts, 总线键),
        )
        c.execute(
            "INSERT INTO 冻结证(冻结号,总线键,世代,动作,记时) VALUES(?,?,?,?,?)",
            (冻结号, 总线键, 世代, "冻结", ts),
        )
        if not 有证(c, 总线键, 世代):
            raise 冻结异常(错码_冻结证缺失)
        c.commit()
        return {
            "总线键": 总线键,
            "冻结": "是",
            "冻结世代": 世代,
            "冻结号": 冻结号,
            "徽章": "蓝",
        }
    except Exception:
        c.rollback()
        raise
    finally:
        # 只收自己落的闸；他方的拨杆不得被失败方顺手抹掉。
        if 我落闸:
            _收闸(c, 总线键)


def 解冻(c, 总线键: str) -> dict:
    """维护窗收尾：同清蓝徽与冻结世代；解冻后再开须新租约。"""
    我落闸 = False
    try:
        _开闸(c, 总线键)
        我落闸 = True
        b = _总线(c, 总线键)
        if b["冻结"] != "是" and int(b["冻结世代"]) == 0:
            c.commit()
            return {**dict(b), "幂等": True}
        ts = 现在()
        c.execute(
            "UPDATE 总线台 SET 冻结='否', 冻结世代=0, 冻结记时='', 更新时=? WHERE 总线键=?",
            (ts, 总线键),
        )
        c.execute(
            "INSERT INTO 冻结证(冻结号,总线键,世代,动作,记时) VALUES(?,?,?,?,?)",
            (新号("解"), 总线键, 0, "解冻", ts),
        )
        c.commit()
        return {"总线键": 总线键, "冻结": "否", "冻结世代": 0, "徽章": "灭"}
    except Exception:
        c.rollback()
        raise
    finally:
        if 我落闸:
            _收闸(c, 总线键)


def _收闸(c, 总线键: str) -> None:
    try:
        c.execute("DELETE FROM 拨杆闸 WHERE 总线键=?", (总线键,))
        c.commit()
    except Exception:
        pass


def 拨杆(c, 总线键: str, 动作: str) -> dict:
    """只认冻结/解冻两端。滑杆偷改冻结整忽略；禁用按钮不算冻结证。"""
    if 动作 in 拨杆端:
        return 冻结(c, 总线键) if 动作 == "冻结" else 解冻(c, 总线键)
    b = _总线(c, 总线键)
    return {
        "总线键": 总线键,
        "动作": 动作,
        "忽略": True,
        "冻结": b["冻结"],
        "冻结世代": int(b["冻结世代"]),
        "徽章": "蓝" if b["冻结"] == "是" else "灭",
    }


# ── 开写闸口（主链开会话调用）────────────────────────────────────────────


def 开写闸(c, 总线键: str) -> dict:
    """主链开会话前的冻结面。徽章亮即整拒；占线成功不得空加。

    同票冻结臂：抽掉冻结证后再开也整拒，冻结徽章保持亮。
    返回缺口 = 0 与可开灯绿；冻结面任何异常一律抛冻结异常。
    """
    b = c.execute("SELECT * FROM 总线台 WHERE 总线键=?", (总线键,)).fetchone()
    if not b:
        raise 冻结异常("总线不存在")
    if 拨杆占用(c, 总线键):
        raise 冻结异常(错码_冻结拨杆交错)
    if b["冻结"] == "是":
        世代 = int(b["冻结世代"])
        # 先结束读事务再落差异账，否则主链 rollback 会抹掉差异。
        c.commit()
        _记差异(c, 总线键, 世代, 错码_总线已冻结)
        c.commit()
        # 窗内开写回包错码固定为「总线已冻结」，证据缺失也不得换码放行。
        raise 冻结异常(错码_总线已冻结)
    # 徽章灭却残留世代：半截解冻，回到未冻水位需先清世代。
    if int(b["冻结世代"]) != 0:
        raise 冻结异常(错码_解冻世代未清)
    return {"总线键": 总线键, "缺口": 0, "可开灯": "绿"}


def 拉起回未冻(c) -> dict:
    """半截冻结戳（徽章已写、世代与证据未同笔）拉起回未冻水位。

    只清「世代 <= 0」的半截徽章；抽证（世代 > 0、证据被抽）不在此列——
    已拍架构冻结徽章保持亮，再开整拒。顺带清掉残留拨杆闸。
    """
    ts = 现在()
    n = c.execute(
        "UPDATE 总线台 SET 冻结='否', 冻结世代=0, 冻结记时='', 更新时=? "
        "WHERE 冻结='是' AND 冻结世代<=0",
        (ts,),
    ).rowcount
    c.execute("DELETE FROM 拨杆闸")
    c.commit()
    return {"回未冻": n}


def 缺口灯(c, 总线键: str) -> dict:
    """灯面：徽章蓝与占用灯分色；抽证后徽章若被伪灭，可开灯假亮红。"""
    b = c.execute("SELECT * FROM 总线台 WHERE 总线键=?", (总线键,)).fetchone()
    if not b:
        raise 冻结异常("总线不存在")
    亮 = b["冻结"] == "是"
    世代 = int(b["冻结世代"])
    证 = 亮 and 有证(c, 总线键, 世代)
    # 抽证后再开：徽章仍亮则红；徽章被伪灭但世代残证不齐，仍按红处理（假亮红）。
    假亮红 = (not 亮) and 世代 != 0
    return {
        "总线键": 总线键,
        "冻结": b["冻结"],
        "冻结世代": 世代,
        "徽章灯": "蓝" if 亮 else "灭",
        "占用灯": "占用" if b["占用态"] == "占用" else "空闲",
        "可开灯": "红" if (亮 or 假亮红) else "绿",
        "有冻结证": 证,
    }


def 核证(c) -> dict:
    """冻结面核证：冻结徽章、开会话计数、证据有无、核对位。"""
    问题 = []
    冻 = [dict(r) for r in c.execute("SELECT * FROM 总线台 WHERE 冻结='是'").fetchall()]
    for b in 冻:
        世代 = int(b["冻结世代"])
        if 世代 <= 0:
            问题.append(f"总线{b['总线键']}冻结徽章亮但冻结世代缺失")
        elif not 有证(c, b["总线键"], 世代):
            问题.append(f"总线{b['总线键']}冻结世代{世代}无冻结证据")
    for b in c.execute("SELECT * FROM 总线台 WHERE 冻结='否'").fetchall():
        if int(b["冻结世代"]) != 0:
            问题.append(f"总线{b['总线键']}解冻后冻结世代未清")
    开 = c.execute("SELECT COUNT(*) FROM 会话廊 WHERE 态='开'").fetchone()[0]
    for s in c.execute(
        "SELECT s.*, b.冻结 AS 总线冻结 FROM 会话廊 s "
        "JOIN 总线台 b ON b.总线键=s.总线键 WHERE s.态='开'"
    ).fetchall():
        if s["总线冻结"] == "是":
            问题.append(f"冻结窗内开会话{s['会话号']}仍在开")
    return {
        "核对位": len(问题) == 0,
        "问题": 问题,
        "冻结徽章数": len(冻),
        "蓝徽总线": [b["总线键"] for b in 冻],
        "开会话数": 开,
        "冻结证数": c.execute("SELECT COUNT(*) FROM 冻结证 WHERE 动作='冻结'").fetchone()[0],
        "错码": 错码_总线已冻结,
    }
