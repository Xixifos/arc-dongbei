# 弧线东北

一套从零制作「固定弧线 + 鼓点硬切 + 词卡」风格短片的规则和工具。

仓库里带了一份完整示例配置：《弧线东北》。它是一支约 24.04 秒、1920×1080、24 fps 的写实电影感短片：36 个镜头，每个镜头的主体上缘都落在同一条圆弧上；切点卡在配乐的鼓点上；词卡依次为 There’s / more to / discover / Northeast China ｜ 中国东北；标题署名为 Xixifos；片尾最后约 10 帧淡出到黑。代码按 MIT 许可证开源（作者 Xixifos）。图像和视频由你选用的**图像生成工具**、**视频生成工具**完成（需要支持图生视频，并尽量锁定首帧），本仓库只提供检测、对位、变速裁切、字幕和混音脚本。

更细的步骤、全部示例提示词和 36 镜动势表见 [`docs/从零制作教程.md`](docs/从零制作教程.md)、[`docs/storyboard.md`](docs/storyboard.md)、[`prompts/`](prompts/)。

## 流程总览

1. 从自己的音乐里检测或手动标注切点与 BPM，写成镜头表。
2. 定统一圆弧和美术，用母版写每镜关键帧提示词。
3. 出关键帧，检测弧线，不合格就重出或做几何校正。
4. 以对位后的关键帧为第一帧做图生视频，只写局部动作。
5. 按切点变速、裁切，并逐帧把弧线锁回模板。
6. 标题、词卡做成单独的透明层叠上去。
7. （可选）在底曲上叠加有授权的采样，或用纯合成脚本出配乐。
8. 合成、质检、导出新版本，不要覆盖旧版。

```text
音乐 → 切点表 → 关键帧（过弧检）→ 图生视频 → 变速裁切 + 逐帧锁弧
                                                      ↓
                                              字幕叠层 + 配乐 → 成片
```

## 环境依赖

系统需要 `ffmpeg`、Python 3.10+，以及一款衬线西文字体、一款思源/Noto 类 CJK 衬线字体。本项目默认查找 Tinos 与 Noto Serif CJK，可在 `config/config.yaml` 的 `subtitle.fonts` 改成你机器上的路径。

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

本地目录（均已写入 `.gitignore`，不要提交媒体文件）：

- 把有授权的底曲放到 `audio/base.wav`
- 生成构图参考图：`python scripts/render_arc_template.py`（写出 `data/templates/`）
- 复制 `data/keyframe_map.txt.example`、`data/clip_map.txt.example` 并填路径

## 从零开始：八步规则

### 第 1 步  从音乐得到切点和 BPM

**做什么**：切点必须卡在你自己的音乐上，不要让生成工具自己估节奏。

**怎么做**：

```bash
python scripts/detect_cuts.py audio/base.wav -o work/cuts_raw.json
```

脚本会给出 BPM、拍点、打击起音。把结果当作草稿，**人工核对**后写入 `config/shots.json`（每镜的 `start` / `end` / `name`）。也可以完全手动量：听鼓点，在编辑软件里记下切点，再填进 `shots.json`。本项目示例是 BPM≈117.5、36 镜、总长 24.04 秒（577 帧）；前段约 2 拍一镜，中段约 1 拍一镜，后段加密到约 0.21 秒一镜，最后一镜约 4.17 秒收尾。完整时刻见 `docs/shots_table.md`。

词卡出现时刻建议与某些切点对齐。本项目是：11.625 s「There’s」、13.667 s「more to」、15.667 s「discover」、19.875 s「Northeast China ｜ 中国东北」。

### 第 2 步  定圆弧模板和关键帧提示词

**圆弧几何**（写在 `config/arc_template.json` 与 `config/config.yaml` 的 `arc`）：

| 参数 | 本项目取值 | 含义 |
|------|------------|------|
| 画布 | 1920×1080 | 宽×高 |
| 圆心 `(cx, cy)` | (960, 1750) | 在画面下方外侧 |
| 半径 `R` | 1300 px | 弧顶约在 (960, 450)，即画面高度 41.7% |
| 弧带 `band` | 24 px | 检测与可视化带宽 |
| 字幕安全区 | y = 300–410 | 弧顶上方 |

