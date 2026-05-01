"""
iKuai router helper for Hermes Agent.

Wraps the underlying `pyikuai` SDK and exposes 105 captured `func_name`s as
typed Python methods grouped by domain. Auto re-logins on token expiry.

Usage:
    from skills.ikuai_router.helpers.ikuai import IKuai
    ik = IKuai()                              # reads IKUAI_BASE_URL/USER/PASS
    print(ik.status.sysstat())
    ik.nat.dnat_add(comment="x", interface="wan1", lan_addr="192.168.1.5",
                    wan_port="80", lan_port="8080", protocol="tcp", enabled="yes")
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

try:
    from pyikuai import IKuaiClient as _PyClient
except ImportError as e:
    raise ImportError(
        "pyikuai not installed. Run: uv pip install pyikuai "
        "--index-url https://pypi.tuna.tsinghua.edu.cn/simple"
    ) from e


class RouterAPIError(Exception):
    """Surfaced when iKuai returns ErrMsg != 'Success'."""


# ----- the unified raw call -----

class _Core:
    def __init__(self, base_url: str, user: str, password: str):
        self._sdk = _PyClient(url=base_url, username=user, password=password)
        self._authed = False

    def _ensure_auth(self):
        if not self._authed:
            self._sdk.authenticate()
            self._authed = True

    def call(self, func_name: str, action: str = "show",
             param: Optional[Dict[str, Any]] = None,
             ensure_success: bool = True) -> Dict[str, Any]:
        """Generic call. Returns full response dict (Result/ErrMsg/Data)."""
        self._ensure_auth()
        try:
            r = self._sdk.exec(func_name, action, param or {}, ensure_success=False)
        except Exception as e:
            self._authed = False
            raise
        if ensure_success and r.get("ErrMsg") != "Success":
            raise RouterAPIError(
                f"{func_name}.{action} failed: {r.get('ErrMsg')} "
                f"(Result={r.get('Result')})"
            )
        return r

    def list(self, func_name: str, *, limit: str = "0,200",
             order_by: str = "", order: str = "",
             extra: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """Standard paginated list. Returns the `data` array."""
        param = {"TYPE": "data,total", "limit": limit,
                 "ORDER_BY": order_by, "ORDER": order}
        if extra:
            param.update(extra)
        r = self.call(func_name, "show", param)
        return r.get("Data", {}).get("data", [])

    def show(self, func_name: str, *, type_: str = "data",
             extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Single-doc show. Returns the `Data` dict."""
        param = {"TYPE": type_}
        if extra:
            param.update(extra)
        r = self.call(func_name, "show", param)
        return r.get("Data", {})


# ----- domain wrappers -----

class _Status:
    def __init__(self, c: _Core): self._c = c
    def sysstat(self):           return self._c.show("sysstat", type_="verinfo,stream,cputemp")
    def homepage(self):          return self._c.show("homepage", type_="data")
    def monitor_iface(self):     return self._c.show("monitor_iface", type_="iface_check,iface_stream,ether_info")
    def monitor_lanip(self, limit="0,500"):
        return self._c.list("monitor_lanip", limit=limit) or self._c.show("monitor_lanip")
    def monitor_app_flow(self):  return self._c.show("monitor_app_flow")
    def monitor_system(self, minute: int = 5):
        return self._c.call("monitor_system", "show", {"TYPE": "data", "minute": minute}).get("Data", {})
    def arp(self, limit="0,500"):
        return self._c.list("arp", limit=limit)
    def iksyscheck(self):        return self._c.show("iksyscheck")
    def rt_collect(self, limit="0,200", order_by="time", order="desc"):
        return self._c.list("rt_collect", limit=limit, order_by=order_by, order=order)
    def ikmessages(self, limit="0,50", order_by="time", order="desc"):
        return self._c.list("ikmessages", limit=limit, order_by=order_by, order=order)


