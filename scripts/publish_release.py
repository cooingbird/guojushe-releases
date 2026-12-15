#!/usr/bin/env python3
"""果剧社发布：把一轮构建发到 GitHub 仓库 cooingbird/guojushe-releases。

每轮（用户上传包或 Muse 修改包）都走这个脚本：
Release（更新日志 + APK + 源码 zip）+ 仓库根 app-update.json，
App 的「检查软件更新」读 app-update.json，走加速镜像下载 APK。

用法:
  python3 publish_release.py --apk <apk> --source <source.zip> \
      --version-code 3102 --version-name 3.3.33 --changelog-file changelog.md

令牌经 Muse 安全存储的 custom.github-token 连接器注入，本脚本不接触令牌原文。
"""
import argparse, hashlib, json, os, sys, urllib.error, urllib.request

sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import add_surrogate_to_request  # noqa: E402

REPO = "cooingbird/guojushe-releases"
HOSTS = ["api.github.com", "uploads.github.com"]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        raise RuntimeError("redirect refused")


def call(method, url, data=None, ctype="application/json"):
    body = json.dumps(data, ensure_ascii=False).encode() if isinstance(data, (dict, list)) else data
    req = urllib.request.Request(url, data=body, method=method)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    if body:
        req.add_header("Content-Type", ctype)
    add_surrogate_to_request(req, "custom.github-token", allowed_hosts=HOSTS)
    try:
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=300) as r:
            raw = r.read()
            return r.status, (json.loads(raw.decode()) if raw.strip() else {})
    except urllib.error.HTTPError as e:
        try:
            payload = json.loads(e.read().decode())
        except Exception:
            payload = {}
        return e.code, payload


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def put_file(path, local, msg):
    import base64
    s0, p0 = call("GET", f"https://api.github.com/repos/{REPO}/contents/{path}")
    body = {"message": msg, "content": base64.b64encode(open(local, "rb").read()).decode()}
    if s0 == 200 and p0.get("sha"):
        body["sha"] = p0["sha"]
    s, p = call("PUT", f"https://api.github.com/repos/{REPO}/contents/{path}", body)
    assert s in (200, 201), (path, s, p)
    print("put", path, s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apk", required=True)
    ap.add_argument("--source", required=True)
    ap.add_argument("--version-code", type=int, required=True)
    ap.add_argument("--version-name", required=True)
    ap.add_argument("--changelog-file", required=True)
    args = ap.parse_args()

    changelog = open(args.changelog_file, encoding="utf-8").read().strip()
    tag = f"app-v{args.version_code}"
    apk_name = os.path.basename(args.apk)
    src_name = os.path.basename(args.source)

    # 已有同 tag Release 则复用（补传资产前需先删同名资产，这里直接报错提示人工处理）
    s, rel = call("GET", f"https://api.github.com/repos/{REPO}/releases/tags/{tag}")
    if s == 200:
        print(f"Release {tag} 已存在: {rel['html_url']}，如需重发请先删除该 Release")
        raise SystemExit(1)
    s, rel = call("POST", f"https://api.github.com/repos/{REPO}/releases", {
        "tag_name": tag,
        "name": f"果剧社 {args.version_name} ({args.version_code})",
        "body": changelog,
        "draft": False, "prerelease": False,
    })
    assert s == 201, (s, rel)
    rid = rel["id"]
    print("release", rel["html_url"])

    urls = {}
    for path, name in ((args.apk, apk_name), (args.source, src_name)):
        s, p = call("POST",
                    f"https://uploads.github.com/repos/{REPO}/releases/{rid}/assets?name={name}",
                    open(path, "rb").read(), "application/octet-stream")
        assert s == 201, (name, s, p)
        urls[name] = p["browser_download_url"]
        print("asset", name, urls[name])

    manifest = {
        "versionCode": args.version_code,
        "versionName": args.version_name,
        "changelog": changelog,
        "apkUrl": urls[apk_name],
        "sourceUrl": urls[src_name],
        "sha256": sha256(args.apk),
        "size": os.path.getsize(args.apk),
        "releaseUrl": rel["html_url"],
    }
    tmp = "/tmp/app-update.json"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    put_file("app-update.json", tmp, f"app update {args.version_name} ({args.version_code})")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