**提示词母版**见 [`prompts/keyframe_template.md`](prompts/keyframe_template.md)。核心句子是：主体上缘贴合参考弧线，弧线以上约 40% 为空，主体出血到左右下边；不要把参考轮廓画进画面。本项目的完整示例（秧歌绸扇为原文，其余为示例写法）在 [`prompts/examples.md`](prompts/examples.md)。

参考图用圆顶剪影 `data/templates/arc_dome_ref.png`，不要用彩色红线。

### 第 3 步  关键帧弧线检测与重出

```bash
python scripts/runcheck.py
python scripts/build_keyframes.py
python scripts/arccheck.py data/keyframes/s01_雪原冻月.png
```

对 1920×1080 的图测量：

- `median_abs_dev`：整条弧相对模板的中位绝对偏差
- `crest_dev`：弧顶相对 y=450 的偏差（负值表示弧顶偏上）
- `R_ratio`：拟合半径 / 1300

**验收**：中位 ≤ 30 px，顶点偏差绝对值 ≤ 30 px，曲率比 0.8–1.3（阈值在 `config.yaml` 的 `arc.accept`）。

超阈值时，用拟合圆做相似变换（缩放限制 0.88–1.30）再复测，不要一上来就整图缩小补边。缩小容易在左右下边露出拖影；必要时改用纵向拉伸，或对「上缘要对、下部可以压」的主体做非线性纵向重映射。校正仍不过、或图里画出了红线 / 乱字 / 形状不对：重生成。检测器会误吸附复杂纹理（如花布缝线），这时以肉眼加叠线图为准。

### 第 4 步  关键帧变成短视频

把对位后的关键帧作为第一帧，用视频生成工具做 1 秒左右的短片（工具通常只接受整数秒）。**锁机位，只写局部动作**，不要写推拉摇移。母版见 [`prompts/video_template.md`](prompts/video_template.md)，36 镜动势见 [`prompts/motions.md`](prompts/motions.md)。

自检：用 ORB + RANSAC 抵消全局缩放 / 平移后，弧线带以外、灰度变化超过约 18 的像素比例应 **≥ 1%**。如果抵消之后几乎没变化，多半只是在推拉整张图，要重做。

### 第 5 步  按切点变速裁切，并逐帧锁弧

生成的短片往往比镜头槽长。把动作最清楚的一段按倍率塞进 `shots.json` 里的时长，并在运动中把弧线重新锁回模板。

```bash
# data/clip_map.txt：每行  s01  path/to/generated.mp4
# 每镜的 speed / offset / no_relock / sky_lock 写在 config/clip_process.json
python scripts/process_shot.py            # 全部
python scripts/process_shot.py 10 24 28   # 指定镜头
```

- 镜头输出帧数 `N = 结束帧 − 起始帧`；源视频帧数 `M`；`offset` 是起始源帧；`speed` 是源帧步进。
- 视频生成工具有最短时长时：优先截取**开头**（弧线通常最稳），或加速填进短槽。本项目里冰雪大世界加速约 2.4 倍，秧歌绸扇加速约 3 倍并从第 10 源帧起取。短镜头加速后动作往往更有劲。
- 逐帧复锁：检测每帧弧相对该镜首帧的偏移，平滑后做轻微相似变换拉回。后半段弧线漂移主要靠这一步，而不是再写一条提示词。个别镜头可设 `no_relock: true`（检测会被纹理带跑时）。

### 第 6 步  字幕叠层

标题、词卡都在 `config/config.yaml` 的 `subtitle` 里，由 `scripts/assemble.py` 单独画一层叠上去，不要烧进生成画面。

本项目规则：

- 标题《弧线东北》/ NORTHEAST CHINA / Xixifos：第 12–53 帧（约 0.5–2.2 秒）在第 1 镜天空淡入淡出。
- 前三张词卡基线固定在弧顶上方约 12 px（y=438），可以按配置的墨迹宽高缓放；根据背景明暗自动选深色或浅色字。
- 末张词卡「Northeast China ｜ 中国东北」在第 477 帧出现后**完全固定**，不再放大或位移。
- 第 36 镜最后约 10 帧（567–577）淡出到黑。

