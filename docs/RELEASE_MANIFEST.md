# BBLife 发布清单与部署manifest设计

依据：BBLIFE-2.5.5-ENGINEERING-V2，2026-11-27。状态：D0设计，不是实际发布manifest、Schema程序或部署工具。未生成产品版本、提交、标签、发布包或production文件。

## 1. 三类记录分开

| 记录 | 来源/建议位置 | 用途 |
| --- | --- | --- |
| 源码审查清单 | D2工程reports | 全候选路径、用途、旧/新摘要、敏感信息和差异审查，不能当删除脚本 |
| release-manifest.json | 从验收Git版本生成，连同发布记录保存 | 绑定源码引用、检出规则、运行载荷、逐文件SHA256、迁移/测试和批准证据 |
| deployment.json | D3/D5后production/releases/明确版本子目录及工程reports | 绑定该实例实际部署前后状态、配置/数据路径、迁移授权、备份与验收 |

规则设计文件可入Git；含真实实例运行信息的部署/恢复记录不反向提交Git。密钥、密码、会话、私人正文及真实.env内容从不进入普通manifest；不记录密钥值或以其摘要代替安全配置管理。

## 2. 源版本及文件契约

1. source_commit必须是已验收且可恢复的真实Git引用，不能填当前HEAD而实际部署未提交补丁；工作区差异须先在D2审核并获准提交。
2. 记录Git树标识、检出属性/换行策略、源相对路径、发布相对路径、字节数、SHA256及用途。索引和检出字节可能不同，明确比较口径；二进制保持原字节。
3. 只收录批准运行文件；测试与工程文档可存在源码审查清单，但是否进入app载荷必须显式声明。全部历史迁移作为源码链保留，不能为精简发布删历史节点。
4. 所有路径是清单根内相对路径；拒绝绝对路径、..、重复/大小写冲突、符号链接/重解析点和目标逃逸，遇未知项停止。发布不把仓库根/生产根做镜像删除。
5. app载荷禁止.git、venv、真实.env、数据库/侧车、浏览器数据、日志、附件/用户文件和备份。示例配置也审查内容，不能机械依后缀认定安全。
6. 不依赖审查目录的临时Python脚本补齐产品；从Git检出和声明构建环境可重建同一运行载荷。发布元数据不使用尚未确定的SemVer/标签冒充正式版本。

## 3. release manifest字段

| 字段 | 含义/校验 |
| --- | --- |
| manifest_version / kind | 格式版本与记录类型，示例不等于实际已发布格式 |
| release_id / product_version | 主控验收的唯一标识；版本来源规则在D2确认 |
| source.commit / tree / dirty | 精确受审引用及可恢复树，正式交付dirty必须false |
| checkout | Git属性/换行、工具环境及生成规则 |
| files | 审批过的源→app相对路径、用途、字节、实际SHA256 |
| instance_layout_version | production布局契约版本；不能替代代码路径适配验收 |
| migration_contract | 发布含有哪些节点、允许起点、**本次批准目标**及数据影响审批；包含文件不代表允许执行 |
| verification | Python/JS/浏览器等实际运行数、失败/跳过、版本和不可变证据引用；旧结果注明历史 |
| approvals | 源码/运行载荷/数据库/配置/启动/回退的审查记录，不能由工具自填授权 |
| artifact_integrity | 清单/载荷摘要及保存方式；不能在清单中自引用自身SHA造成循环 |

下例只是字段形状，占位值禁止用于部署；没有实际生产路径、源码哈希或执行许可：

```json
{
  "manifest_version": 1,
  "kind": "release-design-example",
  "example_only": true,
  "release_id": "<approved-release-id>",
  "source": {
    "commit": "<verified-full-commit>",
    "tree": "<verified-tree>",
    "dirty": false
  },
  "checkout": {"policy": "<approved-checkout-rules>"},
  "files": [
    {
      "source": "manage.py",
      "target": "app/manage.py",
      "role": "runtime",
      "bytes": 0,
      "sha256": "<observed-file-sha256>"
    }
  ],
  "instance_layout_version": "<approved-layout-version>",
  "migration_contract": {
    "allowed_start": ["<verified-current-leaf>"],
    "approved_targets": ["<explicitly-approved-target>"],
    "approval_record": "<database-approval-record>"
  },
  "verification": {"evidence": ["<actual-test-report>"]},
  "approvals": ["<review-record>"]
}
```

0056以后如D1增加迁移，重新计算迁移契约和D5影响，不把“发布包有该文件”理解为数据删除获准。现有B4仅0056的基线在源码/数据变化后不能直接复用。

## 4. 部署manifest字段

部署记录至少包含：目标实例根及app根、release-manifest摘要与来源commit、部署文件实际摘要/结果、配置来源**路径或受控标识**（无内容）、唯一数据库绝对路径、批准维护窗口/迁移目标、迁移前后节点及完整性/聚合保护、保护备份标识与摘要、启动入口/退出码/授权验收、异常/回退记录。

实例保护集合固定包括 `.env`、`.venv/`、`data/`、`.browser-backups/`、`logs/`、`releases/` 及识别出的其他用户资料。应用清单不对其执行复制、覆盖或删除。未列入清单的现存app文件先登记，不默认清理；必要退役有独立批准清单。

数据库摘要仅在一致性状态下取证；活跃WAL时主文件摘要不代表完整数据库。备份摘要、正式库摘要和逻辑数据比对分开记录，不强求SQLite backup API输出与源主文件逐字节相同。不得把SQL或页面正文写入普通部署日志。

## 5. 发布/接管门控

受审源码→Git可恢复基线→隔离检出/白名单与敏感检查→Python/JS/浏览器验证→主控批准发布清单→新实例配置/备份验证→批准维护窗口及具体数据库计划→逐文件部署/数据接管→正式验收。

启动入口与迁移入口分离。普通启动拒绝缺配置/缺库/版本歧义，不安装依赖、migrate或建库。真实操作只能在相应D阶段授权后实施，manifest本身不是自动执行许可。

出现摘要不符、来源不明、未知链接、路径冲突、迁移图不同或测试失败，停止对应步骤保留现场；不以重试覆盖、Git reset、fake或自动恢复解决。D0没有实现自动部署程序/JSON Schema验证器，也没有对production执行任何操作。
