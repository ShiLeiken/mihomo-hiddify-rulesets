"""Convert PuthsenTaylor/Mihomo-RuleSets (Mihomo classical rule files) into
sing-box / Hiddify rule sets.

Output layout:
  <output>/json/*.json        sing-box rule-set source (version 2)
  <output>/import/*.json      Hiddify 路由规则导入包 + sing-box 配置片段
  <output>/import/hiddify.html 离线导入助手

Usage:
  python3 scripts/convert.py <upstream-root> <output-root> --repo OWNER/REPO
"""

import argparse
import ipaddress
import json
import re
import sys
from pathlib import Path

# 不是规则文件的上游目录
SKIP_DIRS = {"tests", "scripts", ".github"}

# 域名校验：允许多级、单标签（如 TLD "android"）、下划线、punycode
LABEL = r"[A-Za-z0-9_](?:[A-Za-z0-9_-]{0,61}[A-Za-z0-9_])?"
DOMAIN_RE = re.compile(rf"^{LABEL}(?:\.{LABEL})*$")

# Android 包名形态：首段全小写、至少两段
PACKAGE_RE = re.compile(r"^[a-z0-9_]+(?:\.[a-zA-Z0-9_]+)+$")

HEADER_COUNT_RE = re.compile(r"共\s*([\d,]+)\s*条")

# 分组顺序遵循上游 README「手动接入」的次序：
# LAN 前置 → Spotify → Google → Apple → Netflix → Disney → Emby → TikTok
# → Telegram → Meta → Twitter → AI → 国内直连 → Github。
# 子集（独立集）如需单独出口，须整组排在父集之前，默认不启用。
# 每组的规则文件按 _Process → _Domain → _IP 顺序引用（存在才引用）。
GROUPS = [
    ("lan", "局域网直连 · LAN", "direct", True),
    ("youtube", "YouTube 独立集（可选）", "proxy", False),
    ("gemini", "Gemini 独立集（可选）", "proxy", False),
    ("ytmusic", "YouTube Music 独立集（可选）", "proxy", False),
    ("spotify", "Spotify 代理", "proxy", True),
    ("google", "Google 代理", "proxy", True),
    ("apple", "Apple 代理", "proxy", True),
    ("netflix", "Netflix 代理", "proxy", True),
    ("disney", "Disney 代理", "proxy", True),
    ("emby", "Emby 代理", "proxy", True),
    ("tiktok", "TikTok 代理", "proxy", True),
    ("telegram", "Telegram 代理", "proxy", True),
    ("instagram", "Instagram 独立集（可选）", "proxy", False),
    ("whatsapp", "WhatsApp 独立集（可选）", "proxy", False),
    ("muse", "Muse（Meta AI）独立集（可选）", "proxy", False),
    ("meta", "Meta 代理", "proxy", True),
    ("grok", "Grok 独立集（可选）", "proxy", False),
    ("twitter", "Twitter 代理", "proxy", True),
    ("ai", "AI 代理", "proxy", True),
    ("domestic-direct", "国内直连 · Domestic-Direct", "direct", True),
    ("copilot", "Copilot 独立集（可选）", "proxy", False),
    ("github", "Github 代理", "proxy", True),
]

# 上游文件夹名 → 规则集基名
FOLDER_TO_BASE = {
    "AI": "ai",
    "Apple": "apple",
    "Disney": "disney",
    "Domestic-Direct": "domestic-direct",
    "Emby": "emby",
    "Github": "github",
    "Google": "google",
    "LAN": "lan",
    "Meta": "meta",
    "Netflix": "netflix",
    "Spotify": "spotify",
    "Telegram": "telegram",
    "TikTok": "tiktok",
    "Twitter": "twitter",
}

# Google 子集文件放在 Google 文件夹、Meta 子集放在 Meta 文件夹、
# Grok 在 Twitter、Copilot 在 Github，按文件名前缀归到独立基名。
SUBSET_PREFIXES = {
    "YouTube": "youtube",
    "Gemini": "gemini",
    "YTMusic": "ytmusic",
    "Instagram": "instagram",
    "WhatsApp": "whatsapp",
    "Muse": "muse",
    "Grok": "grok",
    "Copilot": "copilot",
}


def file_stem(folder: str, filename: str) -> str:
    """Google/YouTube_Domain.yaml -> youtube-domain"""
    stem = Path(filename).stem  # YouTube_Domain
    parts = stem.split("_")
    head = parts[0]
    if head in SUBSET_PREFIXES and folder != head:
        base = SUBSET_PREFIXES[head]
    else:
        base = FOLDER_TO_BASE.get(folder, folder.lower())
    suffix = "-".join(p.lower() for p in parts[1:])
    return f"{base}-{suffix}" if suffix else base


