# 果剧社发布仓库

每版构建（用户上传包或 Muse 修改包）都在这里发布：Release 更新日志 + APK + 配套源码，
仓库根 `app-update.json` 是 App「检查软件更新」读取的清单（加速镜像下载、SHA-256 校验）。

Core 热更新在另一个仓库：cooingbird/guojushe-core-updates（GitHub Actions 自动合并发布）。

## 发布新版

```bash
python3 scripts/publish_release.py --apk <apk> --source <source.zip> \
    --version-code <code> --version-name <name> --changelog-file changelog.md
```
