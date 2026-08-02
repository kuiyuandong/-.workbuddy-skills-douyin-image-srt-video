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