def parse_entry(raw: str, source: str, number: int):
    """把一条 Mihomo classical 条目解析成 sing-box headless 规则片段。

    返回 (kind, payload)：
      kind = "field"    payload = (field, value)
      kind = "logical"  payload = {"type": "logical", ...}
    """
    item = raw.strip()
    if item.startswith(("'", '"')) and item.endswith(("'", '"')) and len(item) > 1:
        item = item[1:-1].replace("''", "'")
    where = f"{source}:{number}"

    if item.startswith("AND,"):
        body = item[4:]
        if not (body.startswith("(") and body.endswith(")")):
            raise ValueError(f"{where}: 无法解析 AND 条目: {item!r}")
        inner = []
        for m in re.finditer(r"\(([A-Z0-9-]+),([^()]+)\)", body):
            kind, payload = parse_entry(f"{m.group(1)},{m.group(2)}", source, number)
            if kind != "field":
                raise ValueError(f"{where}: AND 中出现不支持的嵌套: {item!r}")
            inner.append(payload)
        if not inner:
            raise ValueError(f"{where}: AND 条目为空: {item!r}")
        return "logical", {"type": "logical", "mode": "and",
                           "rules": [field_rule(k, v) for k, v in inner]}

    kind, _, value = item.partition(",")
    if not value or not kind:
        raise ValueError(f"{where}: 无法解析条目: {item!r}")
    value = value.strip()
    if value.endswith(",no-resolve"):
        value = value[: -len(",no-resolve")]

    if kind in ("DOMAIN", "DOMAIN-SUFFIX"):
        value = value.lower()
        if not DOMAIN_RE.fullmatch(value):
            raise ValueError(f"{where}: 非法域名: {value!r}")
        return "field", ("domain" if kind == "DOMAIN" else "domain_suffix", value)
    if kind == "DOMAIN-KEYWORD":
        if "," in value:
            raise ValueError(f"{where}: 非法关键词: {value!r}")
        return "field", ("domain_keyword", value.lower())
    if kind in ("IP-CIDR", "IP-CIDR6"):
        try:
            return "field", ("ip_cidr", str(ipaddress.ip_network(value)))
        except ValueError as error:
            raise ValueError(f"{where}: 非法 CIDR: {value!r} ({error})") from error
    if kind == "PROCESS-NAME":
        return "field", ("process", value)
    raise ValueError(f"{where}: 不支持的规则类型: {kind!r}")


def field_rule(field: str, value: str) -> dict:
    """把单个字段归一成 headless 规则；PROCESS-NAME 双写进程名与包名。"""
    if field == "process":
        return {"type": "logical", "mode": "or", "rules": [
            {"process_name": [value]}, {"package_name": [value]}]}
    return {field: [value]}


def convert_file(path: Path) -> dict:
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    if not lines or lines[0].strip() != "payload:" and not any(
            ln.strip() == "payload:" for ln in lines[:5]):
        raise ValueError(f"{path}: 找不到 payload: 头")

    header_count = None
    for ln in lines[:5]:
        m = HEADER_COUNT_RE.search(ln)
        if m:
            header_count = int(m.group(1).replace(",", ""))
            break

    domain_fields = {"domain": [], "domain_suffix": [], "domain_keyword": [], "ip_cidr": []}
    seen = set()
    process_values = []
    logical_rules = []
    total = 0

    for number, line in enumerate(lines, 2):
        line = line.strip()
        if not line or line.startswith("#") or line == "payload:":
            continue
        if not line.startswith("- "):
            raise ValueError(f"{path}:{number}: 不是列表条目: {line!r}")
        kind, payload = parse_entry(line[2:], str(path), number)
        total += 1
        if kind == "logical":
            logical_rules.append(payload)
            continue
        field, value = payload
        if field == "process":
            if ("process", value) not in seen:
                seen.add(("process", value))
                process_values.append(value)
            continue
        if (field, value) not in seen:
            seen.add((field, value))
            domain_fields[field].append(value)

    if header_count is not None and total != header_count:
        raise ValueError(
            f"{path}: 头注条数 {header_count} 与实际解析 {total} 不一致")

    rules = []
    main_rule = {k: v for k, v in domain_fields.items() if v}
    if main_rule:
        rules.append(main_rule)
    if process_values:
        rules.append({"process_name": list(process_values)})
        rules.append({"package_name": list(process_values)})
    rules.extend(logical_rules)
    if not rules:
        raise ValueError(f"{path}: 规则集为空")
    return {"version": 2, "rules": rules}, total


