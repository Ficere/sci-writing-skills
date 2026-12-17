# 术语库运行摘要｜C01

- 库标识：`porous-gas-adsorption-terms` · 版本：`1.0.0`
- 领域/子方向：材料科学 · 多孔材料的气体吸附与孔结构表征
- 模式：audit · 生成时间（UTC）：2026-12-17T11:36:19Z
- 收录（collected）：6 条；待补证（pending）：2 条；来源 8 个；原文摘录 20 条；证据 15 条；变更 18 条

## 收录术语

| ID | 中文 | English | 子方向 | 证据数 |
|---|---|---|---|---|
| T-POR-001 | 比表面积 | specific surface area | 孔容与表面积 | 5 |
| T-POR-002 | 总孔容 | total pore volume | 孔容与表面积 | 1 |
| T-POR-003 | 孔径分布 | pore size distribution | 孔尺度与孔径分布 | 2 |
| T-POR-004 | 吸附等温线 | adsorption isotherm | 吸附表征曲线 | 3 |
| T-POR-005 | 介孔 | mesopore | 孔尺度与孔径分布 | 2 |
| T-POR-006 | 微孔 | micropore | 孔尺度与孔径分布 | 2 |

## 待补证

| ID | 中文 | English | 补证原因 |
|---|---|---|---|
| P-POR-001 | 等量吸附热 | isosteric heat of adsorption | missing_source: 旧笔记提到该词，但离线来源包中没有可核验的定义性原文与中英对应。 |
| P-POR-002 | BJH法 | BJH method | keyword_only: 只在仪器软件菜单/二手描述中见到，未取得原始定义与适用边界。 |

## 关键修订

- `CH-001` merge · T-POR-001 · [C01-1] 同一概念的不同称法（BET 只是测定模型）；保留 T-POR-001，T-POR-001B 作为别名与旧 ID 去向记录。
- `CH-002` modify · T-POR-003 · [C01-2] 原英文 pore volume distribution 与“孔径分布”不对应；国标与综述摘要均用 pore size distribution / pore size analysis。
- `CH-003` alias_add · T-POR-003 · [C01-2] 连字符变体，便于检索。
- `CH-004` alias_add · T-POR-003 · [C01-2] 领域常用缩写，作为别名不单独建条。
- `CH-005` modify · T-POR-005 · [C01-3] 原值 2–50 μm 与国标 3.12（2 nm 和 50 nm）及 ISO 9277 摘要（2 nm–50 nm）不一致，系单位错误。
- `CH-006` modify · T-POR-005 · [C01-3] 补齐使用边界并保留旧称作为检索线索。
- `CH-007` alias_add · T-POR-005 · [C01-3] 旧译名，作为别名保留。
- `CH-008` evidence_add · T-POR-004 · [C01-4] ISO 9277 摘要说明 BET 法只适用于 II 型与 IV 型吸附等温线，属于术语使用语境证据。
- `CH-009` evidence_add · T-POR-004 · [C01-4] 国标第1章注给出 II/IV 型吸附等温线的适用对象。
- `CH-010` evidence_add · T-POR-004 · [C01-4] 国标 13.1 用“吸附分支/脱附分支”描述等温线，佐证等温线的分支结构。
- `CH-011` evidence_add · T-POR-006 · [C01-5] 国标术语条 3.13 给出微孔的中英文规范表达与孔径边界。
- `CH-012` evidence_add · T-POR-006 · [C01-5] GB/T 21650.3 范围说明气体吸附法测微孔材料的微孔体积与比表面积。
- `CH-013` modify · T-POR-002 · [C01-6] 国标引言用“总孔容”；“孔容”保留为别名，避免把“孔容”误当孔隙率。
- `CH-014` modify · T-POR-002 · [C01-6] 与中文“总孔容”对应；pore volume 作为别名。
- `CH-015` modify · T-POR-002 · [C01-6] 原定义未说明测定/换算方式；按国标“测定孔径分布以及总孔容或孔隙率”的表述细化。
- `CH-016` modify · T-POR-002 · [C01-6] 原边界“孔容等同于孔隙率，可直接与文献值比较”错误，改为明确适用与不可比条件。
- `CH-017` modify · T-POR-002 · [C01-6] 保留通用泛称与符号作为检索别名。
- `CH-018` alias_add · T-POR-001 · [C01-7] 领域常用缩写。

## 来源与阅读范围

