# china-clip-pipeline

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
最后一条是你的判断，见 [docs/COMPLIANCE.md](docs/COMPLIANCE.md)。

## 安装

- Python 3.9+
- ffmpeg / ffprobe 在 `PATH`，或用 `FFMPEG_BIN`、`FFPROBE_BIN` 指过去
- 一个衬线字体：有 Georgia 就用（Windows/macOS 自带），没有就退到 DejaVu Serif

```bash
pip install -r requirements.txt
python -m ccp.cli doctor
```

## 跑一集

```bash
cp examples/ep-demo.yaml my-episode.yaml      # 改素材、EDL、脚本
python -m ccp.cli download my-episode.yaml
python -m ccp.cli inspect  my-episode.yaml    # 规格 + 12 帧联络表 + 建议 crop
python -m ccp.cli assets   my-episode.yaml
python -m ccp.cli build    my-episode.yaml
python -m ccp.cli cover    my-episode.yaml    # 1280x720
python -m ccp.cli short    my-episode.yaml    # 1080x1920
python -m ccp.cli publish  my-episode.yaml
```

每一步都可重入：已渲染的分段会复用，改一个镜头只重渲一个镜头。`--force` 强制重渲，
`--dry-run` 只打印 ffmpeg 命令。

## 清单长什么样

```yaml
sources:
  tap: {file: src/tap.mp4, author: "…", license: "permission"}
edl:                                            # 镜头表
  - {src: tap, ss: 100.0, dur: 2.0}
  - {src: tap, ss: 30.0,  dur: 4.0, card: card_bill.png, card_at: [1160, 600]}
lines:                                          # 一段一句
  - {id: S1, start: 2.0, text: "A tap. One tonne of water…", vo: vo/S1.wav}
```

旁白只填 `start`，字幕按「该句音频时长 × 字符占比」自动分句卡时间——不写逐句时间码。
`lines[].url` 可以让 `ccp voice` 帮你把 wav 拉下来并按 `--tempo` 变速。

## 几个设计取舍

- **分段缓存**。剪辑是迭代出来的，每次都从头渲一集是浪费时间；已完成的段直接复用。
- **字幕按字符占比分时**。粗糙但有效，比维护逐条时间码可靠。
- **封面用自己成片的截帧**。`cover:ss` 是一个数字，改到满意为止，一秒一次。
- **竖版保方形居中**。不做 16:9 主版的裁切，也不做放大虚化填满；黑带上放字。
- **发布与上传解耦**。输出文案而不是调接口，失败模式可控。

## 目录

```
ccp/        包本体（ff / config / media / voice / subtitle / timeline / cards / shorts / publish）
examples/   一份可直接复制的完整清单
docs/       RUNBOOK（顺序与踩坑）、COMPLIANCE（版权与条款）、BROWSER-UPLOAD（若要半自动）
```

## 协议

MIT，见 [LICENSE](LICENSE)。
