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

## 标准 .motion 格式要求

本 Skill 的标准模板交付物是**可换素材、可预览、可重复出片的 `.motion` 模板包**。分析脚本只生成 `blueprint.json` 和 `shots.jpg`，不负责打包或渲染；蓝图、普通工程目录和 MP4 都不能改后缀充当模板。按 [MotionGit 开放格式规范](https://motiongit.com/spec) 制作，按目标宿主实际支持的运行方式验收。

### 1. 封装与清单

- `.motion` 是 ZIP，`motion.json` 必须在包根目录，不套一层项目文件夹。模板使用 `format: "motiongit-template"`；`adudir-motion-project` 是一期视频的可编辑工程，不是可分发模板，结构见 [阿杜导演 .motion 格式文档](https://github.com/adunext/adudir-open/blob/main/docs/motion-format.md)。
- 清单必填核心字段：`format`、`specVersion`、`template`（稳定 `id`、版本 `version`、名称 `name`）、`runtime`（明确 `profile`；本 Skill 的可运行交付必须有该 profile 所需的真实入口）、`output`（正整数宽高，帧率用正整数 `fps.num` / `fps.den`，按需要声明时长策略及边界）。
- 当前模板**内容层**版本为 `0.1.0-draft.1`，结构用 [motion.json Schema](https://motiongit.com/schema/motion/0.1.json) 校验。MotionGit 的 `1.0.0-rc.1` / `personal-download-v1` 是另行定义的个人下载外层，不填进内容清单；源模板包不放个人 Key、会话或私有素材，也不冒充平台签名下载包。

下面是 **`html-canvas/1` 内容清单示例**，不是完整模板，所有声明文件都需要实际打包：

```json
{
  "$schema": "https://motiongit.com/schema/motion/0.1.json",
  "format": "motiongit-template",
  "specVersion": "0.1.0-draft.1",
  "template": { "id": "my-video-template", "version": "1.0.0", "name": "我的视频模板" },
  "runtime": { "profile": "html-canvas/1", "entry": "src/index.html" },
  "parameters": { "schema": "params.schema.json", "defaultPreset": "presets/demo.json" },
  "output": {
    "width": 1920, "height": 1080, "fps": { "num": 30, "den": 1 },
    "durationPolicy": "fixed", "durationSeconds": 6
  },
  "ai": { "entry": "guide.json", "guide": "guide.json" },
  "license": { "file": "licenses/TEMPLATE-LICENSE.txt" },
  "permissions": { "network": false }
}
```

### 2. 槽位、素材与运行

- 将蓝图里的文字、照片、视频、口播、配乐、配色等可变内容接到实际可替换的参数或槽位，而非写死在示例里。用 `params.schema.json` 声明类型、必填项和容量，用 `presets/demo.json` 提供一组合法输入；在 `guide.json` 写明适用场景、所需素材、缺失处理、可用画幅和时长。
- 清单中的入口、参数、预设、样例、素材和许可等引用必须能通过包内相对路径找到。随包素材写明来源和许可；冻结交付时建议附 `integrity.json` 核对文件和 SHA-256，外部依赖标明版本与所需环境。不要打包原参考片、个人素材或无再分发权的音乐、字体。仍显示样例素材的页面元素按规范标记 `data-film-sample`，换上用户素材后移除标记。
- 按目标宿主选择并声明运行方式。MotionGit `html-canvas/1` 参考接口为 `window.renderFrame(frame, inputs)`（整数帧），阿杜导演 `adudir.page/1` 页面接口为 `window.film.frame(t)`（秒）；两者不能混写或互相冒充。相同输入应能独立、重复渲染同一帧，不能依赖系统时钟或顺序播放。声音如何接入和混音也按目标运行方式明确交代，不静默丢弃。

### 3. 交付前验收

1. **静态检查**：确认 ZIP 根清单、Schema、入口和包内引用；排除重复或越界路径、个人信息和密钥。有完整性清单就核验散列；静态检查不得执行包内任意代码或触发付费服务。
2. **实际制作**：在干净工作目录解包，保留原模板不变。用另一套有授权的素材替换至少一项主内容，在声明支持的宿主中预览、导出；检查视觉变化、切点、字幕安全区、时长和声音。宣称支持的画幅分别验收。
3. **准确交付**：明确列出模板包、可编辑工程和成片中实际交付了哪些，说明已测宿主、版本及限制。只通过结构检查不等于能运行；没有验证导出就标注未验证，不写成已通过。

## 边界

- 学的是节奏和结构，不复制别人的画面、音乐、字体和文字。只处理你有权使用的素材。
- 切点检测只看画面变化，叠化和快速运动需要人工校正。
- 渲染方案不限定，但 `.motion` 的运行方式必须与目标宿主相符。[MEP](https://github.com/adunext/mep) 是协作编辑协议，不是 `.motion` 文件格式。

## License

[MIT](LICENSE)
