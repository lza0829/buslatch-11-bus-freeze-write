"""总线冻结写 · 冻结缺口袋分册。

抽证后再开：新会话成不成、冻结徽章还亮不亮，冻结面必须切开。
已拍全局架构为同票冻结臂，故缺口袋按已拍架构收口：
抽掉冻结证后再开整拒；冻结徽章保持亮；可开灯假亮红（不是绿）。

另含半截冻结戳拉起回未冻、拨杆交错失败闭、徽章与占用灯分色。
"""
import 夹具_冻结缺口袋 as 袋
from fastapi.testclient import TestClient

from app.main import app


def test_抽证后再开整拒_徽章保持亮():
    with TestClient(app) as client:
        袋.复位(client)
        袋.冻结(client)
        assert 袋.抽证() == 1

        # 证据被抽，但徽章仍亮：同票臂整拒，不得落成新开会话。
        r = 袋.开(client)
        assert r.status_code == 409
        assert "总线已冻结" in r.text
        assert 袋.开着会话(client) == []
        b = 袋.总线(client)
        assert b["冻结"] == "是" and b["冻结世代"] == 1
        # 冻结面切开：会话没成，徽章还亮。
        assert b["占用态"] == "空闲"


def test_抽证后可开灯假亮红():
    with TestClient(app) as client:
        袋.复位(client)
        袋.冻结(client)
        # 正常：徽章亮，可开灯红。
        行 = 袋.灯(client)
        assert 行["徽章灯"] == "蓝" and 行["可开灯"] == "红"

        袋.抽证()
        # 抽证后不得假亮绿；缺证仍是红。
        行2 = 袋.灯(client)
        assert 行2["有冻结证"] is False
        assert 行2["可开灯"] == "红"

        # 徽章被伪灭但世代残留：可开灯同样假亮红，开写拒。
        袋.强改(袋.总线键, 冻结="否")
        行3 = 袋.灯(client)
        assert 行3["徽章灯"] == "灭"
        assert 行3["可开灯"] == "红"
        assert 袋.开(client).status_code == 409


def test_蓝徽与占用灯分色():
    with TestClient(app) as client:
        袋.复位(client)
        # 未冻：徽章灭、占用空闲。
        行 = 袋.灯(client)
        assert 行["徽章灯"] == "灭" and 行["占用灯"] == "空闲"
        # 占用但未冻：徽章灭、占用灯占用，分色不混。
        assert 袋.开(client).status_code == 200
        行2 = 袋.灯(client)
        assert 行2["徽章灯"] == "灭" and 行2["占用灯"] == "占用"


def test_半截冻结戳拉起回未冻():
    with TestClient(app) as client:
        袋.复位(client)
        # 半截冻结：徽章已写、证据未同笔（世代 0），开写也未提交。
        袋.强改(袋.总线键, 冻结="是", 冻结世代=0)
        assert 袋.开(client).status_code == 409
        台 = 袋.灯(client)
        assert 台["徽章灯"] == "蓝"

        # 重启拉起：回到未冻水位。
        with TestClient(app):
            pass
        b = 袋.总线(client)
        assert b["冻结"] == "否" and b["冻结世代"] == 0
        assert 袋.开(client).status_code == 200


def test_拨杆交错强制失败闭():
    from app.db import 连接
    from app.modules.总线外设闩 import 现在

    with TestClient(app) as client:
        袋.复位(client)
        c = 连接()
        try:
            c.execute(
                "INSERT OR REPLACE INTO 拨杆闸(总线键,进行中,记时) VALUES(?,1,?)",
                (袋.总线键, 现在()),
            )
            c.commit()
        finally:
            c.close()

        # 有他方拨杆进行中：冻结、解冻都强制失败闭，不排队偷改。
        assert 袋.开(client).status_code == 409
        r = client.post("/冻结台/拨杆", json={"总线键": 袋.总线键, "动作": "冻结"})
        assert r.status_code == 409
        assert "拨杆交错" in r.text
        r2 = client.post("/冻结台/拨杆", json={"总线键": 袋.总线键, "动作": "解冻"})
        assert r2.status_code == 409
        b = 袋.总线(client)
        assert b["冻结"] == "否" and b["冻结世代"] == 0


def test_冻与开同窗只接受失败闭():
    with TestClient(app) as client:
        袋.复位(client)
        袋.冻结(client)
        # 同窗内连开三次：每次都必须失败闭，且无半截会话落库。
        for _ in range(3):
            assert 袋.开(client).status_code == 409
        assert 袋.开着会话(client) == []
        # 总览开会话计数为 0。
        assert client.get("/总览").json()["开会话"] == 0
