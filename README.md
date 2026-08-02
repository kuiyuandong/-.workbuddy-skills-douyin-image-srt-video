# douyin-image-srt-video

把一组**有序图片** + 一个 **SRT 字幕/配音稿** 自动生成 **9:16 竖屏短视频**，适用于抖音 / 小红书 / B站 / 蝴蝶号引流。

## 流程

- 用 edge-tts 按 SRT 每条 cue 合成配音，并精确对齐到时间槽（不足补静音、超出加速）；
- ffmpeg 给每张图做适配：竖图 Ken Burns 微运镜，横图「模糊背景 + 居中主图」；
- 套剪映模板近似调色 + 段间 0.2s 叠化转场；
- 烧录 ASS 字幕（微软雅黑 58px 亮黄加粗 + 粗黑描边 + 阴影，自动换行，底部居中）；
- 拼接成 1080×1920 MP4。

纯本地 ffmpeg + 免费 edge-tts，**不消耗 VideoGen credits**；如需品牌音色（腾讯云 TTS 101001），恢复资源包后替换合成步骤即可。

## 用法

```bash
python scripts/build.py --srt 稿.srt --out 成片.mp4 \
    开头.png 大纲01.png 大纲02.png ... 结尾.png
```

> 在装有 edge-tts 的 venv 中运行（如 `binaries/python/envs/default`）。
> 图片按**传入顺序**对应 SRT 时间轴，不要依赖文件名排序（中文码点顺序会乱）。

## 依赖

- ffmpeg 8.x（libx264 + aac）
- Python + edge-tts

完整流水线与踩坑记录见 `SKILL.md`。

## 发布前事实核对（考试类内容必做）

若 SRT 含考试 / 政策 / 官方说法，出片前必须用官方大纲逐条核对：

- **图片型 PDF（无文字层）**：`pdftotext` / `pdfplumber` 抽不到字（只得到分页符）。处理法：
  1. 用 `pymupdf` 逐页转 PNG：`pip install pymupdf` 后 `python scripts/pdf_to_png.py 源.pdf 输出目录/`；
  2. 让用户在关键页截屏，直接 Read 读图（更快，且模型支持看截图）。
- **模型能看截图**：图片型 PDF 抽不出字 ≠ 不能看图。转 PNG 或截屏后逐页 Read 核对即可。
- 核对结论标注：✅ 确认 / ⚠️ 无依据 / ❌ 错误。
- **"对比去年"口径**（如比例 4:6→5:5、了解/熟悉/掌握三级合一）只在该口径下成立，口播须点明"对比去年"，否则观众易误以为是今年官方原文。
- 避免非官方叫法（如"科目四"），改用准确表述（如"考试内容分级取消：了解/熟悉/掌握三级统一为掌握"）。
- 用户确认改后的 SRT 再跑 `build.py`。

## 图片型 PDF 源处理（实测）

- 今天实测：用户给的 2026 笔试大纲是图片型 PDF，`pdftotext` 只得到分页符；`pdftoppm` 未安装。
- 可靠方案：装 `pymupdf`，用 `scripts/pdf_to_png.py` 逐页渲染 PNG → 逐页 Read 核对事实。
- 或直接让用户截屏相关页，Read 读图（本会话模型支持看图）。