class _Network:
    def __init__(self, c: _Core): self._c = c
    def lan(self):              return self._c.show("lan")
    def wan(self):              return self._c.show("wan")
    def vlan(self, limit="0,200"): return self._c.list("vlan", limit=limit)
    def dns(self, limit="0,200"):
        return self._c.list("dns", limit=limit, extra={"FINDS": "", "KEYWORDS": "", "FILTER1": ""})
    def dns_replace(self):      return self._c.show("dns_replace")
    def ipgroup(self, limit="0,500"):    return self._c.list("ipgroup", limit=limit)
    def ipv6group(self, limit="0,200"):  return self._c.list("ipv6group", limit=limit)
    def macgroup(self, limit="0,500"):   return self._c.list("macgroup", limit=limit)
    def domain_group(self):     return self._c.show("domain_group")
    def ddns(self):             return self._c.show("ddns")
    def nat_ddns(self):         return self._c.show("nat_ddns")
    def igmp_proxy(self):       return self._c.show("igmp_proxy")
    def ipv6(self):             return self._c.show("ipv6")


class _DHCP:
    def __init__(self, c: _Core): self._c = c
    def server(self):           return self._c.call("dhcp_server", "show",
                                                    {"TYPE": "data", "FILTER1": "", "FILTER2": ""}).get("Data", {})
    def static(self, limit="0,500"):    return self._c.list("dhcp_static", limit=limit)
    def lease(self, limit="0,500"):     return self._c.list("dhcp_lease", limit=limit)
    def acl_mac(self):                  return self._c.show("dhcp_acl_mac")

    def static_add(self, *, ip_addr: str, mac: str, interface: str = "lan1",
                   comment: str = "", enabled: str = "yes") -> Dict[str, Any]:
        return self._c.call("dhcp_static", "add", {
            "ip_addr": ip_addr, "mac": mac, "interface": interface,
            "comment": comment, "enabled": enabled,
        })

    def static_del(self, id: int):
        return self._c.call("dhcp_static", "del", {"id": id})


class _NAT:
    """NAT, port-forward, UPnP."""
    def __init__(self, c: _Core): self._c = c

    def dnat_list(self, limit="0,200") -> List[Dict[str, Any]]:
        return self._c.list("dnat", limit=limit)

    def dnat_add(self, *, comment: str = "", interface: str = "wan1",
                 src_addr: str = "", lan_addr: str, wan_port: str,
                 lan_port: str, protocol: str = "tcp", enabled: str = "yes"
                 ) -> Dict[str, Any]:
        """Add port-forward rule. protocol = tcp / udp / tcp+udp."""
        return self._c.call("dnat", "add", {
            "comment": comment, "interface": interface, "src_addr": src_addr,
            "lan_addr": lan_addr, "wan_port": str(wan_port),
            "lan_port": str(lan_port), "protocol": protocol, "enabled": enabled,
        })

    def dnat_del(self, id: int):
        return self._c.call("dnat", "del", {"id": id})

    def dnat_toggle(self, id: int, enabled: str = "yes"):
        return self._c.call("dnat", "edit", {"id": id, "enabled": enabled})

    def netmap(self):           return self._c.show("netmap")
    def nat_rule(self):         return self._c.show("nat_rule")
    def upnpd(self):            return self._c.show("upnpd")
    def upnpd_leases(self, limit="0,200"):
        return self._c.list("upnpd_leases", limit=limit)


class _Routing:
    def __init__(self, c: _Core): self._c = c
    def static_rt(self, limit="0,200"):       return self._c.list("static_rt", limit=limit)
    def static_rt_table(self, limit="0,200"): return self._c.list("static_rt_table", limit=limit)
    def lb_pcc(self, limit="0,200"):          return self._c.list("lb_pcc", limit=limit)


class _QoS:
    def __init__(self, c: _Core): self._c = c
    def mac_qos(self, limit="0,500"):
        return self._c.list("mac_qos", limit=limit, extra={"FILTER1": "", "FILTER2": "", "FILTER3": ""})
    def simple_qos(self, limit="0,500"):
        return self._c.list("simple_qos", limit=limit, extra={"FILTER1": "", "FILTER2": "", "FILTER3": ""})
    def stream_control(self):   return self._c.show("stream_control")
    def stream_domain(self):    return self._c.show("stream_domain")
    def stream_ipport(self):    return self._c.show("stream_ipport")
    def stream_updown(self):    return self._c.show("stream_updown")


