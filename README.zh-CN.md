# china-clip-pipeline

[English](README.md) · **中文**

**素材进，英文成片出。**

把「中文素材 → 英文解说纪录片短片」这套手工流程，做成一个声明式的工具链。
一集 = 一个 YAML 文件；切点、调色、角标、数据卡、旁白落点、硬字幕、封面、
竖版切片、发布文案，全部从这一个文件派生出来。

```
  sources ──download──┐
                      ▼
              inspect / crop  ──  先看清素材到底是什么
                      ▼
         assets  ──  角标 + 数据卡 + 片尾卡 + 封面（Pillow）
                      ▼
         build   ──  分段 → 拼接 → 旁白混音 → loudnorm + SRT
                      ▼
         short   ──  1080x1920 卡片版竖版
                      ▼
         publish ──  标题 / 简介 / 章节 / 署名清单
```

## 它做什么，不做什么

做：按你给的清单取素材、把素材的真实规格摊开给你看、按 EDL 剪、按落点放旁白、
压字幕、出静帧、出可直接核对的发布文案。

不做：上传、登录账号、抓别人的频道、替你判断「我能不能转这段素材」。
最后一条是你的判断，见 [docs/COMPLIANCE.zh-CN.md](docs/COMPLIANCE.zh-CN.md)。

## 安装

- Python 3.9+
- ffmpeg / ffprobe 在 `PATH`，或用 `FFMPEG_BIN`、`FFPROBE_BIN` 指过去
- 一个衬线字体：有 Georgia 就用（Windows/macOS 自带），没有就退到 DejaVu Serif

```bash
pip install -r requirements.txt
python -m ccp.cli doctor      # 缺什么会直接告诉你
```

`doctor` 检查五样东西：ffmpeg、ffprobe、Pillow、PyYAML、yt-dlp。全部 `[ok]` 才算能跑。

## 跑一集

```bash
cp examples/ep-demo.yaml my-episode.yaml      # 改素材、EDL、脚本
python -m ccp.cli download my-episode.yaml    # 素材拉进 src/
python -m ccp.cli inspect  my-episode.yaml    # 规格 + 12 帧联络表 + 建议 crop
python -m ccp.cli assets   my-episode.yaml    # 角标、数据卡、片尾卡
python -m ccp.cli build    my-episode.yaml    # 正片
python -m ccp.cli cover    my-episode.yaml    # 1280x720 封面
python -m ccp.cli short    my-episode.yaml    # 1080x1920 竖版
python -m ccp.cli publish  my-episode.yaml    # 发布文案 md + json
```

每一步都可重入：已渲染的分段会复用，改一个镜头只重渲一个镜头。`--force` 强制重渲，
`--dry-run` 只打印 ffmpeg 命令而不执行。

## 清单长什么样

```yaml
sources:
  tap: {file: src/tap.mp4, author: "…", license: "permission"}
edl:                                            # 镜头表，画面时间只在这里
  - {src: tap, ss: 100.0, dur: 2.0}
  - {src: tap, ss: 30.0,  dur: 4.0, card: card_bill.png, card_at: [1160, 600]}
lines:                                          # 一段一句，只填起始秒
  - {id: S1, start: 2.0, text: "A tap. One tonne of water…", vo: vo/S1.wav}
```

旁白只填 `start`，字幕按「该句音频时长 × 字符占比」自动分句卡时间——不写逐句时间码。
`lines[].url` 可以让 `ccp voice` 帮你把 wav 拉下来，并按 `--tempo 1.25` 变速后再测时长。

## 各阶段在做什么

**inspect**：跑一遍 `cropdetect`，并为每个素材写一张 12 帧联络表（`chk/sheet_<名字>.jpg`）。
打开看一眼，能在剪之前发现：烧录字幕、黑边、看着像好镜头其实是废镜头的空镜、
以及比你计划的 `ss + dur` 还短的素材。

**segments**：把每个素材统一到同一个尺寸、同一个帧率、同一套调色，再叠角标
和可选的数据卡（按时码出现和消失）。

**final**：一次性的重编码。旁白轨与源声按低电平混合，`loudnorm` 压到 −14 LUFS，
再用 libass 烧硬字幕。

**cover**：拿你自己的成片截一帧，左侧渐变压暗，右边放大字。画面上不写集数编号。

**short**：画面保持方形居中，字放在上下黑带上——不是把 16:9 主版裁一刀，
也不是放大虚化填满。

## 四种数据卡

`stat` / `bars` / `columns` / `lines`。都是 Pillow 画的，不是截图，所以
数字跟着脚本一起进版本控制，改一个数重画一次只要一秒。

## 几个设计取舍

- **分段缓存**。剪辑是迭代出来的，每次都从头渲一集是浪费时间；已完成的段直接复用。
- **字幕按字符占比分时**。粗糙但有效，比维护逐条时间码可靠。
- **封面用自己成片的截帧**。`cover.ss` 是一个数字，改到满意为止，一秒一次。
- **竖版保方形居中**。不做 16:9 主版的裁切，也不做放大虚化填满；黑带上放字。
- **发布与上传解耦**。输出文案而不是调接口，失败模式可控。

## 代码长什么样

```
ccp/
  ff.py        找 ffmpeg / ffprobe，封装 run / probe / duration / detect_crop
  config.py    Episode 数据模型：读 YAML、校验、派生时长和路径、拼署名
  media.py     download（yt-dlp 包装）和 inspect（规格 + 联络表）
  voice.py     按 lines[].url 拉 wav → 变速 → 测时长 → 写 vo/durs.json
  subtitle.py  断句装箱 + 按字符占比分摊时间 + 生成 SRT
  timeline.py  核心四段：segments → concat → vo → final
  cards.py     字体、调色板、四种卡、角标、片尾卡、封面、竖版字卡
  shorts.py    竖版合成：方形画面 + 每拍独立透明字卡 + 片尾卡 + 混音
  publish.py   章节、简介、元数据，落成 md 和 json
  cli.py       argparse 子命令入口
```

一条主线：**配置对象进去，ffmpeg 命令出来**。每个模块只做一件事，
所以哪一步画面不对，基本能一眼定位到是哪个模块的参数。

## 目录

```
ccp/        包本体
examples/   一份可直接复制的完整清单
docs/       RUNBOOK（顺序与踩坑）、COMPLIANCE（版权与条款）、BROWSER-UPLOAD（若要半自动）
            三份都有对应的 `.zh-CN.md`
```

## 参与

小而集中的补丁欢迎：一种新卡型、一个裁切小工具、一条字幕规则。
请保持「清单是唯一事实来源」——一个功能如果需要数字，那个数字属于 YAML，不属于代码。

## 协议

MIT，见 [LICENSE](LICENSE)。