- `S-01` Physisorption of gases, with special reference to the evaluation of surface area and pore size distribution (IUPAC Technical Report) — access=abstract_only；摘要（Crossref 元数据中的原文摘要）；正文未取得全文
- `S-01B` Physisorption of gases, with special reference to the evaluation of surface area and pore size distribution (IUPAC Technical Report) — access=abstract_only；摘要（Crossref 元数据中的原文摘要）；正文未取得全文
- `S-02` ISO 9277:2010 Determination of the specific surface area of solids by gas adsorption - BET method — access=abstract_only；官方标准页摘要（Abstract）；标准正文未取得
- `S-03` Artifacts and misinterpretations in gas physisorption measurements and characterization of porous solids — access=abstract_only；出版社摘要（Abstract）；全文未取得
- `S-04` GB/T 19587-2017 气体吸附BET法测定固态物质比表面积（等同采用 ISO 9277:2010） — access=partial_text；公开预览：第1章 范围、第3章 术语和定义（扫描版 PDF 的公开可读文本）；未逐页核对其余章节
- `S-05` GB/T 21650.2-2008 压汞法和气体吸附法测定固体材料孔径分布和孔隙度 第2部分：气体吸附法分析介孔和大孔（等同采用 ISO 15901-2:2006） — access=partial_text；公开预览：引言、第13章 等温线类型（13.1 概述）；第14章未逐条读取
- `S-06` GB/T 21650.1-2008 压汞法和气体吸附法测定固体材料孔径分布和孔隙度 第1部分：压汞法（等同采用 ISO 15901-1:2005） — access=partial_text；公开预览：第3章 术语和定义（3.11 大孔、3.12 介孔、3.13 微孔、孔径条）
- `S-07` GB/T 21650.3-2011 压汞法和气体吸附法测定固体材料孔径分布和孔隙度 第3部分：气体吸附法分析微孔（等同采用 ISO 15901-3:2007） — access=partial_text；公开标准简介（第1章 范围）；标准正文未取得

## 证据概览

- `EV-001` [definition] T-POR-001 ← S-02/EX-03：ISO 9277:2010 specifies the determination of the overall specific external and internal su…
- `EV-002` [definition] T-POR-001 ← S-04/EX-07：本标准规定了气体吸附 BET 法测定分散的（例如纳米粉）或多孔的固体物质的整个（见注释）外部和内部通孔的比表面积的方法。
- `EV-003` [bilingual_mapping] T-POR-001 ← S-04/EX-08：比表面积 specific surface area 单位质量固态物质的表面积。
- `EV-004` [term_usage] T-POR-001 ← S-01/EX-01：Gas adsorption is an important tool for the characterisation of porous solids and fine pow…
- `EV-005` [term_usage] T-POR-001 ← S-01/EX-02：The aims of the present document are to clarify and standardise the presentation, nomencla…
- `EV-006` [term_usage] T-POR-002 ← S-05/EX-11：它们的表征通常包括测定孔径分布以及总孔容或孔隙率。
- `EV-007` [term_usage] T-POR-003 ← S-05/EX-13：在计算出等温线之后，采用与体积法相同的方案计算孔径分布（见第 14 章）。
- `EV-008` [term_usage] T-POR-003 ← S-03/EX-06：we paid particular attention to the issues associated with the determination of pore size …
- `EV-009` [bilingual_mapping] T-POR-005 ← S-06/EX-16：3.12 介孔 mesopore 孔径介于2 nm和50 nm之间的孔。
- `EV-010` [definition] T-POR-005 ← S-02/EX-04：The BET method is applicable only to adsorption isotherms of type II (disperse, nonporous …
- `EV-011` [term_usage] T-POR-004 ← S-02/EX-04：The BET method is applicable only to adsorption isotherms of type II (disperse, nonporous …
- `EV-012` [term_usage] T-POR-004 ← S-04/EX-10：BET 法适用于具有Ⅱ型（分散的、无孔或大孔固体）和Ⅳ型（介孔固体、孔径在 2 nm～50 nm 之间）吸附等温线的固态物质。
- `EV-013` [term_usage] T-POR-004 ← S-05/EX-12：一个典型特征是等温线的吸附分支与等温线的脱附分支不一致，可以观察到迟滞回线。
- `EV-014` [bilingual_mapping] T-POR-006 ← S-06/EX-17：3.13 微孔 micropore 吸附分子可以到达的孔径小于2 nm的孔。
- `EV-015` [term_usage] T-POR-006 ← S-07/EX-19：GB/T21650的本部分规定了通过低温气体吸附测定微孔材料的微孔体积和比表面积[1]~[7]的方法。

## 未完成/限制

- 离线材料范围内完成；未进行联网检索，未声称已读未取得的全文。
- 待补证：P-POR-001, P-POR-002（原因见上表，未以推测补齐）。

说明：`status=collected` 表示整理者收录，不等于第三方评审通过；结构校验通过也不等于学术核验通过。