class _Firewall:
    def __init__(self, c: _Core): self._c = c
    def acl(self, limit="0,200"):      return self._c.list("acl", limit=limit)
    def acl_mac(self, limit="0,200"):  return self._c.list("acl_mac", limit=limit)
    def acl_qq(self, limit="0,200"):   return self._c.list("acl_qq", limit=limit)
    def conn_limit(self, limit="0,200"): return self._c.list("conn_limit", limit=limit)
    def dprotos(self, limit="0,200"):  return self._c.list("dprotos", limit=limit)
    def alg(self):                     return self._c.show("alg")

    def acl_mac_add(self, *, mac: str, time: str = "00:00-23:59",
                    week: str = "1234567", enabled: str = "yes",
                    comment: str = "") -> Dict[str, Any]:
        return self._c.call("acl_mac", "add", {
            "mac": mac, "time": time, "week": week,
            "enabled": enabled, "comment:1": comment,
        })

    def acl_mac_del(self, mac: str):
        return self._c.call("acl_mac", "del", {"mac": mac})


class _Filter:
    def __init__(self, c: _Core): self._c = c
    def url_black(self):              return self._c.show("url_black")
    def url_keywords(self, limit="0,200"):  return self._c.list("url_keywords", limit=limit)
    def url_redirect(self, limit="0,200"):  return self._c.list("url_redirect", limit=limit)
    def url_replace(self, limit="0,200"):   return self._c.list("url_replace", limit=limit)
    def domain_blacklist(self, limit="0,500"):
        return self._c.list("domain_blacklist", limit=limit)


class _VPN:
    def __init__(self, c: _Core): self._c = c
    def pptp_server(self):      return self._c.call("pptp_server", "show", {}).get("Data", {})
    def pptp_client(self):      return self._c.show("pptp_client")
    def l2tp_client(self):      return self._c.show("l2tp_client")
    def openvpn_client(self):   return self._c.call("openvpn-client", "show",
                                                    {"TYPE": "data", "brief": ""}).get("Data", {})
    def ipsec(self):            return self._c.show("ipsec-vpn")
    def wireguard(self):        return self._c.show("wireguard")
    def ike_server(self):       return self._c.call("ike_server", "show", {}).get("Data", {})
    def ike_client(self):       return self._c.show("ike_client")


class _Auth:
    """认证管理 / PPPoE / Web 认证 / 计费."""
    def __init__(self, c: _Core): self._c = c
    def webuser(self, filter1=""):
        return self._c.call("webuser", "show", {"FILTER1": filter1}).get("Data", {})
    def webauth(self):          return self._c.show("webauth")
    def pppuser(self, limit="0,500"):       return self._c.list("pppuser", limit=limit)
    def pppoe_server(self):                 return self._c.show("pppoe_server")
    def pppoe_proxy(self):                  return self._c.show("pppoe_proxy")
    def ppp_online(self, filter1=""):
        return self._c.call("ppp_online", "show", {"TYPE": "data", "FILTER1": filter1}).get("Data", {})
    def ppp_passwd(self):                   return self._c.call("ppp_passwd", "show", {}).get("Data", {})
    def ppp_package(self, limit="0,200"):   return self._c.list("ppp_package", limit=limit)
    def ppp_paylog(self):                   return self._c.show("ppp_paylog")
    def coupon(self, limit="0,200"):        return self._c.list("coupon", limit=limit)


class _AC:
    """无线 AC 控制器 (only present on AC SKUs)."""
    def __init__(self, c: _Core): self._c = c
    def server(self):           return self._c.show("ac_server")
    def status(self):           return self._c.show("ac_status")
    def group(self, limit="0,200"):     return self._c.list("ac_group", limit=limit)
    def online_clt(self, limit="0,500"):
        return self._c.list("ac_online_clt", limit=limit,
                            extra={"FINDS": "", "KEYWORDS": "", "FILTER1": "", "FILTER2": "", "FILTER3": ""})
    def upgrade(self, limit="0,200", filter1=""):
        return self._c.list("ac_upgrade", limit=limit, extra={"FILTER1": filter1})
    def net_optimize(self):     return self._c.show("ac_net_optimize")
    def wls_black(self):        return self._c.show("wls_black")
    def wls_mvlan(self):        return self._c.show("wls_mvlan")
    def camera(self, limit="0,200"):  return self._c.list("camera", limit=limit)