def collect_sources(upstream: Path):
    """返回 {基名: (排序键, 路径)}，并检查文件齐全、无重复。"""
    found = {}
    for folder in sorted(p for p in upstream.iterdir()
                         if p.is_dir() and p.name not in SKIP_DIRS):
        for yaml in sorted(folder.glob("*.yaml")):
            stem = file_stem(folder.name, yaml.name)
            if stem in found:
                raise ValueError(f"规则集重名: {stem} ({yaml} 与 {found[stem][1]})")
            kind_order = {"process": 0, "domain": 1, "ip": 2}
            suffix = stem.rsplit("-", 1)[-1]
            found[stem] = (kind_order.get(suffix, 3), yaml)
    return found


def srs_url(repo: str, branch: str, name: str, cdn: bool) -> str:
    if cdn:
        return f"https://cdn.jsdelivr.net/gh/{repo}@{branch}/srs/{name}.srs"
    return f"https://raw.githubusercontent.com/{repo}/{branch}/srs/{name}.srs"


def build_import_json(found, repo: str, branch: str, cdn: bool) -> dict:
    entries = []
    index = 0
    for base, label, outbound, enabled in GROUPS:
        names = [n for n in (f"{base}-process", f"{base}-domain", f"{base}-ip")
                 if n in found]
        if not names:
            continue
        entries.append({
            "1": index, "2": enabled, "3": label,
            "4": 0 if outbound == "proxy" else 1,
            "5": [srs_url(repo, branch, n, cdn) for n in names],
        })
        index += 1
    entries += [
        {"1": index, "2": True, "3": "builtin:bypassLan"},
        {"1": index + 1, "2": False, "3": "builtin:systemDirect"},
        {"1": index + 2, "2": False, "3": "builtin:blockAds"},
        {"1": index + 3, "2": True, "3": "builtin:bypassRegion"},
    ]
    return {"1": entries}


def build_singbox_fragment(found, repo: str, branch: str, cdn: bool) -> dict:
    rule_set, rules = [], []
    for base, label, outbound, _enabled in GROUPS:
        names = [n for n in (f"{base}-process", f"{base}-domain", f"{base}-ip")
                 if n in found]
        if not names:
            continue
        for n in names:
            rule_set.append({
                "type": "remote", "tag": f"mihomo-{n}", "format": "binary",
                "url": srs_url(repo, branch, n, cdn), "update_interval": "1d",
            })
        rules.append({
            "rule_set": [f"mihomo-{n}" for n in names],
            "action": "route", "outbound": outbound,
        })
    return {"route": {"rule_set": rule_set, "rules": rules}}