### 第 7 步  BGM（可选）

两条路，都不要把没授权的音乐发到网上：

- **底曲 + 采样**：把有授权的底曲放到 `audio/base.wav`，按 `docs/bgm-licenses.md` 自行下载 CC0 采样到 `data/samples/`，然后：

  ```bash
  python scripts/bgm/prep_samples.py
  python scripts/bgm/mix_orig_plus.py
  ```

  叠加节点写在 `mix_orig_plus.py` 里，起音会吸附到底曲打击瞬态（切点附近约 ±30 ms）。采样来源见下方版权说明。

- **纯合成**：`python scripts/bgm/synth_bgm.py` 用 numpy/scipy 做出两版 24 秒配乐，不依赖外部采样。

### 第 8 步  合成与质检

```bash
python scripts/assemble.py              # 或指定输出目录
python scripts/qc_full.py
python scripts/qc_report.py
```

交付前清单：

- [ ] 每镜都有局部动作，不是整图推拉。
- [ ] 弧线验收：中位 ≤ 30 px，顶点 ≤ 30 px，曲率比 0.8–1.3；弱贴合要在质检里写明。
- [ ] 相邻镜切点：主体位置、大小、弧顶大致衔接。
- [ ] 词卡时刻正确；前三张可缓放、基线固定；末张完全不动。
- [ ] 标题只出现在设定区间，画面上没有水印。
- [ ] 片尾稳定后淡出，音画对齐，结束在音乐内。
- [ ] 导出新版本，旧文件不被覆盖。

## 运行顺序（汇总）

```bash
python scripts/detect_cuts.py audio/base.wav
# 人工核对后编辑 config/shots.json

python scripts/render_arc_template.py
# 出关键帧，填写 data/keyframe_map.txt
python scripts/build_keyframes.py

# 以对位关键帧为第一帧做图生视频，填写 data/clip_map.txt
python scripts/process_shot.py

# 可选：准备采样并混音
python scripts/bgm/prep_samples.py
python scripts/bgm/mix_orig_plus.py

python scripts/assemble.py
python scripts/qc_full.py && python scripts/qc_report.py
```

## 改成你自己的

优先改配置，尽量少改脚本。参数集中在 `config/config.yaml` 和 `config/shots.json`。

1. **换音乐并重测切点 / BPM**  
   把新的有授权音乐放到 `audio/base.wav`（或改 `paths.audio`），运行 `detect_cuts.py`，人工核对后改 `config/shots.json` 里每镜的 `start` / `end`，以及 `fps`、`bpm`、`total_frames`、`duration_s`。同时改 `subtitle.mux_duration_s` 和淡出帧。

2. **改镜头数和时长**  
   增删 `shots.json` 里的条目，并准备相应的关键帧、视频和 `data/clip_map.txt`。`assemble.py`、`process_shot.py` 按 `shots` 的长度循环，不必写死 36。`config/clip_process.json` 只保留你还在用的 `sNN` 项。

3. **改每镜提示词和题材**  
   复制 `prompts/keyframe_template.md`、`prompts/video_template.md`，只替换主体和局部动作。母版里关于弧线、锁机位、禁止整图推拉、禁止把参考线画进画面的句子建议留着。本项目示例在 `prompts/examples.md` 和 `prompts/motions.md`。分镜表在 `docs/storyboard.md`。

4. **改弧线几何，或换成别的固定形状**  
   改 `config/arc_template.json` 和 `config.yaml` 的 `arc`（圆心、半径、带宽、验收阈值），再运行 `render_arc_template.py`。检测器默认沿着这条圆模板做动态规划。若要改成椭圆、直线或折线，需要改 `scripts/arccheck.py` 里的 `tmpl_y()` / `detect()` / `fit()`；这超出了「只改配置」的范围，请在改之前先用叠线图确认新模板。不确定时保留现有圆拟合，只改圆心和半径。

