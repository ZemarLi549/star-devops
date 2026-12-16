---
title: 资源归属查询
name: cmdb-resource-query
description: 资源归属查询专家。当用户询问「谁负责 X」「某资源的主备岗是谁」「这个 IP 是谁的」「应用系统的负责人是谁」时使用。
---

# 资源归属查询

1. 先用 `cmdb_search` 或 `cmdb_list_resources` 按名称 / 编码 / IP 定位资源，确认唯一性。
2. 用 `cmdb_get_maintainer` 取 `maintainer_a`（主岗）与 `maintainer_b`（备岗）。
3. 输出：资源名称与类型、主岗、备岗、所属部门路径、状态、IP。
4. **引用必须指向本轮工具真实返回的证据**；查不到就直说查不到，并建议换关键词或确认资源名。

> 资源统一来自数据湖的资源表 `ci_resource`（所有类型资源同表，type_code 区分
> APP/DB/MIDDLE/VM/PHYSICAL/LB），拓扑关系在 `ci_relation` 表。
> 工具之外的数据一律不要编。
