"""Layered device classification from protocol signatures, hostnames, ports and vendor profiles."""

from dataclasses import dataclass
import re


UNKNOWN = "Dispositivo não identificado"

SERVER_DESCRIPTIONS = (
    "windows server", "ubuntu server", "proxmox", "vmware esxi", "esxi",
    "hyper-v", "truenas", "freenas", "synology", "qnap", "asustor", "idrac", "ilo",
    # 9600 is shared by Windows client and Server; it cannot establish a role.
    "build 20348",
)
WORKSTATION_DESCRIPTIONS = (
    "windows 10", "windows 11", "workstation",
    # 19041/19042 are shared with Server releases; retain explicit client builds.
    "build 19043", "build 19044", "build 19045",
    "build 22000", "build 22621", "build 22631",
)
SERVER_WEB_TITLES = (
    "proxmox", "vmware esxi", "vsphere", "idrac", "integrated lights-out",
    "hpe ilo", "synology", "diskstation", "truenas", "freenas", "qnap", "asustor",
    "windows admin center", "iis windows server", "apache2 ubuntu default page",
    "apache2 debian default page",
)
PRINTER_TEXT = (
    "printer", "jetdirect", "impressora", "laserjet", "officejet", "deskjet",
    "ecotank", "brother", "kyocera", "ricoh", "lexmark", "xerox", "epson",
)
CCTV_TEXT = (
    "dvr", "nvr", "cftv", "hikvision", "dahua", "ip camera", "network camera",
    "netcamera", "axis camera", "axis communications",
)
VOIP_TEXT = (
    "telefone ip", "ip phone", "voip", "yealink", "polycom", "fanvil",
    "audiocodes", "issabel", "freepbx", "3cx", "grandstream",
)
SWITCH_TEXT = ("switch", "procurve", "swos", "edgeswitch", "instanton")
ROUTER_TEXT = (
    "router", "routeros", "mikrotik", "webfig", "pfsense", "opnsense",
    "fortigate", "fortios", "sonicwall", "archer", "cibersegurança",
)
AP_TEXT = ("access point", "wireless ap", "airmax", "wireless access point", "omadaeap", "omada ap")

DEVICE_SIGNATURES = (
    ("Impressora", PRINTER_TEXT),
    ("CFTV", CCTV_TEXT),
    ("Telefonia IP", VOIP_TEXT),
    ("Switch", SWITCH_TEXT),
    ("Roteador / Firewall", ROUTER_TEXT),
    ("Access Point / Wi-Fi", AP_TEXT),
)


def _hostname_pattern(prefixes):
    # Abbreviations must be an entire component or followed by a numeric ID:
    # AD01/SRV-ARQUIVOS are conventions; ADMIN/APPLE are ordinary words.
    return re.compile(r"(?:^|[-_])(?:" + prefixes + r")(?:[0-9][a-z0-9]*)?(?=$|[-_])")


HOSTNAME_RULES = (
    (re.compile(r"(?:^|[-_])(?:npi|brn|brw)[0-9a-f]{4,}(?=$|[-_])"), "Impressora"),
    (re.compile(r"(?:^|[-_])(?:imp|prn|printer|laserjet|epson)[a-z0-9]*(?=$|[-_])"), "Impressora"),
    (_hostname_pattern("cam|ipc|dvr|nvr|cftv|hikvision|dahua"), "CFTV"),
    (_hostname_pattern("sip|voip|ramal|yealink|grandstream|pabx"), "Telefonia IP"),
    (re.compile(r"(?:^|[-_])(?:(?:switch|procurve|aruba)(?:[0-9][a-z0-9]*)?|sw(?![a-z]*ing\b)[0-9a-z]*)(?=$|[-_])"), "Switch"),
    (_hostname_pattern("rt|rtr|router|gw|gateway|fw|firewall|mikrotik|pfsense|fortigate"), "Roteador / Firewall"),
    (_hostname_pattern("ap|uap|unifi|wifi|wlan|omadaeap|eap"), "Access Point / Wi-Fi"),
    (re.compile(r"(?:^|[-_])(?:srv|serv|server|idrac|nas)[a-z0-9]*(?=$|[-_])"), "Servidor"),
    (_hostname_pattern("dc|ad|sql|db|fs|fileserver|pve|esxi|hyperv|truenas|synology"), "Servidor"),
    (_hostname_pattern("desktop|laptop|win|macbook|imac|pc|nb|note|notebook|wks|workstation|estacao|micro|pdv|caixa"), "Estação"),
    # Corporate asset/sector-prefixed workstation convention (e.g. 20102-mecanica4, 20401-adm)
    (re.compile(r"^[0-9]{4,6}-(?!srv|serv|sw|switch|imp|prn|cam|ap\b)[a-z]{2,}[a-z0-9]*$"), "Estação"),
)

