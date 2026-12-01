"""总线冻结写 · 维护窗同票冻结臂（冻结同票袋分册）。

正例：先冻再开应拒。冻结窗内宣称占线成功即错；冻与开同窗只接受失败闭。
断言冻结窗内拒开；冻结世代入键；解冻后开须新租约。
"""
import 夹具_冻结同票袋 as 袋
from fastapi.testclient import TestClient

from app.main import app


def test_正例_先冻再开应拒():
    with TestClient(app) as client:
        袋.复位(client)
        冻 = 袋.冻结(client)
        assert 冻["冻结"] == "是"
        assert 冻["冻结世代"] == 1
        # 冻结证与徽章同笔落库。
        证 = 袋.冻结证行()
        assert len(证) == 1 and 证[0]["世代"] == 1

        r = 袋.开(client)
        assert r.status_code == 409
        assert "总线已冻结" in r.text
        # 占线成功不得空加：无新开会话、总线未占用。
        assert 袋.开着会话(client) == []
        b = 袋.总线(client)
        assert b["占用态"] == "空闲" and b["持有租约"] == ""
        # 冻结徽章仍亮。
        assert b["冻结"] == "是" and b["冻结世代"] == 1


def test_冻结窗内拒开且落冻结差异键():
    with TestClient(app) as client:
        袋.复位(client)
        袋.冻结(client)
        r = 袋.开(client)
        assert r.status_code == 409
        差 = 袋.差异行(袋.总线键, 1)
        assert 差 is not None
        assert 差["错码"] == "总线已冻结"


def test_冻结世代入键_租约世代钉在冻结世代之上():
    with TestClient(app) as client:
        袋.复位(client)
        r = 袋.开(client)
        assert r.status_code == 200
        sid = r.json()["会话号"]
        assert r.json()["世代"] >= 1
        assert client.post("/会话廊/关", json={"会话号": sid}).status_code == 200

        袋.冻结(client)
        袋.开(client)
        袋.解冻(client)
        r2 = 袋.开(client)
        assert r2.status_code == 200
        # 解冻后再开须新租约、新世代。
        assert r2.json()["租约号"] != r.json()["租约号"]
        assert r2.json()["世代"] > r.json()["世代"]


def test_解冻后再开正例():
    with TestClient(app) as client:
        袋.复位(client)
        袋.冻结(client)
        assert 袋.开(client).status_code == 409
        解 = 袋.解冻(client)
        assert 解["冻结"] == "否" and 解["冻结世代"] == 0
        r = 袋.开(client)
        assert r.status_code == 200
        assert r.json()["态"] == "开"
        # 解冻正例徽章灭、开会话绿。
        灯 = client.get("/冻结台").json()["总线"]
        行 = next(b for b in 灯 if b["总线键"] == 袋.总线键)
        assert 行["徽章灯"] == "灭" and 行["可开灯"] == "绿"
        assert len(袋.开着会话(client)) == 1


def test_解冻必须清冻结世代且再开须新号():
    with TestClient(app) as client:
        袋.复位(client)
        袋.冻结(client)
        袋.冻结(client)  # 重复冻结幂等，不另开世代
        b = 袋.总线(client)
        assert b["冻结世代"] == 1
        assert len(袋.冻结证行()) == 1
        袋.解冻(client)
        b2 = 袋.总线(client)
        assert b2["冻结"] == "否" and b2["冻结世代"] == 0
        assert 袋.开(client).status_code == 200


def test_滑杆改冻结整忽略_禁用按钮不算冻结证():
    with TestClient(app) as client:
        袋.复位(client)
        r = client.post("/冻结台/拨杆", json={"总线键": 袋.总线键, "动作": "滑杆偷改"})
        assert r.status_code == 200
        assert r.json()["忽略"] is True
        b = 袋.总线(client)
        assert b["冻结"] == "否" and b["冻结世代"] == 0
        assert 袋.冻结证行() == []
        assert 袋.开(client).status_code == 200


def test_冻结台页眉维护窗只读():
    with TestClient(app) as client:
        袋.复位(client)
        台 = client.get("/冻结台").json()
        assert 台["页眉"] == "维护窗"
        assert 台["只读"] is True
