这个目录存放你自己的素材映射，不会被 git 跟踪。

- 把 `clip_map.txt.example` 复制为 `clip_map.txt`，填每镜图生视频短片的路径。
- 把 `keyframe_map.txt.example` 复制为 `keyframe_map.txt`，填每镜关键帧的路径。
- 对位后的关键帧会写到 `keyframes/`，裁切复锁后的镜头会写到 `proc/`。
- 把有授权的底曲放到仓库根下的 `audio/base.wav`（路径可在 `config/config.yaml` 的 `paths.audio` 修改）。
- CC0 采样放到 `samples/`（先按 `docs/bgm-licenses.md` 自行下载，再用 `scripts/bgm/prep_samples.py` 切片）。
- 圆弧构图参考图用 `python scripts/render_arc_template.py` 生成到 `templates/`。
