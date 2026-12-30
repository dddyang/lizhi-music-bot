# 李志数字档案馆（纯静态版）

零后端、零流媒体流量、零隐私数据，直接托管到 **Cloudflare Pages** 即可永久免费访问。

## 包含功能
1. **📚 数字档案馆**：35 张唱片、529 首音频编目、487 份歌词全文检索、同歌多版本对比、一键跳 `@libimusic` 听歌
2. **🎆 跨年与影像时间轴**：2007—2025 历年跨年/大型现场与全部 74 部影像归档
3. **🎴 歌词金句卡片生成器**：纯前端 Canvas 渲染，4 套纸感主题，900×1200 高清 PNG 一键下载
4. **🎯 乐迷记忆测验**：基于曲库动态生成 10 题（看歌词猜歌名 / 猜专辑 / 猜年份），不含群验证原题

## 更新数据
```bash
python scripts/build_archive.py
```

## 部署到 Cloudflare Pages
在 Cloudflare Pages 项目设置里：
- **构建命令**：留空（纯静态）
- **输出目录**：`archive_site`

## 本地预览
```bash
python -m http.server 8765 --directory archive_site
```
浏览器打开 `http://localhost:8765`
