"""Weixin iLink transport ported from 牛马罗盘's weixin.mjs."""
import base64
import json
import re
import secrets
from urllib.error import URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ORIGIN = "https://ilinkai.weixin.qq.com"
BASE = {"channel_version": "3.0.1", "bot_agent": "ZhixuAcademy/0.4.17"}
MAX_RESPONSE = 2 * 1024 * 1024


class WeixinError(Exception):
    def __init__(self, *, rejected=False, expired=False):
        super().__init__("微信服务请求未完成。")
        self.rejected = rejected
        self.expired = expired


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def trusted_origin(value):
    if not isinstance(value, str):
        raise WeixinError()
    try:
        url = urlsplit(value)
        if (url.scheme == "https" and not url.username and not url.password and not url.port
                and re.fullmatch(r"(?:[a-z0-9-]+\.)+weixin\.qq\.com", url.netloc, re.ASCII)
                and url.path in ("", "/") and not url.query and not url.fragment):
            return "https://" + url.netloc
    except ValueError:
        pass
    raise WeixinError()


def call(origin, operation, *, body=None, token=None, timeout=10):
    endpoint = trusted_origin(origin) + "/ilink/bot/" + operation
    headers = {"iLink-App-Id": "bot", "iLink-App-ClientVersion": str(0x030001)}
    payload = None
    if body is not None:
        headers.update({
            "Content-Type": "application/json",
            "AuthorizationType": "ilink_bot_token",
            "X-WECHAT-UIN": base64.b64encode(str(secrets.randbits(32)).encode()).decode(),
        })
        payload = json.dumps(body).encode()
    if token:
        headers["Authorization"] = "Bearer " + token
    try:
        with build_opener(NoRedirect()).open(Request(endpoint, data=payload, headers=headers), timeout=timeout) as response:
            data = response.read(MAX_RESPONSE + 1)
        if len(data) > MAX_RESPONSE:
            raise ValueError("response too large")
        result = json.loads(data)
        if not isinstance(result, dict):
            raise ValueError("invalid response")
    except (URLError, OSError, ValueError):
        raise WeixinError() from None
    if result.get("ret") or result.get("errcode"):
        raise WeixinError(rejected=True, expired=-14 in (result.get("ret"), result.get("errcode")))
    return result


def new_qr():
    return call(ORIGIN, "get_bot_qrcode?bot_type=3", body={"local_token_list": []})


def poll_qr(origin, code, pin):
    fields = {"qrcode": code}
    if pin:
        fields["verify_code"] = pin
    return call(origin, "get_qrcode_status?" + urlencode(fields), timeout=7)


def receive(account):
    return call(account["origin"], "getupdates", token=account["token"], timeout=42,
                body={"get_updates_buf": account.get("cursor", ""), "base_info": BASE})


def send(account, message_id, text):
    result = call(account["origin"], "sendmessage", token=account["token"], body={
        "msg": {"from_user_id": "", "to_user_id": account["user"], "client_id": message_id,
                "message_type": 2, "message_state": 2, "context_token": account["context"],
                "item_list": [{"type": 1, "text_item": {"text": text}}]},
        "base_info": BASE,
    })
    return "accepted" if result.get("ret") == 0 or result.get("errcode") == 0 else "unknown"
