# 脱敏镜像

原仓库保留个人原件及私有历史，同目录的 `.example` 文件用于公开导出。
公开镜像恢复常规文件名，保留数据、计算结果和课件讲义；报告身份栏留空，
原始照片改为占位框。课件讲义按原样保留，不属于个人报告脱敏范围。

逐文件规则见 [导出清单](public-mirror-manifest.json)。`keep` 为原样保留，
`example` 为使用脱敏副本，`omit` 为仅本地保留，`add` 为新增导出工具或文档。
不要从整个工作区或旧 Git 历史复制文件来代替这份清单。

在项目根目录运行：

```powershell
python -m pip install -r requirements-public.txt
python scripts/export_public_mirror.py --dest ../physics-public --dry-run
python scripts/export_public_mirror.py --dest ../physics-public --init-git
python scripts/export_public_mirror.py --dest ../physics-public --audit-only
```

目标目录必须不存在或为空。工具只读取清单中的文件，建立全新历史，不设置远程、
不推送，也不修改原仓库的提交历史。`--private-audit` 可指定本地检查用的 JSON，
其中 `terms` 为私密匹配词、`image_hashes` 为原图 RGB 像素的 SHA-256；该文件不导出。

清单的 `source` 指明原仓库中的安全副本，`path` 为镜像中的正常文件名。
镜像中的清单改用正常文件名作来源，因此也可以再次导出。新增或改动报告后，
需同步脱敏副本及清单，并重新检查 PDF。忽略规则不会清除原仓库旧提交中的内容；
未来公开的是新镜像仓库。

数据处理安装 `requirements.txt` 后使用原有脚本入口。公开版本不读取或复制
原始照片，计算公式与私有版本一致。报告用 XeLaTeX 编译，字体沿用原模板。
两个可选的光路图转换工具需要 PATH 中的 Node.js 及项目可解析的 `sharp` 包。

本地检查预览、私密匹配词及原件核对记录放在已忽略的 `.tmp/privacy-audit/`。
