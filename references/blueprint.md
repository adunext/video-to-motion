# 蓝图格式

`scripts/measure.py` 生成骨架，其余字段看片后补上。

```json
{
  "source": { "file": "travel.mp4", "duration": 64.2, "width": 1080, "height": 1440, "fps": 30 },
  "shots": [
    { "n": 1, "start": 0.0, "end": 1.4, "dur": 1.4, "pace": "quick", "role": "开场钩子", "note": "看出来的" }
  ],
  "sections": [
    { "name": "开场", "from": 0.0, "to": 6.0, "does": "几个最抓人的画面 + 主标题", "pace": "quick" },
    { "name": "展开", "from": 6.0, "to": 48.0, "does": "按地点推进，每处留一个长镜头", "pace": "mixed" },
    { "name": "收尾", "from": 48.0, "to": 64.2, "does": "放慢，合影定格，结束语", "pace": "hold" }
  ],
  "slots": [
    { "id": "hero", "kind": "video", "seconds": [1.2, 2.0], "wants": "稳定、主体清楚" },
    { "id": "title", "kind": "text", "max_chars": 10 },
    { "id": "accent", "kind": "color" },
    { "id": "music", "kind": "audio", "wants": "有使用权" }
  ],
  "questions": ["结尾缺一段素材：压短，还是补拍？"]
}
```

- 多视频流输入按文件顺序选择第一条非封面视频流；画面宽高、帧率、切点和缩略图均来自该流。
- `shots.start` / `shots.end`：参考成片的时间（秒），不是替换素材的源时间码。当前末段仍以容器时长收尾，若音频比画面长，需看片确认最后一帧与尾音范围。
- `source.width` / `source.height`：视频画面按 FFmpeg 识别的 90° / 270° 显示旋转修正后的像素宽高，与缩略图方向对应；不是缩略图尺寸，也不换算非方形像素的显示比例。
- `pace`：`quick`（短于 2 秒）、`mid`、`hold`（长于 6 秒）。阈值按片子调整。
- `note`：区分量出来的数据和看片得出的判断。
