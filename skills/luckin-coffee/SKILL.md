---
name: luckin-coffee
display: 瑞幸咖啡点单
description: 用瑞幸官方 MCP 帮用户点咖啡：按当前位置找门店、选规格、算价、下单、拉起微信支付、查取餐码。
aliases: ["瑞幸", "luckin", "点咖啡", "来杯咖啡", "点单", "生椰拿铁"]
---

## 入口

用户说「点杯瑞幸」「来杯生椰拿铁」「帮我买杯咖啡」「瑞幸那家店还有没有 XXX」「我点的咖啡好了吗」，或者要取消瑞幸订单时，用这份技能。

数据来自瑞幸官方 MCP（`https://gwmcp.lkcoffee.com/order/user/mcp`）。不要打开瑞幸 App 去点，直接调接口；只有付款那一步交回用户。

## 第一次准备（同一个工作区只做一次）

**1. 要 token。** 让用户打开 `https://open.lkcoffee.com/mcp`，用瑞幸账号登录，复制页面上的 Bearer token。然后请用户把 token 存成手机上的一行文本文件（比如 `Download/luckin_token.txt`），或者直接把文件发到这个对话里。拿到后放进工作区：文件在对话里就用 `/workspace/inbox/` 下的那份，用 `run_command` 复制成 `/workspace/.luckin_token`；**在回复里不要重复 token 原文**。

**2. 写工具脚本。** 用 `run_command` 把下面整段原样写进 `/workspace/luckin.py`（heredoc，结尾的 `PY` 顶格）：

