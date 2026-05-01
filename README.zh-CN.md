# ikuai-router-skill

[English](README.md) · [中文](README.zh-CN.md)

[爱快（iKuai）](https://www.ikuai8.com/) 路由器私有 API
（`/Action/login` + `/Action/call`）的**通用 Agent Skill** + 独立 Python 库。

兼容任何加载 `SKILL.md` 清单的 Skill 运行时（Claude Skills、Hermes Agent、
自定义 LLM 工具层等）。`helpers/ikuai.py` 是纯 Python，除 `pyikuai` 外无其它
运行时依赖，可直接在脚本、Notebook 或服务里使用。

**已在 iKuai 3.7.8（IK-M50）真机上验证。**

## 覆盖范围

通过 Chrome DevTools Protocol 在真机上抓取并验证了 **105 个 `func_name`**，
分布在 14 个域：

- **状态 / 监控**：`sysstat`、`homepage`、接口/LANIP/应用流量、ARP
- **网络基础**：LAN、WAN、VLAN、DNS、IP/MAC/域名分组、DDNS、IGMPv6
- **DHCP**：服务、静态绑定、租约、MAC ACL
- **NAT / 端口映射**：`dnat` 增删改查、`netmap`、UPnP
- **路由**：静态路由、负载均衡 PCC
- **流控（QoS）**：MAC QoS、简单 QoS、应用流控
- **防火墙**：ACL、MAC ACL、连接数限制、dprotos、ALG
- **域名/URL 过滤**：URL 黑名单 / 关键字 / 重定向 / 替换、域名黑名单
- **VPN**：PPTP、L2TP、OpenVPN、IPsec、WireGuard、IKEv2
- **认证 / PPPoE**：webuser、webauth、pppuser、服务端、在线、计费日志
- **无线 / AC**：AP 服务、分组、在线客户端、网络优化
- **日志**：ARP、DHCP、Web 管理、PPP 认证、系统事件、WAN PPPoE
- **系统**：基础设置、进阶、远程控制、看门狗、升级、钉钉
- **工具**：测速、iperf、tcpdump、网络唤醒、cflow、设备控制

完整的 `(func_name, action, param_keys)` 目录在 `helpers/funcs.json`
（112 条）。

## 目录结构

```
ikuai-router-skill/
├── SKILL.md            # Skill 清单（frontmatter + 使用文档）
├── README.md
├── README.zh-CN.md
├── LICENSE             # MIT
├── .env.example
└── helpers/
    ├── __init__.py
    ├── ikuai.py        # Python 封装（14 个域模块）
    └── funcs.json      # 112 条 (func, action, param_keys)
```

把整个目录放到你的运行时所期望的 skills 路径下，或直接 `import` 使用
`helpers/ikuai.py`。

## 安装

```bash
pip install pyikuai
```

## 配置

复制 `.env.example` 为 `.env`（或在 shell / 运行时里直接设置）：

```bash
IKUAI_BASE_URL=http://192.168.1.1
IKUAI_USER=admin
IKUAI_PASS=你的路由器密码
```

## 用法

```python
from helpers.ikuai import IKuai

ik = IKuai()                       # 自动读环境变量、懒登录
print(ik.status.sysstat())         # → {verinfo, stream, cputemp}

# 端口映射的增删改查
rules = ik.nat.dnat_list()
ik.nat.dnat_add(
    comment="Web",
    interface="wan1",
    lan_addr="192.168.1.10",
    lan_port="80",
    wan_port="8080",
    protocol="tcp",
    src_addr="",
    enabled="yes",
)
ik.nat.dnat_toggle(id=7, enabled="no")
ik.nat.dnat_del(id=7)

# 没有显式封装的接口可走 ik.call(...)
ik.call("dhcp_static", "add", {
    "interface": "lan1",
    "ip_addr": "192.168.1.50",
    "mac": "aa:bb:cc:dd:ee:ff",
    "comment": "静态绑定",
    "enabled": "yes",
})
```

封装层自动处理：会话缓存、token 过期（`Result: 10014`）自动重登、把 iKuai
错误码转成可读的 `RouterAPIError`。

## 许可证

MIT，详见 [LICENSE](LICENSE)。

## 免责声明

iKuai 的 Web API 是私有未公开的，固件升级可能改变行为。本仓库在
**iKuai 3.7.8（IK-M50）** 上做了验证。在生产路由器上使用请自行评估风险——
删除、重启、防火墙规则等操作可能把你锁在路由器外面。
