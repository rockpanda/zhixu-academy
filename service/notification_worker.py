"""Background iLink activation and WeChat/DingTalk learning reminders."""
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

import ding_notices
import wechat
import weixin
from model import database

LOCK_ID = 41042027
POLL_WORKERS = 8
LOG = logging.getLogger(__name__)


def refresh_context(root, row):
    person, binding = row["person"], row["id"]
    try:
        account = wechat.unseal(root, row["secret"])
        result = weixin.receive(account)
    except weixin.WeixinError as error:
        with closing(database()) as db, db:
            if error.expired:
                db.execute("UPDATE wechat_bindings SET state='expired' WHERE id=?", (binding,))
            else:
                db.execute("UPDATE wechat_bindings SET next_poll=? WHERE id=?", (time.time() + 15, binding))
        return
    cursor = result.get("get_updates_buf")
    if isinstance(cursor, str) and len(cursor) <= 65536:
        account["cursor"] = cursor
    messages = result.get("msgs")
    if isinstance(messages, list):
        for item in reversed(messages):
            if not isinstance(item, dict) or item.get("message_type") != 1:
                continue
            if item.get("from_user_id") != account["user"] or item.get("group_id") or item.get("delete_time_ms"):
                continue
            if item.get("to_user_id") and item["to_user_id"] != account["bot"]:
                continue
            context = item.get("context_token")
            if isinstance(context, str) and 0 < len(context) <= 4096:
                account["context"] = context
                break
    # A result from an old binding cannot activate a new one.
    with closing(database()) as db, db:
        db.execute("""UPDATE wechat_bindings SET secret=?,state=?,next_poll=?
                      WHERE person=? AND id=? AND state='needs-message'""",
                   (wechat.seal(root, account), "ready" if account.get("context") else "needs-message",
                    time.time() + 1, person, binding))


def claim_message(db, now):
    row = db.execute("""SELECT q.* FROM wechat_outbox q
                        JOIN wechat_bindings b ON b.id=q.binding AND b.person=q.person
                        JOIN users u ON q.person=u.id
                        WHERE q.state='pending' AND b.state='ready' AND u.status='active'
                          AND q.created>?
                        ORDER BY q.created,q.id LIMIT 1 FOR UPDATE OF q SKIP LOCKED""",
                     (now - wechat.SEND_TTL,)).fetchone()
    if row:
        valid = wechat.applicable(db, row)
        db.execute("UPDATE wechat_outbox SET state=?,touched=? WHERE id=?",
                   ("sending" if valid else "cancelled", now, row["id"]))
        if valid:
            return row
    return None


def deliver(root, row):
    with closing(database()) as db, db:
        binding = db.execute("""SELECT b.secret FROM wechat_bindings b JOIN users u ON u.id=b.person
                                WHERE b.id=? AND b.person=? AND b.state='ready' AND u.status='active'""",
                             (row["binding"], row["person"])).fetchone()
        if not binding or not wechat.applicable(db, row):
            db.execute("UPDATE wechat_outbox SET state='cancelled',touched=? WHERE id=?",
                       (time.time(), row["id"]))
            return
    delivery = "unknown"
    try:
        account = wechat.unseal(root, binding["secret"])
        delivery = weixin.send(account, row["id"], wechat.message(row))
    except weixin.WeixinError as error:
        delivery = "expired" if error.expired else "rejected" if error.rejected else "unknown"
    with closing(database()) as db, db:
        db.execute("UPDATE wechat_outbox SET state=?,touched=? WHERE id=?",
                   (delivery, time.time(), row["id"]))
        if delivery == "expired":
            db.execute("UPDATE wechat_bindings SET state='expired' WHERE id=?", (row["binding"],))
        elif delivery == "rejected":
            account.pop("context", None)
            db.execute("UPDATE wechat_bindings SET state='needs-message',secret=?,next_poll=0 WHERE id=?",
                       (wechat.seal(root, account), row["binding"]))


def maintain(db, now):
    db.execute("DELETE FROM wechat_challenges WHERE expires<?", (now,))
    # A process restart cannot determine whether an interrupted network call was accepted.
    db.execute("""UPDATE wechat_outbox SET state='unknown',touched=?
                  WHERE state='sending' AND touched<?""", (now, now - 90))
    db.execute("""UPDATE wechat_outbox SET state='cancelled',touched=? WHERE state='pending'
                  AND (created<? OR NOT EXISTS (SELECT 1 FROM wechat_bindings b
                                                WHERE b.id=wechat_outbox.binding AND b.state!='expired'))""",
               (now, now - wechat.SEND_TTL))
    db.execute("DELETE FROM wechat_outbox WHERE created<?", (now - 30 * 86400,))
    ding_notices.maintain(db, now)
    if wechat.ENABLED or ding_notices.settings():
        wechat.schedule_due(db)


def run(root, owner):
    polls = {}
    next_maintenance = 0.0
    with ThreadPoolExecutor(max_workers=POLL_WORKERS) as pool:
        while True:
            now = time.time()
            for key, future in list(polls.items()):
                if future.done():
                    del polls[key]
                    try:
                        future.result()
                    except Exception as error:
                        LOG.warning("微信会话刷新失败 (%s)", type(error).__name__)

            with closing(database()) as db, db:
                if now >= next_maintenance:
                    maintain(db, now)
                    next_maintenance = now + 60
                row = claim_message(db, now) if wechat.ENABLED else None
                capacity = POLL_WORKERS - len(polls)
                if wechat.ENABLED and capacity > 0:
                    candidates = db.execute("""SELECT b.* FROM wechat_bindings b JOIN users u ON u.id=b.person
                                               WHERE b.state='needs-message' AND u.status='active'
                                                 AND b.next_poll<=? AND NOT (b.id=ANY(?))
                                               ORDER BY b.next_poll,b.id LIMIT ?""",
                                            (now, list(polls), capacity)).fetchall()
                    for candidate in candidates:
                        db.execute("UPDATE wechat_bindings SET next_poll=? WHERE id=?", (now + 45, candidate["id"]))
                else:
                    candidates = []

            for candidate in candidates:
                polls[candidate["id"]] = pool.submit(refresh_context, root, candidate)
            if row:
                deliver(root, row)
            try:
                sent = ding_notices.process_one()
            except Exception as error:
                LOG.warning("钉钉提醒处理失败 (%s)", type(error).__name__)
                sent = False
            # Check the leader connection so a failover cannot leave a stale leader running.
            owner.execute("SELECT 1").fetchone()
            owner.commit()
            time.sleep(0.5 if row or sent else 2)


def main(root):
    import os
    if os.environ.get('ACADEMY_BACKUP') and not os.environ.get('DATABASE_URL'):
        from threading import Thread
        import backup_jobs
        Thread(target=backup_jobs.run, args=(root,), name='backup', daemon=True).start()
    while True:
        if (root/'.recovery-hold').exists():
            time.sleep(10)
            continue
        if not wechat.ENABLED and not ding_notices.settings():
            time.sleep(30)
            continue
        try:
            with closing(database()) as owner:
                locked = owner.execute("SELECT pg_try_advisory_lock(?)", (LOCK_ID,)).fetchone()[0]
                owner.commit()
                if locked:
                    run(root, owner)
        except Exception as error:
            LOG.warning("提醒服务将自动重试 (%s)", type(error).__name__)
        time.sleep(10)


if __name__ == "__main__":
    import os

    main(Path(os.environ.get("ACADEMY_DATA", "/data")))
