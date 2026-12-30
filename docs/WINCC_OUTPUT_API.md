# WinCC 数据输出接口（v1）

> 用户 2026-12-30：预留接口，以后把数据输出到别的地方；去向没定，先按最大的可能性做。只读，没有写值接口。
> 仓库是公开的：下面的地址、位号都是编的，真实密钥不进仓库。

## 1. 别的系统来取

系统管理员在「MPP MES → 设置 → 数据输出接口」里「加一个系统」，得到一把 `mwo_` 开头的密钥（只显示一次）。每个请求带：

```
GET https://mica.example/api/wincc-out/v1/latest
Authorization: Bearer mwo_…
```

时间一律 UTC 毫秒整数。对方要信任服务器的根证书（`https://服务器/ca.crt`，核对指纹后导入），不要关掉证书检查。

| 接口 | 参数 | 返回 |
|---|---|---|
| `/status` | | `{now, sources:[{code, name, state, last_at, period_ms}]}` |
| `/points` | `points` `source` `format` | `[{id, source, item_id, alias, name_zh, name_sr, name_en, unit, kind, decimals, lo, hi}]` |
| `/latest` | `points` `source` `format` | `[{id, source, item_id, value, quality, good, fresh, at, unit, alarm}]`。`fresh=false`（断线、坏质量、停更）时 `value` 是 null，**不给旧值** |
| `/history` | `points`（1～8 个）`start` `end` `step`（秒，可不填）`format` | `{step, series:[{id, t, avg, min, max}]}`，最多 1500 段；没有数据的是 null，不补 0。最近约 71 秒还没存好，要最新的用 `/latest` |
| `/faults` | | WinCC 当前故障 `{now, total, items}`，最多 500 条 |
| `/faults/history` | `from` `to` `limit`（≤ 200） | `{items}` |
| `/events` | `limit`（≤ 1000） | 本系统的超限和断线 |

`points=1,2,3`，`source=A`，`format=json`（默认）或 `csv`。

| 状态 | 意思 |
|---|---|
| 401 | 密钥不对、停用、过期或 IP 不许可（不说明是哪一种） |
| 403 | 这把密钥没有开这项内容 |
| 404 | 点不存在，或不在许可范围里 |
| 422 | 参数不对，或一次要的历史太多（原始样本 ≤ 50 万） |
| 429 | 太频繁，按 `Retry-After` 等。每把密钥历史 6 次/分，其余合计 90 次/分 |

## 2. 主动推送

「加推送目标」：每隔 5～3600 秒 `POST` 一次 JSON：

```json
{"schema": "mica-wincc-out/1", "sent_at": 1798700000000, "push_id": 1,
 "values": [{"id": 3, "source": "A", "item_id": "DEMO_FLOW", "value": 80.2, "quality": 192, "good": true, "fresh": true, "at": 1798699999000, "unit": "m³/h", "alarm": null}]}
```

- 对方 5 秒内回 2xx 算收到。失败不补发，下次发最新的；连续失败会放慢，最慢 5 分钟一次。不跟随跳转。
- 填了签名密钥时带 `X-MICA-Timestamp` 和 `X-MICA-Signature: sha256=…`，值 = HMAC-SHA256(密钥, 时间戳 + "." + 正文原文)。对方要核对，并拒绝时间戳太旧的。
- 不能发到本机、链路本地、组播地址；内网地址可以。

## 3. 没做的

MQTT、OPC UA、直接写对方数据库。需要时可以由对方来取，或加一个接收推送再转发的小程序。
