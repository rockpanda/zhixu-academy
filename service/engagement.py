"""Internal live-session calendar and learning points redemptions."""
import datetime as dt
import json
from urllib.parse import urlsplit

from model import ID, audit, completion, dumps, notify, require, today
from operations import audience, operations_manager, save_item, stored_rows, text


def save_live(db,user,data):
    require(operations_manager(user),"无权管理直播活动。",403)
    body = None
    if data.get("remove") is not True:
        join = text(data.get("joinUrl"),1000,"直播链接")
        url = urlsplit(join)
        require(url.scheme=="https" and url.hostname and not (url.username or url.password)
                and not any(c.isspace() for c in join),"请输入有效 HTTPS 直播链接。")
        starts = dt.datetime.fromisoformat(data.get("starts",""))
        ends = dt.datetime.fromisoformat(data.get("ends",""))
        require(starts.tzinfo is None and ends.tzinfo is None and starts < ends,
                "请选择有效开始和结束时间。")
        body = dict(title=text(data.get("title"),80,"直播名称"),
                    intro=text(data.get("intro",""),600,"直播简介",True),
                    presenter=text(data.get("presenter"),60,"主讲人"),
                    audience=audience(db,data.get("audience")),
                    joinUrl=join,starts=starts.isoformat(timespec="minutes"),
                    ends=ends.isoformat(timespec="minutes"),
                    published=data.get("published") is True)
    previous = save_item(db,"live_sessions",data,body)
    if body and body["published"] and (not previous or not previous["published"]):
        for row in db.execute("SELECT id,dept FROM users WHERE status='active'").fetchall():
            if body["audience"] in ("全公司",row["dept"]):
                notify(db,row["id"],"有新的直播活动",f'{body["title"]} · {body["starts"].replace("T"," ")}',
                       f'live:{data["id"]}:{(data.get("revision") or 0)+1}')
    audit(db,user,"维护直播活动",data["id"])


def award_course(db,user,course):
    if completion(db,user["id"],course,True,today()):
        db.execute("INSERT OR IGNORE INTO points VALUES(?,?,?,?,?)",
                   (user["id"],"course:"+course["id"],10,"完成课程 · "+course["title"],today()))


def balance(db, person):
    return db.execute("SELECT COALESCE(SUM(amount),0) FROM points WHERE person=?",(person,)).fetchone()[0]


def save_reward(db,user,data):
    require(operations_manager(user),"无权维护兑换商品。",403)
    body = None
    if data.get("remove") is not True:
        cost, stock = data.get("cost"), data.get("stock")
        require(type(cost) is int and 1<=cost<=100000 and type(stock) is int and 0<=stock<=100000,
                "请填入有效积分价格和库存。")
        body = dict(title=text(data.get("title"),80,"商品名称"),
                    intro=text(data.get("intro",""),600,"兑换说明",True),
                    cost=cost,stock=stock,published=data.get("published") is True)
    save_item(db,"rewards",data,body)
    audit(db,user,"维护兑换商品",data["id"])


def reward_view(db,user):
    manage = operations_manager(user)
    rows = stored_rows(db,"rewards")
    history = db.execute("SELECT reason,amount,title,created FROM points WHERE person=? ORDER BY rowid DESC LIMIT 200",
                         (user["id"],))
    orders = [dict(r) for r in db.execute(
        """SELECT o.*,u.name FROM redemptions o JOIN users u ON u.id=o.person
           WHERE ? OR o.person=? ORDER BY o.rowid DESC LIMIT 300""",(int(manage),user["id"]))]
    return dict(balance=balance(db,user["id"]),items=(rows if manage else [x for x in rows if x["published"]]),
                history=[dict(r) for r in history], orders=orders)


def redeem(db,user,data):
    item_id,key = data.get("reward"),data.get("id")
    require(isinstance(key,str) and ID.fullmatch(key),"兑换编号无效。")
    existing = db.execute("SELECT * FROM redemptions WHERE id=?",(key,)).fetchone()
    if existing:
        require(existing["person"]==user["id"] and existing["reward"]==item_id,"兑换编号冲突。",409)
        return
    row = db.execute("SELECT * FROM rewards WHERE id=?",(item_id,)).fetchone()
    require(row,"商品已下架。",404)
    item = json.loads(row["body"])
    require(row["revision"]==data.get("revision") and item["published"] and item["stock"]>0,
            "商品信息已更新或库存不足。",409)
    require(balance(db,user["id"])>=item["cost"],"积分不足。",409)
    item["stock"]-=1
    db.execute("UPDATE rewards SET body=?,revision=revision+1 WHERE id=?",(dumps(item),item_id))
    db.execute("INSERT INTO redemptions(id,person,reward,title,cost,date) VALUES(?,?,?,?,?,?)",
               (key,user["id"],item_id,item["title"],item["cost"],today()))
    db.execute("INSERT INTO points VALUES(?,?,?,?,?)",
               (user["id"],"redeem:"+key,-item["cost"],"兑换 · "+item["title"],today()))
    audit(db,user,"积分兑换",item_id)


def fulfill(db,user,data):
    require(operations_manager(user),"无权处理兑换。",403)
    row = db.execute("SELECT * FROM redemptions WHERE id=?",(data.get("id"),)).fetchone()
    require(row and row["state"]=="pending","兑换已处理或不存在。",409)
    db.execute("UPDATE redemptions SET state='fulfilled' WHERE id=?",(row["id"],))
    notify(db,row["person"],"兑换已发放",row["title"])
    audit(db,user,"发放兑换商品",row["id"])
