# mika-luckin-coffee

给 [Mika](https://github.com/wangzan101/Mika)（安卓 AI 助手）用的瑞幸咖啡点单插件：说一句「来杯咖啡」，它在后台读定位、找最近门店、按你的默认口味下单，把微信支付页打开，最后把取餐号给你。

> **非官方项目。** 与瑞幸咖啡（Luckin Coffee）无任何关联，未获其授权或认可。数据全部来自瑞幸官方 AI 开放平台（[open.lkcoffee.com/mcp](https://open.lkcoffee.com/mcp)），使用者需自备账号 token 并遵守官方条款。「瑞幸」「luckin coffee」及相关标识归其所有者。

## 工作方式

- Mika 0.1.52 的插件工具只接受 `.sh`，在手机系统 shell 里运行；系统没有 curl/python，`nc` 也不带 TLS，连不上 HTTPS。
- 所以本插件是**技能型**：`SKILL.md` 让 Mika 的后台任务用沙箱 `run_command` 跑一段内嵌的 python3 脚本（`/workspace/luckin.py`），由它调用瑞幸 MCP 的 8 个接口。
- 定位用 Mika 自带的 `phone_data_read kind=location`（真实 GPS/融合定位）；读不到才退回地址地理编码或 IP 粗定位。
- 付款永远由用户在微信里完成，插件只负责打开支付页。

## 环境要求

- Mika 0.1.33 及以上（技能插件），建议 0.1.52。
- 一个瑞幸开放平台的 Bearer token：手机浏览器打开 <https://open.lkcoffee.com/mcp> 登录后自动生成。
- 可选：高德 Web 服务 key（<https://lbs.amap.com/>），让「说地址找店」更准。

## 安装

```bash
python build.py
# 产物：dist/com.hua.luckin-coffee-<version>.zip
adb push dist/com.hua.luckin-coffee-<version>.zip /sdcard/Download/
```

在 Mika 里：**设置 → 高级 → 插件 → 安装插件**，选中这个 zip，启用。

## 第一次使用

1. 把 token 存成手机上一行文本，例如 `Download/luckin_token.txt`（也可以把文件直接发给 Mika）。
2. 对 Mika 说「帮我点杯瑞幸」。它会引导你把 token 放进工作区（`/workspace/.luckin_token`），并把工具脚本写好。
3. 可选：高德 key 存成 `/workspace/.amap_key`。

## 行为

- **门店**：没有常用门店时直接选距离最近的一家；有 `luckin_profile.json` 就用存下的。
- **饮品**：用户点名就搜；没点名且存过默认饮品就直接用。第一次下单成功后会把门店和饮品记进 `/workspace/luckin_profile.json`。
- **下单前**：门店、商品全称、规格、实付金额会先报给用户，确认后才下单。
- **支付**：用 `payOrderUrl`（`weixin://`）拉起微信，用户确认付款。
- **取餐**：`queryOrderDetailInfo` 查支付状态和取餐号。

## 安全

- token 绑定瑞幸账号，**能真实下单扣款**，不要分享、不要提交到任何仓库。插件只把它留在手机本地的工作区。
- 脚本不打印 token；出错信息会截断。
- 只支持自提；外送接口参数未确证，技能会拒绝并建议用官方 App。

## 致谢

- [Mika](https://github.com/wangzan101/Mika)：宿主与工具协议。
- [smart-luckin](https://github.com/AD207warlord/smart-luckin)（MIT）：地址转坐标、`operation:3` 链式切规格、券码每单重取这些经验来自它。
- 瑞幸 AI 开放平台提供的 MCP 接口。

## 许可

[MIT](LICENSE)。仅授权本项目代码；瑞幸商标、商品图片等不在此许可范围内。
