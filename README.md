# video-to-motion

**剪一次，反复用。** 把一条剪好的视频做成可复用的动效模板，告别重复的剪辑工作。

Turn one finished video into a reusable motion template: learn its rhythm and structure, rebuild it with your own footage, words and music.

```
成片 ──▶ 量节奏和结构 ──▶ 汇报与确认 ──▶ 做成模板 ──▶ 换素材出新片 ──▶ 越用越好
```

这是一个给 AI 助手用的 Skill：一份工作流程（[SKILL.md](SKILL.md)）、一种蓝图格式和一个量片子的小脚本。早期版本，先把思路开放出来，欢迎提意见。

## 使用

1. 下载本仓库，把整个文件夹放进你的 AI 助手的 skills 目录。
2. 把成片和新素材交给助手，说一句：

   > 参考这段视频的节奏和结构，用我的素材做一个原创模板。

3. 看它的汇报，回答它的问题，然后验收。

只想量一条片子：

```sh
python3 scripts/measure.py your-video.mp4 --out blueprint
```

需要 Python 3.8+ 和 ffmpeg。

## 边界

- 学的是节奏和结构，不复制别人的画面、音乐、字体和文字。只处理你有权使用的素材。
- 切点检测只看画面变化，叠化和快速运动需要人工校正。
- 渲染方案不限定；开放格式可参考 [adunext/mep](https://github.com/adunext/mep) 和 [adunext/adudir-open](https://github.com/adunext/adudir-open)。

## License

[MIT](LICENSE)