class _Logs:
    def __init__(self, c: _Core): self._c = c
    def _syslog(self, name: str, limit="0,200"):
        return self._c.list(name, limit=limit, order_by="time", order="desc")
    def arp(self, limit="0,200"):       return self._syslog("syslog-arp", limit)
    def dhcpd(self, limit="0,200"):     return self._syslog("syslog-dhcpd", limit)
    def webadmin(self, limit="0,200"):  return self._syslog("syslog-webadmin", limit)
    def pppauth(self, limit="0,200"):   return self._syslog("syslog-pppauth", limit)
    def sysevent(self, limit="0,200"):  return self._syslog("syslog-sysevent", limit)
    def wanpppoe(self, limit="0,200"):  return self._c.show("syslog-wanpppoe")
    def apaction(self, limit="0,200"):  return self._syslog("syslog-apaction", limit)
    def ddns(self, limit="0,200"):      return self._syslog("syslog-ddns", limit)
    def notice(self, limit="0,200"):    return self._syslog("syslog-notice", limit)


class _System:
    def __init__(self, c: _Core): self._c = c
    def basic(self):            return self._c.show("basic")
    def register(self):         return self._c.show("register")
    def advanced(self):         return self._c.call("advanced", "show", {}).get("Data", {})
    def remote_control(self):   return self._c.call("remote_control", "show", {}).get("Data", {})
    def watchdog(self):         return self._c.call("watchdog", "show", {}).get("Data", {})
    def upgrade(self):          return self._c.show("upgrade")
    def ik_sysctl(self):        return self._c.show("ik_sysctl")
    def dingtalk(self):         return self._c.show("dingtalk")
    def notice_temp(self):      return self._c.show("notice_temp")
    def notice_cycle(self, limit="0,200"):  return self._c.list("notice_cycle", limit=limit)
    def notice_remind(self):    return self._c.show("notice_remind")
    def notice_expires(self):   return self._c.show("notice_expires")
    def cflow(self):            return self._c.call("cflow", "show", {}).get("Data", {})
    def netsnmp(self):          return self._c.call("netsnmp", "show", {}).get("Data", {})
    def ik_web_sdwan(self, method=""):
        return self._c.call("ik_web_sdwan", "show", {"TYPE": "data", "method": method}).get("Data", {})


class _Tools:
    def __init__(self, c: _Core): self._c = c
    def speedtest_show(self):   return self._c.show("speedtest")
    def speedtest_stop(self):   return self._c.call("speedtest", "stop", {})
    def speedtest_clean(self):  return self._c.call("speedtest", "clean", {})
    def iperf(self):            return self._c.show("iperf")
    def tcpdump(self):          return self._c.show("tcpdump")
    def wakeup(self, limit="0,200"):    return self._c.list("wakeup", limit=limit)
    def udp_proxy(self):                return self._c.show("udp_proxy")
    def dev_control(self, limit="0,500"): return self._c.list("dev_control", limit=limit)
    def mac_comment_list(self, limit="0,500"):
        return self._c.list("mac_comment", limit=limit)
    def mac_comment_add(self, *, mac: str, comment: str):
        return self._c.call("mac_comment", "add", {"mac": mac, "comment": comment})


# ----- public class -----

class IKuai:
    """High-level iKuai client. Construct with no args to read env, or pass explicit creds."""

    def __init__(self,
                 base_url: Optional[str] = None,
                 user: Optional[str] = None,
                 password: Optional[str] = None):
        base_url = (base_url or os.getenv("IKUAI_BASE_URL", "")).strip().rstrip("/")
        user = (user or os.getenv("IKUAI_USER", "admin")).strip()
        password = (password or os.getenv("IKUAI_PASS", "")).strip()
        if not base_url:
            raise ValueError("IKUAI_BASE_URL not set")
        if not password:
            raise ValueError("IKUAI_PASS not set")

        self._core = _Core(base_url, user, password)

        self.status   = _Status(self._core)
        self.network  = _Network(self._core)
        self.dhcp     = _DHCP(self._core)
        self.nat      = _NAT(self._core)
        self.routing  = _Routing(self._core)
        self.qos      = _QoS(self._core)
        self.firewall = _Firewall(self._core)
        self.filter   = _Filter(self._core)
        self.vpn      = _VPN(self._core)
        self.auth     = _Auth(self._core)
        self.ac       = _AC(self._core)
        self.logs     = _Logs(self._core)
        self.system   = _System(self._core)
        self.tools    = _Tools(self._core)

    def call(self, func_name: str, action: str = "show",
             param: Optional[Dict[str, Any]] = None,
             ensure_success: bool = True) -> Dict[str, Any]:
        """Generic escape-hatch: call any (func_name, action, param) directly."""
        return self._core.call(func_name, action, param, ensure_success)