VENDOR_FALLBACK_RULES = (
    ("Switch", ("hp procurve", "procurve", "3com", "datacom", "allied telesis", "extreme networks")),
    ("Access Point / Wi-Fi", ("hpe aruba", "aruba networks", "ubiquiti", "ruckus", "cambium")),
    ("Roteador / Firewall", ("mikrotik", "routerboard", "fortinet", "sonicwall", "watchguard", "sophos", "juniper", "palo alto", "s4 cibersegurança", "cisco", "h3c", "huawei", "tp-link", "d-link", "mercusys")),
    ("Impressora", ("ricoh", "epson", "seiko epson", "canon", "brother", "kyocera", "zebra", "lexmark", "xerox", "konica minolta", "oki", "pantum", "dymo")),
    ("CFTV", ("hikvision", "dahua", "axis", "intelbras", "hanwha", "uniview", "vivotek", "ezviz", "motorola")),
    ("Telefonia IP", ("yealink", "grandstream", "polycom", "fanvil", "snom", "audiocodes", "khomp", "avaya", "mitel")),
    ("Servidor", ("asustor", "synology", "qnap", "supermicro", "netapp", "vmware", "proxmox")),
    ("IoT / Smart TV", ("control id", "topdata", "henry", "dimep", "espressif", "tuya", "sonoff", "shelly", "lg electronics", "samsung electronics", "tcl", "roku", "hisense", "philips", "aoc")),
    ("Estação", ("dell", "lenovo", "asus", "msi", "micro-star", "gigabyte", "asrock", "acer", "intel", "realtek", "broadcom", "qualcomm", "mediatek", "foxconn", "hon hai", "usi", "universal global", "digibras", "digiboard", "positivo", "vaio", "compal", "quanta", "wistron", "pegatron", "liteon", "azurewave", "chicony", "hewlett packard", "hp inc", "apple", "microsoft")),
)


@dataclass(frozen=True)
class _Evidence:
    category: str
    strength: int
    reason: str


def _signature(text, signatures):
    """Match complete words/phrases: 'ilo' must never match 'pilot'."""
    for signature in signatures:
        if re.search(r"(?<!\w)" + re.escape(signature) + r"(?!\w)", text):
            return signature
    return None


def _resolve(evidence):
    if not evidence:
        return None
    strongest = max(item.strength for item in evidence)
    winners = [item for item in evidence if item.strength == strongest]
    categories = sorted({item.category for item in winners})
    reasons = "; ".join(dict.fromkeys(item.reason for item in winners))
    if len(categories) > 1:
        return UNKNOWN, "Baixa", "Evidências contraditórias: " + reasons
    return categories[0], "Alta" if strongest == 2 else "Média", reasons


def estimate_os_from_ttl(ttl):
    """Estimate the TCP/IP stack family from an IPv4 ICMP Echo Reply TTL."""
    if isinstance(ttl, bool) or not isinstance(ttl, int) or not 1 <= ttl <= 255:
        return "Não disponível"
    if ttl <= 64:
        return f"Linux / Embarcado (TTL {ttl})"
    if ttl <= 128:
        return f"Windows (TTL {ttl})"
    return f"Rede / Cisco (TTL {ttl})"


