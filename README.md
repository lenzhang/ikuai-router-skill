# ikuai-router-skill

[English](README.md) · [中文](README.zh-CN.md)

A portable **agent skill** + standalone Python helper for the
[iKuai](https://www.ikuai8.com/) router private API
(`/Action/login` + `/Action/call`).

Drop-in compatible with any skill-style runtime that loads a `SKILL.md`
manifest (Claude skills, Hermes Agent, custom LLM tool layers, etc.). The
helper at `helpers/ikuai.py` is plain Python with no runtime dependencies
beyond `pyikuai` — use it directly from any script, notebook, or service.

Verified live against **iKuai 3.7.8 (IK-M50)**.

## What's covered

105 verified `func_name`s across 14 domains — captured live via Chrome
DevTools Protocol against a real device:

- **Status / monitor** — sysstat, homepage, iface/lanip/app flow, ARP
- **Network** — LAN, WAN, VLAN, DNS, IP/MAC/domain groups, DDNS, IGMPv6
- **DHCP** — server, static bindings, leases, MAC ACL
- **NAT / port-forward** — dnat list/add/del/toggle, netmap, UPnP
- **Routing** — static routes, load-balance PCC
- **QoS** — MAC/simple QoS, stream control
- **Firewall** — ACL, MAC ACL, conn limits, dprotos, ALG
- **Filter** — URL black/keyword/redirect/replace, domain blacklist
- **VPN** — PPTP, L2TP, OpenVPN, IPsec, WireGuard, IKEv2
- **Auth / PPPoE** — webuser, webauth, pppuser, server, online, paylog
- **Wireless / AC** — server, group, online clients, optimization
- **Logs** — ARP, DHCP, webadmin, ppp auth, syslog, WAN PPPoE
- **System** — basic, advanced, remote control, watchdog, upgrade, dingtalk
- **Tools** — speedtest, iperf, tcpdump, wakeup, cflow, dev_control

A complete `(func_name, action, param_keys)` catalog ships in
`helpers/funcs.json` (112 entries).

## Layout

```
ikuai-router-skill/
├── SKILL.md            # skill manifest (frontmatter + usage doc)
├── README.md
├── README.zh-CN.md
├── LICENSE             # MIT
├── .env.example
└── helpers/
    ├── __init__.py
    ├── ikuai.py        # Python wrapper (14 domain modules)
    └── funcs.json      # 112 (func, action, param_keys) entries
```

Place the folder wherever your runtime expects skills, or just import
`helpers/ikuai.py` from your own code.

## Install

```bash
pip install pyikuai
```

## Configure

Copy `.env.example` to `.env` (or set in your shell / runtime env):

```bash
IKUAI_BASE_URL=http://192.168.1.1
IKUAI_USER=admin
IKUAI_PASS=your-router-password
```

## Use

```python
from helpers.ikuai import IKuai

ik = IKuai()                       # reads env, lazy-logs-in
print(ik.status.sysstat())         # → {verinfo, stream, cputemp}

# port-forward CRUD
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

# anything else not wrapped
ik.call("dhcp_static", "add", {
    "interface": "lan1",
    "ip_addr": "192.168.1.50",
    "mac": "aa:bb:cc:dd:ee:ff",
    "comment": "static binding",
    "enabled": "yes",
})
```

The wrapper handles auth caching, automatic re-login on token expiry
(`Result: 10014`), and decodes iKuai error codes into readable
`RouterAPIError` messages.

## License

MIT — see [LICENSE](LICENSE).

## Disclaimer

The iKuai web API is private and undocumented; behavior may shift between
firmware revisions. Verified against **iKuai 3.7.8 (IK-M50)**. Use against
production routers at your own risk — destructive operations (`del`, sys
reboot, firewall rule changes) can lock you out.
