# 跑一集的全流程

下面的顺序是代码要求的顺序，不是建议。每一步都会留下下一步要读的东西。

## 0. 环境自检

```bash
python -m ccp.cli doctor
```

想要的是五行 `[ok]`、没有 `[x]`。

## 1. 写清单

把 `examples/ep-demo.yaml` 复制到素材旁边，然后填四块：

- `sources` —— 一个文件一条，`author` 和 `license` 边填边写。
  现在填比事后翻浏览器历史便宜。
- `edl` —— 镜头表。**画面的时间只存在于这里**，别在别处再记一份。
- `lines` —— 脚本，一段一句，只给一个 `start` 起点。
- `cards` —— 想让它出现在屏幕上的数字，数字就写在里面。

## 2. 取素材，然后看清它

```bash
python -m ccp.cli download ep.yaml
python -m ccp.cli inspect  ep.yaml
```

`inspect` 会打印尺寸、帧率、时长、有没有音轨，以及 `cropdetect` 建议的 `crop=`。
同时写出 `chk/sheet_<名字>.jpg`——每个素材一张 12 帧联络表。
**剪之前先打开看**。这里是你能拦住这些东西的地方：

- 烧录字幕，后面必须裁掉；
- 上下黑边；
- 当静帧看着不错、放起来却是死镜头的画面（比如一段什么都没有的慢摇）；
- 素材比计划的 `ss + dur` 还短。

## 3. 画静帧

```bash
python -m ccp.cli assets ep.yaml
```

写出 `build/frame.png`（角标）、每种卡一张 PNG、`build/endcard.png`。
卡里的数字每改一次就重跑一次，代价是一秒。

## 4. 旁白

wav 已经在，就跳过。有 URL 的话：

```bash
python -m ccp.cli voice ep.yaml --tempo 1.25
```

拉取、重采样、测时长，写出 `vo/durs.json`。它会给两类警告：旁白总长超过片长，
或者最后一句结束得比画面早太多。这两件事通常说明「EDL 该多加一个镜头」，
而不是「语速该再压快一点」。

## 5. 合成

```bash
python -m ccp.cli build ep.yaml
```

按顺序做四件事：segments、concat、VO 混音、final。迭代时只做改动的那一段：

```bash
python -m ccp.cli build ep.yaml --stages segments   # 改了 EDL 之后
python -m ccp.cli build ep.yaml --stages final      # 只改了字幕之后
```

`--dry-run` 会把每一段的 ffmpeg 命令打印出来。画面不对时，那条命令是最快的排查入口。

## 6. 封面与竖版

```bash
python -m ccp.cli cover ep.yaml
python -m ccp.cli short ep.yaml
```

封面是从你自己的成片里截一帧，左侧渐变压暗，右边放字。改 `cover.ss` 换帧，
就一个数字，重跑一秒。

## 7. 发布文案

```bash
python -m ccp.cli publish ep.yaml
```

写出 `<slug>_publish.md`（给你看）和 `<slug>_publish.json`（给表单用）。
只要有素材没登记授权，文案开头就会写明。

## 真正会吃掉时间的坑

**先裁再缩放。** 用来去掉字幕条的 `crop=` 必须跑在通用的 `scale=-2:1080` 之前，
否则你先拿黑边一起缩放了，再裁就裁错位置。

**`cropdetect` 在 stderr 上说话。** 它把 `crop=W:H:X:Y` 写进日志，不是 stdout。
`ccp.ff.detect_crop` 因此去抓 stderr，并且只取最后一条。

**段比素材长会冻帧。** `ss + dur` 超过文件末尾，得到的是静止帧或者直接编码失败。
`build` 看到会警告，请当真。

**没音轨的素材要补一条静音轨。** 否则这一段的编码没有 audio 流可 map，
拼接出来就是混音里带窟窿。

**`subtitles` 滤镜按进程当前目录解析路径。** `build_final` 用 `cwd=build/` 跑 ffmpeg，
所以写一个纯文件名到处都能用。不要「优化」成 Windows 绝对路径，
`C:\` 里那个 `:` 会把滤镜参数切坏。

**concat 要重编码。** 来自略有差异的源的分段之间直接拷贝包体更快，
但会产生时间戳漂移。concat 这一步重编码就是为这个。

**字幕按字符分时，不按词。** 粗糙但能用：一句 10.5 秒、三个分句，
每个分句拿到与自身长度成正比的时间。一条字幕太长，是去改那句话，
不是去改 `max_chars`。

**竖版混音不加 `apad` 会被截短。** `-shortest` 会按最短流收尾，
加 `apad` 并锁 `-t` 总长，才不会出现 31 秒的计划变成 27 秒的成片。