def classify_device(description, ports, pjl=None, onvif=None, sip=None, *,
                    ssh=None, web=None, ftp=None, ssdp=None, netbios=None,
                    dns=None, rdp=None, ssl_cn=None, name=None, vendor=None, ttl=None):
    """Return category, qualitative confidence and the actual winning evidence."""
    evidence = []
    ports = set(ports or ())
    vendor_lower = (vendor or "").casefold()

    def add(category, strength, reason):
        evidence.append(_Evidence(category, strength, reason))

    def signatures(value, source, groups):
        text = (value or "").casefold()
        for category, patterns in groups:
            matched = _signature(text, patterns)
            if matched:
                add(category, 2, f'{source}: assinatura "{matched}" ({category})')

    signatures(description, "Descrição SNMP", DEVICE_SIGNATURES + (
        ("Servidor", SERVER_DESCRIPTIONS), ("Estação", WORKSTATION_DESCRIPTIONS),
    ))
    signatures(web, "Título Web", DEVICE_SIGNATURES + (("Servidor", SERVER_WEB_TITLES),))
    # Distribution names and generic FTP products identify software, not roles.
    for value, source in ((ssh, "Banner SSH"), (ftp, "Banner FTP")):
        signatures(value, source, (
            ("Servidor", ("proxmox", "vmware esxi", "truenas", "freenas")),
            ("Switch", ("cisco switch", "swos", "edgeswitch")),
            ("Roteador / Firewall", ("routeros", "pfsense", "opnsense", "fortigate", "fortios")),
        ))
    if pjl:
        add("Impressora", 2, "Resposta do protocolo PJL: equipamento de impressão")
    if onvif:
        add("CFTV", 2, "Resposta ONVIF: equipamento de vídeo")
    if sip:
        add("Telefonia IP", 1, "Resposta SIP: função de telefonia; tipo físico não confirmado")
    if _signature((ssdp or "").casefold(), ("smart tv", "tizen", "webos", "roku")):
        add("IoT / Smart TV", 1, "Resposta SSDP de Smart TV ou mídia")

    hostname_sources = [
        (name, "Hostname SNMP"),
        (netbios, "NetBIOS"),
        (dns, "DNS reverso (PTR)"),
        (rdp, "Certificado RDP"),
        (ssl_cn, "Certificado TLS"),
    ]
    if web and re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{1,63}", web.strip()):
        hostname_sources.append((web, "Título Web"))

    for raw_name, source in hostname_sources:
        hostname = (raw_name or "").strip().casefold().rstrip(".")
        if not re.fullmatch(r"[a-z0-9_][a-z0-9_.-]{0,252}", hostname):
            continue
        host = hostname.split(".", 1)[0]
        for pattern, category in HOSTNAME_RULES:
            if pattern.search(host):
                add(category, 1, f'{source}: convenção de nome "{host}" ({category})')
                break

    resolved = _resolve(evidence)
    if resolved:
        return resolved

    # Level 3: Service ports combined with context when no protocol/hostname signature matched.
    if ports & {9100, 515, 631} and not (ports & {445, 3389}):
        return "Impressora", "Média", "Porta de serviço de impressão ativa (9100/515/631)"
    if ports & {554, 8000, 37777} and not (ports & {445, 3389}):
        return "CFTV", "Média", "Porta de vídeo/CFTV ativa (554/8000/37777)"
    if 5060 in ports and not (ports & {445, 3389}):
        return "Telefonia IP", "Média", "Porta SIP (5060) ativa"
    if ports & {1433, 3306, 5432, 8006} or (53 in ports and ports & {445, 3389, 88, 389}):
        return "Servidor", "Média", "Portas de serviço de servidor/banco de dados/DNS ativas"
    if ports & {445, 3389}:
        if any(token in vendor_lower for token in ("asustor", "synology", "qnap", "netapp", "hyper-v", "vmware", "proxmox")):
            return "Servidor", "Média", "Serviço SMB/RDP em equipamento de armazenamento/virtualização"
        return "Estação", "Média", "Serviço Windows SMB/RDP ativo (445/3389)"
    if any(token in vendor_lower for token in ("hyper-v", "vmware", "proxmox")) and (ports & {22, 80, 443, 8080, 8443}):
        return "Servidor", "Média", "Máquina virtual com serviços de rede ativos"

    # Level 4: Vendor / OUI hardware profile and ICMP TTL stack fallback when ports are closed or generic.
    os_hint = estimate_os_from_ttl(ttl)
    if vendor_lower and vendor_lower not in ("desconhecido", "fabricante não mapeado"):
        for category, tokens in VENDOR_FALLBACK_RULES:
            matched = next((token for token in tokens if token in vendor_lower), None)
            if matched:
                suffix = f" · {os_hint}" if os_hint != "Não disponível" else ""
                return category, "Baixa", f'Perfil de fabricante "{vendor}" ({category}){suffix}'

    if os_hint != "Não disponível":
        if 129 <= ttl <= 255:
            return "Roteador / Firewall", "Baixa", f"Estimativa por pilha TCP/IP: {os_hint}"
        if 65 <= ttl <= 128:
            return "Estação", "Baixa", f"Estimativa por pilha TCP/IP: {os_hint}"
        return UNKNOWN, "Baixa", f"Pilha {os_hint}; evidências insuficientes para definir função"

    if ports:
        return UNKNOWN, "Baixa", "Portas TCP abertas não confirmam o tipo ou a função do equipamento"
    if vendor:
        return UNKNOWN, "Baixa", "Fabricante pelo MAC não confirma o tipo ou a função do equipamento"
    return UNKNOWN, "Baixa", "Evidências insuficientes para definir categoria"
