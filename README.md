# vowmon_data

Vowmon Wiki 的唯一数据仓库。站点仓库 `vowmon` 只放页面与代码，运行时从本仓库读取 JSON。

## 目录结构

```
vowmon_data/
├─ game/                    # 游戏系统与图鉴基础数据（后台可读写）
│  ├─ vow-data.json         # 精灵种族（Vowdex）
│  ├─ skills-data.json      # 技能
│  ├─ traits-data.json      # 特性
│  ├─ items-data.json       # 物品及类型/分组/货币
│  ├─ natures-data.json     # 性格
│  ├─ stages-data.json      # 阶段境界
│  ├─ bloodline-skills-data.json
│  └─ realm-data.json       # 天地图鉴分类
├─ book/                    # 书内档案与正文
│  ├─ individuals-data.json # 御兽精灵个体
│  ├─ characters-data.json  # 御兽人物与势力/分组
│  └─ lore-data.json        # 世界观页面内容块
├─ intel/                   # 情报系统
│  ├─ story.json            # 故事日
│  ├─ sources.json          # 信源名单
│  ├─ boards/               # 每月四板块（YYYY-MM.json）
│  └─ dm/                   # 每月私信（YYYY-MM.json）
└─ reference/               # 外部参考与灵感库，站点只读
   ├─ pokemon-data.json
   ├─ rock-data.json
   ├─ aoqi-data.json
   ├─ seer-data.json
   ├─ myth-data.json
   ├─ inspiration-abilities.json
   └─ inspiration-skills.json
```

## 命名约定

- 目录名使用英文小写，按数据用途分层；不要按来源游戏再拆二级目录，避免路径过长。
- 情报按月文件统一放在 `intel/boards/`、`intel/dm/`，文件名只用 `YYYY-MM.json`。
- 站点运行时通过 `/data/<相对路径>` 读取，例如 `/data/game/vow-data.json`、`/data/intel/boards/2333-03.json`。
- 新增数据文件前先确认体积；大文件应先瘦身再提交。

## 写入方式

后台各管理页「一键同步」会直接写入对应子目录。修改路径时，站点侧必须同步更新以下位置：

- `js/data-loader.js` 的 `FILES` 映射
- `js/global-search.js`、`js/intel-data.js`、`js/myth-data-loader.js`
- `functions/data/[[path]].js` 的路径白名单
- 各后台页面的上传 / 拉取路径
- `..\site\README.md`、`..\docs\AI-GUIDE.md`、`..\docs\INTEL-README.md`

## 兼容约定

站点已全部切换到 `game/` / `book/` / `intel/` / `reference/` 下的新路径；仓库根目录不再保留 JSON 副本，只保留本说明。新增或迁移文件时，站点侧必须同步更新取数与同步路径，避免前后台读到不同版本。