```bash
cat > /workspace/luckin.py <<'PY'
#!/usr/bin/env python3
import json, os, sys, urllib.parse, urllib.request, urllib.error

URL = os.environ.get("LUCKIN_MCP_URL", "https://gwmcp.lkcoffee.com/order/user/mcp")
TOKENS = ["/workspace/.luckin_token", "/workspace/luckin_token.txt",
          "/workspace/inbox/luckin_token.txt", "/workspace/inbox/luckin_token"]

def out(o): print(json.dumps(o, ensure_ascii=False, indent=1))
def die(m, c=2):
    print(json.dumps({"ok": False, "error": m}, ensure_ascii=False)); sys.exit(c)
def dec(b):
    for enc in ("utf-8", "gbk"):
        try: return b.decode(enc)
        except UnicodeDecodeError: pass
    return b.decode("utf-8", "replace")
def token():
    for p in TOKENS:
        try: t = open(p, encoding="utf-8").read().strip()
        except OSError: continue
        if t: return t
    t = os.environ.get("LUCKIN_MCP_TOKEN", "").strip()
    if t: return t
    die("缺少 token：登录 open.lkcoffee.com/mcp，把 Bearer token 存成 /workspace/.luckin_token")
def post(body, sid=None):
    h = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
         "Authorization": "Bearer " + token()}
    if sid: h["Mcp-Session-Id"] = sid
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers=h, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            raw = r.read().decode("utf-8", "replace"); sid = r.headers.get("Mcp-Session-Id") or sid
    except urllib.error.HTTPError as e:
        die("HTTP %s: %s" % (e.code, dec(e.read())[:400]))
    except Exception as e:
        die("网络失败: %s" % type(e).__name__)
    if not raw.strip(): return None, sid
    msg = None
    for line in raw.splitlines():
        line = line.strip()
        if line.startswith("data:"): line = line[5:].strip()
        if line.startswith("{"):
            try: msg = json.loads(line)
            except ValueError: pass
    if msg is None:
        try: msg = json.loads(raw)
        except ValueError: die("响应不是 JSON: " + raw[:300])
    return msg, sid
def init():
    msg, sid = post({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-06-18", "capabilities": {},
        "clientInfo": {"name": "mika-luckin", "version": "0.1"}}})
    if msg and "error" in msg: die(json.dumps(msg["error"], ensure_ascii=False))
    post({"jsonrpc": "2.0", "method": "notifications/initialized"}, sid)
    return sid
def payload(res):
    if res.get("structuredContent") is not None: return res["structuredContent"]
    for p in res.get("content") or []:
        if p.get("type") == "text":
            try: return json.loads(p.get("text", ""))
            except ValueError: return {"text": p.get("text", "")}
    return {}
def call(name, args):
    sid = init()
    msg, sid = post({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                     "params": {"name": name, "arguments": args}}, sid)
    if msg is None: die("空响应")
    if "error" in msg: die(json.dumps(msg["error"], ensure_ascii=False))
    res = msg.get("result") or {}
    if res.get("isError"): die(str(payload(res)))
    return payload(res)
def tools():
    sid = init()
    msg, sid = post({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}, sid)
    return (msg or {}).get("result", {})
def amap_key():
    for p in ("/workspace/.amap_key", "/workspace/amap_key.txt"):
        try: k = open(p, encoding="utf-8").read().strip()
        except OSError: continue
        if k: return k
    return os.environ.get("AMAP_KEY", "").strip()
def geo(addr):
    key = amap_key()
    if key:
        u = "https://restapi.amap.com/v3/geocode/geo?address=%s&key=%s" % (urllib.parse.quote(addr), urllib.parse.quote(key))
        d = json.loads(urllib.request.urlopen(u, timeout=20).read().decode())
        g = (d.get("geocodes") or [{}])[0].get("location", "")
        if "," in g:
            lon, lat = g.split(",")
            return {"lat": float(lat), "lon": float(lon), "source": "amap"}
        die("高德没找到这个地址: " + str(d.get("info")))
    d = json.loads(urllib.request.urlopen("https://ipinfo.io/json", timeout=15).read().decode())
    loc = (d.get("loc") or "").split(",")
    if len(loc) == 2: return {"lat": float(loc[0]), "lon": float(loc[1]), "source": "ip", "city": d.get("city")}
    die("没有高德 key，IP 定位也失败")
def main():
    a = sys.argv[1:]
    if not a: die("luckin.py tools|shops|search|detail|raw|preview|order|status|cancel|geo|ip")
    c = a[0]
    if c == "tools": return out(tools())
    if c == "shops":
        args = {"latitude": float(a[1]), "longitude": float(a[2])}
        if len(a) > 3: args["deptName"] = a[3]
        return out(call("queryShopList", args))
    if c == "search":
        return out(call("searchProductForMcp", {"deptId": int(a[1]), "query": a[2], "delivery": "pick"}))
    if c == "detail":
        args = {"productId": int(a[1])}
        if len(a) > 2: args["deptId"] = int(a[2])
        return out(call("queryProductDetailInfo", args))
    if c == "preview":
        return out(call("previewOrder", {"deptId": int(a[1]), "productList": json.loads(a[2])}))
    if c == "order":
        args = {"deptId": int(a[1]), "productList": json.loads(a[2]),
                "longitude": float(a[3]), "latitude": float(a[4])}
        if len(a) > 5 and a[5] not in ("-", "[]"): args["couponCodeList"] = json.loads(a[5])
        if len(a) > 6: args["remark"] = a[6]
        return out(call("createOrder", args))
    if c == "status": return out(call("queryOrderDetailInfo", {"orderId": a[1]}))
    if c == "cancel": return out(call("cancelOrder", {"orderId": a[1]}))
    if c == "raw": return out(call(a[1], json.loads(a[2])))
    if c == "geo": return out(geo(" ".join(a[1:])))
    if c == "ip":
        d = json.loads(urllib.request.urlopen("https://ipinfo.io/json", timeout=15).read().decode())
        return out(d)
    die("未知命令: " + c)
main()
PY
python3 /workspace/luckin.py tools
```

`tools` 那一步会把 8 个接口的完整参数打出来。参数拿不准时以它的输出为准，本文写法只是快速参考。

## 步骤

