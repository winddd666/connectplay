# 2007 年错列 4×8 公告的独立复核

## 原始来源与读图

Oberwolfach Reports 20/2007 第 1097 页的短报告
[*The 7-in-a-row game*](https://ems.press/content/serial-article-files/46106)
公告了一个 Breaker 胜结论。报告把平面分成

```text
T + i(8,0) + j(4,4),  i,j in Z
```

的 4×8 矩形，并用四幅小图给出单块 `T` 的局部 winning sets；局部胜负只说
“依赖 brute force computer search”，没有程序、证明树或更详细的算法记录。

保存的原 PDF 为
`certificates/defense-pluhar-4x8-audit-v1/oberwolfach-report-2007.pdf`，SHA-256 为
`768fe59dc4e9afbe9b4cd04d87374ef456f0823d4c0d90a80c9b13f179e1bc45`。
第 1097 页的 180 dpi PNG 和保留矢量字形位置的 SVG 都保存在同一目录的
`rendered/` 下。

以图中从左到右为 `x=0..7`、从上到下为 `y=0..3`，四图逐条转录得到：

- 每行左右各一条四格横线，共 8 条；
- 每列一条四格竖线，共 8 条；
- 每个斜率各有 5 条四格线、2 条三格边界线和 1 条二格下角线，共 16 条。

因此局部族共有 32 条，长度计数为 `{2:2, 3:4, 4:26}`。两个二格目标分别是
`{(0,2),(1,3)}` 与 `{(7,2),(6,3)}`。这就是仓库坐标中的 width 8 / lower
目标族；若把图的纵轴反向读，则得到与它镜像同构的 upper 族，胜负不变。

## 错列铺面的独立覆盖核验

`tools/audit_pluhar_4x8_announcement.py` 没有调用既有 strip 几何。它直接实现

```text
j = floor(y/4)
i = floor((x-4j)/8)
local(x,y) = ((x-4j) mod 8, y mod 4)
```

并先在 25 块、800 个实际格点上检查铺面不重不漏和正反映射。随后从基本块的
32 个起点向横、竖、两斜方向枚举 128 个七连线平移轨道。每个轨道都包含某个
实际块中的一条已转录目标；依次移除 32 条目标中的任意一条都会留下 4 个未覆盖
轨道。因此该转录不但覆盖完整，而且图中的每条目标对这个局部覆盖都必需。

这一核验使用的正是报告给出的错列基 `(8,0),(4,4)`，没有借用此前对齐基
`(8,0),(0,4)` 的覆盖结果。

## 局部博弈反证

冻结的 `dfpn-pairing64-portfolio-v2` 求解器在 3.15 秒内给出 `unsafe`，即 Maker
赢得这幅 32 格、32 目标的有限局部博弈。原生搜索访问 635,476 个状态。候选证明由
Python 包装器回放后为 1,757 个状态。随后用不含配对叶和可变顺序的冻结 basic
求解器另跑一次；它访问 1,885,635 个状态，也给出 `unsafe`，候选证明回放为
2,049 个状态。两个程序都选择编号 16 为首着。

独立冷审器没有导入产生候选的目标构造器或 residual proof checker。它用普通集合
重新完成超边最小化和稠密重标号，在 Maker 回合读取证明中的唯一选择，在 Breaker
回合自行枚举每个活跃格以及必要的中性落子。冷审结果是：

- 1,600 个 Maker 选择状态全部可达并被使用；
- 两份策略分别访问 1,757 与 2,049 个不同残余状态；
- 14 个终端状态均由 Maker 完成局部目标；
- 最长分支为 31 ply；
- 首着为编号 16，即图中坐标 `(0,2)`。

两份原生策略都由这个独立实现完整回放。删除任一策略的最后一条记录、或改变目标
族，均被同一个冷审器拒绝。作为读图稳健性对照，把两条二格目标分别放在
upper、left、right 三种其余位置后也都得到完整 Maker 攻击；其中 left/right
只需 167 个回放状态。最终审计文件为
`certificates/defense-pluhar-4x8-audit-v1/independent-audit-v3/audit.json`。
其 SHA-256 为
`453bd1770f6491433dd68b534f8c6a8c55395b5122ba3afe3366f273f4a50a06`。

复现命令：

```bash
PYTHONPATH=. .venv/bin/python tools/audit_pluhar_4x8_announcement.py \
  certificates/defense-pluhar-4x8-audit-v1/oberwolfach-report-2007.pdf \
  certificates/defense-pluhar-4x8-audit-v1/local-lower-proof-v1 \
  certificates/defense-pluhar-4x8-audit-v1/local-lower-proof-basic-v1 \
  certificates/defense-pluhar-4x8-audit-v1/orientation-control-upper-v1 \
  certificates/defense-pluhar-4x8-audit-v1/orientation-control-left-v1 \
  certificates/defense-pluhar-4x8-audit-v1/orientation-control-right-v1 \
  NEW_OUTPUT/audit.json
```

## 结论边界

在报告图形的直接坐标转录下，2007 年公告所需的有限局部 Breaker 胜命题不成立，
所以这份 4×8 构造不能证明全平面的七子防守。这个结果只排除该具体构造；局部
Maker 攻击不会自动延伸成无限棋盘上的 Maker 策略，因而没有解决全局 G7 的公开
问题。2010 年同一合作团队成员发表的
[*The Chooser-Picker 7-in-a-row-game*](https://arxiv.org/abs/1004.2460)
把普通 6/7 连珠的结果称为难以确定；2021 年的
[*Towards solving the 7-in-a-row game*](https://arxiv.org/abs/2107.05363)
仍明确说没有解决 G7。这些后续文献与本次局部反证相容，但它们没有给出这份 2007
公告的勘误，因此这里的错误定位来自本次独立计算，而不是文献中的明示说明。
