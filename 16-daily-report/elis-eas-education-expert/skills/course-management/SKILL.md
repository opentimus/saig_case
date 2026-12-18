---
name: course-management
description: 管理 EAS 课程、班级、教师和学生列表，建课、编辑、删除、导入 Excel/CSV 成绩或查看成绩报告。
agent_created: true
---

# 教务管理

用户在页面点击写入，助手不代调平台接口。主列表和课程下拉显示全量数据，`teacher_id` 仅作表单默认值。

## 1. 打开页面

已显示目标页且无需刷新时直接复用。否则从项目根目录运行一次：

```sh
python3 skills/course-management/scripts/launch.py --page course
```

`--page` 可选 `course`（默认）、`class`、`teacher`、`student`、`grade-import`、`grade-report`。

用内置浏览器打开返回的 `url`，优先复用教务标签页。浏览器不可用时只给链接。启动、页面或凭证异常时停止并说明原因。

## 2. 页面行为

- **课程**：全量卡片（课程名 / 编号 / 教师 / 班级 / 状态 / 报名进度），新建 / 编辑 / 删除；教师下拉实时查「教师信息」；选修类型选「必修」时计划人数=该班学生数并禁用；创建成功后按班级学生逐条写选课记录（并发 4，不重试），编辑不重复写。
- **班级**：有学生或课程引用时阻断删除。
- **教师**：有任课课程时二次确认、不级联。
- **学生**：删除保留选课记录，页面提示 Lookup 可能为空；`S.性别` 固定男 / 女。
- **成绩导入**：xlsx / csv 只把成绩回填到已加载名单，只提交变化行。
- **成绩报告**：只读 BI（指标 + 原生 SVG 图表），及格 ≥ 60、优秀 ≥ 85，统计两位小数。
- 删除一律先确认；AutoNumber / Lookup / Formula 字段只读，创建后重查取 ID。

## 3. 样式

唯一来源 `assets/jany-theme.css`，构建脚本通过 `__JANY_THEME__` 注入。模板里不写第二套 CSS、不硬编码色值；改风格只改这一份，改完重跑第 1 步。

## 4. 字段与写入

表名、字段名由脚本从语义包 `timus-team.yaml` 解析，页面只拿平台标识，不猜。写入形态、DateTime 双格式（新增传字符串、更新只认毫秒时间戳，传错即 403）、端点与 Lookup 回显见 `references/field-mapping.md`。

## 5. 安全

令牌只在 `timus-cred.js`（权限 600，与页面同目录），页面与脚本不含令牌；写入失败不重试、不静默补写，保留 `errorCode` / `errorMessage` / `traceId`。