1. **定位**：调 `phone_data_read`，`kind=location`，拿 `lat` / `lon`。读不到就问用户「你在哪个商场/哪条路附近」，再 `python3 /workspace/luckin.py geo "地址"`。都没有就用 `ip` 命令的城市级坐标，并告诉用户不精确。
2. **选门店**：先看 `/workspace/luckin_profile.json` 里有没有 `store`。有就直接用，不再找；用户说「换一家」「不在老地方」时再找。没有就 `python3 /workspace/luckin.py shops LAT LON`，**直接取距离最近的一家**（`distance` 最小，单位公里），在确认时把名字和距离告诉用户；用户不满意再列 3–5 家让他挑。先看 `workStatus` 和 `workTimeEnd`：打烊中的店不要选，最近的关了就选还在营业的；全部打烊就如实告诉用户并给开门时间。`deptName` 过滤经常搜不到，优先只用坐标。
3. **记门店**：下单成功后把 `deptId`、门店名、门店经纬度写进 `luckin_profile.json` 的 `store`；下次一句话就能用。用户换店时覆盖它。
4. **搜商品**：用户点名了饮品就 `python3 /workspace/luckin.py search DEPTID 关键词`；没点名且 `luckin_profile.json` 里有 `drink`（含 `productId`、`skuCode`、`text`）就直接用那杯，不为默认口味再问一遍。
5. **定规格**：用户提了杯型/冰热/糖度/奶基，先 `detail PRODUCTID DEPTID` 看属性树，再用 `raw switchProduct '{"productId":...,"attributeId":...,"subAttr":{"attributeId":...},"operation":3}'` 逐项切，**每次都用上一步返回的新 skuCode**；最后的 `skuCode` 才是下单用的。
6. **算价**：`python3 /workspace/luckin.py preview DEPTID '[{"productId":123,"skuCode":"SP...","amount":1}]'`，读 `discountPrice`、`couponCodeList`。
7. **确认**：把门店、商品全称、规格、实付金额列给用户，等明确同意再下单。
8. **下单**：`python3 /workspace/luckin.py order DEPTID '[{"productId":123,"skuCode":"SP...","amount":1}]' 门店经度 门店纬度 '["券码"]'`。**经纬度用第 2 步门店的坐标，不是用户的位置**；`couponCodeList` 必须用第 6 步刚返回的，不能缓存。
9. **付款**：拿 `createOrder` 返回的 `payOrderUrl`（`weixin://wxpay/...`），用 `phone_open_link` 打开，让用户在微信里确认支付。`payOrderQrCodeUrl` 可能报「非法链接」，优先用 `payOrderUrl`；打不开再把链接给用户。
10. **取餐**：`python3 /workspace/luckin.py status ORDERID` 查支付状态和 `takeMealCodeInfo`，把取餐号告诉用户。用户没付就问一句，不要连着重下同一单。

## 常用配置

`/workspace/luckin_profile.json` 保存两件事（仅本地，不要外传）：

```json
{"store": {"deptId": 123456, "name": "XX 店", "lon": 101.7, "lat": 36.6},
 "drink": {"text": "生椰拿铁 大杯 冰 少甜", "productId": 2507, "skuCode": "SP..."}}
```

第一次下单成功后写进去；用户说「以后就喝这个」或「换一家」时更新。文件不存在就当作没有默认。价格仍以每次 `previewOrder` 为准，不要把旧价格当报价。

## 容易出错的地方

- 接口外层是 `{"code":0,"msg":"success","data":...}`，真正的内容在 `data` 里；`shops` 每条有 `workStatus`、`distance`（公里）。
- `queryShopList` 和 `createOrder` 都强制要经纬度；`createOrder` 用**门店**坐标。
- `switchProduct` 要 `operation: 3`，参数是 `attributeId` + `subAttr.attributeId`；每切一次 skuCode 都会变。
- 优惠券每单重新 preview 取，不能复用上一单的。
- `deptId` 是数字 ID，不是门店展示编号 `No.xxxx`。
- 瑞幸 MCP 网关按数字解析订单号，App 里的 20 位订单号会报 Overflow；只查本流程下单得到的 19 位 `orderId`。
- 门店快打烊（`workTimeEnd` 近了）先提醒，别下了取不到。
- 外送没有可靠的接口参数，只做自提；用户要外送就说明并建议用官方 App。

## 怎样算办成（核实证据）

- 下单：`createOrder` 返回 `orderId` 和支付链接；用户付完后 `status` 里订单是已支付/制作中，并带 `takeMealCodeInfo`。把取餐号原样给出。
- 点单前：门店、商品、规格、实付金额四项都经过用户确认。

## 什么时候停下交给用户

- 付款这一步（只把微信支付页打开，不代点确认）。
- 换门店、改商品、加购、改口味。
- token 缺失或失效（HTTP 401）：请用户重新登录 `open.lkcoffee.com/mcp` 拿新 token，不要自行猜测。