def build_hiddify_html(found, repo: str, branch: str) -> str:
    groups = []
    for base, label, outbound, enabled in GROUPS:
        names = [n for n in (f"{base}-process", f"{base}-domain", f"{base}-ip")
                 if n in found]
        if names:
            groups.append({"label": label, "outbound": outbound,
                           "enabled": enabled, "files": names})
    data = json.dumps({"repo": repo, "branch": branch, "groups": groups},
                      ensure_ascii=False)
    return HTML_TEMPLATE.replace("__DATA__", data)


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>Mihomo-RuleSets → Hiddify 导入助手</title>
<style>
  body { font-family: system-ui, sans-serif; max-width: 760px; margin: 2rem auto; padding: 0 1rem; }
  h1 { font-size: 1.3rem; }
  .item { padding: .35rem 0; border-bottom: 1px solid #eee; }
  label { cursor: pointer; }
  .out { display: inline-block; font-size: .8rem; color: #fff; border-radius: 4px;
         padding: 0 .4em; margin-left: .5em; background: #4a7cf7; }
  .out.direct { background: #2ea44f; }
  button { padding: .5rem 1.2rem; margin: 1rem .5rem 0 0; cursor: pointer; }
  textarea { width: 100%; height: 8rem; margin-top: 1rem; font-size: .75rem; }
  .hint { color: #666; font-size: .85rem; line-height: 1.6; }
</style>
</head>
<body>
<h1>Mihomo-RuleSets → Hiddify 导入助手</h1>
<p class="hint">勾选需要的规则组，选择下载地址来源，然后「复制规则 JSON」并在 Hiddify
<b>设置 → 路由 → ⚠⋮</b> 菜单选<b>「从剪贴板导入规则」</b>；或「下载 JSON」后用<b>「从文件导入规则」</b>。
远程 SRS 会按 Hiddify 自己的周期自动刷新，只需导入一次。<br>
⚠ 导入会替换现有自定义路由列表（保留节点订阅），如需备份请先在同一菜单「保存规则到文件」。
内置规则已按 Hiddify 默认开关放在末尾（局域网与地区直连开启，系统服务直连与广告拦截关闭）。</p>
<p class="hint">
  <label><input type="radio" name="src" value="raw" checked> GitHub Raw</label>
  <label><input type="radio" name="src" value="cdn"> jsDelivr 加速</label>
</p>
<div id="groups"></div>
<button onclick="copyJson()">复制规则 JSON</button>
<button onclick="downloadJson()">下载 JSON</button>
<textarea id="out" readonly placeholder="生成的规则 JSON 会显示在这里"></textarea>
<script>
const DATA = __DATA__;
const el = document.getElementById('groups');
DATA.groups.forEach((g, i) => {
  const div = document.createElement('div');
  div.className = 'item';
  const cls = g.outbound === 'direct' ? 'direct' : '';
  div.innerHTML = `<label><input type="checkbox" data-i="${i}" ${g.enabled ? 'checked' : ''}>
    ${g.label}</label><span class="out ${cls}">${g.outbound}</span>
    <span class="hint">${g.files.join(' / ')}</span>`;
  el.appendChild(div);
});
function baseUrl() {
  const cdn = document.querySelector('input[name=src]:checked').value === 'cdn';
  return cdn
    ? `https://cdn.jsdelivr.net/gh/${DATA.repo}@${DATA.branch}/srs/`
    : `https://raw.githubusercontent.com/${DATA.repo}/${DATA.branch}/srs/`;
}
function buildJson() {
  const base = baseUrl();
  const entries = [];
  let idx = 0;
  document.querySelectorAll('input[data-i]:checked').forEach(cb => {
    const g = DATA.groups[+cb.dataset.i];
    entries.push({ "1": idx++, "2": true, "3": g.label,
      "4": g.outbound === 'proxy' ? 0 : 1,
      "5": g.files.map(f => base + f + '.srs') });
  });
  entries.push({ "1": idx++, "2": true, "3": "builtin:bypassLan" });
  entries.push({ "1": idx++, "2": false, "3": "builtin:systemDirect" });
  entries.push({ "1": idx++, "2": false, "3": "builtin:blockAds" });
  entries.push({ "1": idx++, "2": true, "3": "builtin:bypassRegion" });
  return JSON.stringify({ "1": entries }, null, 2);
}
function copyJson() {
  const text = buildJson();
  document.getElementById('out').value = text;
  navigator.clipboard.writeText(text).then(
    () => alert('已复制，可在 Hiddify「从剪贴板导入规则」中使用'),
    () => { document.getElementById('out').select(); alert('自动复制失败，请手动复制文本框内容'); });
}
function downloadJson() {
  const blob = new Blob([buildJson()], { type: 'application/json' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'hiddify-rules.json';
  a.click();
}
</script>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("upstream", type=Path, help="Mihomo-RuleSets 仓库根目录")
    ap.add_argument("output", type=Path, help="输出目录")
    ap.add_argument("--repo", default="OWNER/REPO",
                    help="发布仓库，形如 owner/name（生成下载链接用）")
    ap.add_argument("--branch", default="release", help="规则发布分支")
    args = ap.parse_args()

    found = collect_sources(args.upstream)
    if not found:
        raise SystemExit("未找到任何规则文件")

    json_dir = args.output / "json"
    import_dir = args.output / "import"
    json_dir.mkdir(parents=True, exist_ok=True)
    import_dir.mkdir(parents=True, exist_ok=True)

    total = 0
    for name, (_order, path) in sorted(found.items()):
        data, entries = convert_file(path)
        (json_dir / f"{name}.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        total += entries
        print(f"  {name}: {entries} 条")

    for cdn, suffix in ((False, "raw"), (True, "cdn")):
        (import_dir / f"hiddify-{suffix}.json").write_text(
            json.dumps(build_import_json(found, args.repo, args.branch, cdn),
                       ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (import_dir / f"sing-box-{suffix}.json").write_text(
            json.dumps(build_singbox_fragment(found, args.repo, args.branch, cdn),
                       ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (import_dir / "hiddify.html").write_text(
        build_hiddify_html(found, args.repo, args.branch), encoding="utf-8")

    print(f"共 {len(found)} 份规则集，{total} 条规则，输出到 {args.output}")


if __name__ == "__main__":
    main()