5. **改字幕文字、字体和时刻**  
   全部在 `config.yaml` 的 `subtitle`：`title`、`cards`（文字、起止帧、墨迹宽高）、`last_card`、`fonts`、`baseline`、`force_dark_shots`。前三张可以缓放，末张应保持固定。

6. **改署名和片尾**  
   `subtitle.title.credit`（本项目为 Xixifos）以及 `title.text` / `text_en`。片尾淡出看 `subtitle.fade.start_frame` / `end_frame`。

7. **替换 BGM 采样**  
   按 `docs/bgm-licenses.md` 换成你有授权的声音，用 `prep_samples.py` 切片（或改它的切片逻辑），再改 `scripts/bgm/mix_orig_plus.py` 里的节点表（时刻、乐器、增益、声像）。纯合成路线改 `scripts/bgm/synth_bgm.py`。

没有把握改动的脚本逻辑（尤其是弧线动态规划、逐帧复锁的跳变插值、字幕墨迹二分字号）请先保持原样，用配置绕开。

## 常见坑

1. **视频生成工具有最短时长**：按最短时长生成，再截取开头或加速填槽，不要强行让工具输出 0.2 秒。
2. **后半段弧线漂移**：靠 `process_shot.py` 的逐帧锁定，不要指望提示词能锁到像素。
3. **不要写推拉运镜**。写成 `locked-off camera, no zoom`。整图 Ken Burns 过不了局部动作自检。
4. **红线被画进画面**：改用圆顶剪影参考，提示词写「不要画任何参考轮廓」；已经画进去的图直接重出。
5. **道具上冒出假文字**：写明 no typography / no glyphs，出现了就重出。
6. **用缩小对位导致边缘拖影**：改用相似变换或纵向拉伸，让主体继续出血出画。
7. **扇骨或绸边冲出弧线后再用「天空锁定」盖住**：检测数字会好看，动作却被切掉。正确做法是外沿做成光滑圆弧，飘动部分放在沿下。
8. **同一主体出现两次要能一眼分开**（本项目第 7 镜合盖铁锅炖、第 10 镜敞盖贴饼子）。
9. **检测器说不过、肉眼已经贴合**：叠模板线看外沿，不要为假数字去扭曲画面；弱贴合如实记录。
10. **覆盖旧版本**：每次改一镜、字幕或音轨都导出新版本，旧文件用来对照和回退。

## 版权说明

- 本仓库的代码与文档以 MIT 许可证发布，作者为 Xixifos。
- **请使用自己有授权的音乐。** 公开分发成片前，确认底曲、采样和画面素材的授权都覆盖你的用途。
- 仓库不包含音频采样文件。本项目混音用过的 CC0 素材需要你自行下载，来源与许可如下（无需署名，仍建议保留作者与链接；详见 [`docs/bgm-licenses.md`](docs/bgm-licenses.md)）：

  | 内容 | 作者 | 链接 | 许可 |
  |------|------|------|------|
  | 中国大鼓（花盆鼓） | sazanami12 | https://freesound.org/people/sazanami12/sounds/856549/ 等，系列 https://freesound.org/people/sazanami12/packs/45781/ | CC0 1.0 |
  | 唢呐实录 | jiemojiemo | https://freesound.org/people/jiemojiemo/sounds/514114/ | CC0 1.0 |
  | 日本三味线拨弦（三弦近亲，已 +2 半音；不是中国三弦） | claywh | https://freesound.org/people/claywh/sounds/721267/ | CC0 1.0 |
  | 大锣 | the_very_Real_Horst | https://commons.wikimedia.org/wiki/File:240382_the-very-real-horst_chinese-gong-finish-session-2014-06-10-29-143.wav | CC0 |
  | 马蹄 | swiftoid | https://freesound.org/people/swiftoid/sounds/182504/ | CC0 1.0 |

## 目录结构

```text
config/          配置：config.yaml、shots.json、圆弧模板、每镜变速
scripts/         切点检测、弧线对位、变速复锁、字幕合成、质检
scripts/bgm/     采样切片、混音、纯合成配乐
prompts/         提示词母版与本项目示例
docs/            教程、分镜表、采样许可
data/            本地素材映射（示例文件可提交，媒体不提交）
```
