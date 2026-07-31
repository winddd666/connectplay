# 搜索证书与 Lean 检查

搜索产生的 `win` 结果不能直接标记为 Lean 定理。`G(4)` 采用以下信任边界：

```text
C++ 搜索器 -> v2 局部闭包证书 -> Lean native_decide 检查器 -> WinningStrategy -> FirstWin
     不可信          不可信             原生计算可信             Lean 定理
```

搜索器和证书内容都可以有错误；只有 Lean 中检查器的可靠性定理以及检查器成功计算后的
结果进入可信边界。因此，不需要手写搜索树的每一个局面，但证书必须包含足够信息，使
Lean 能重放每个实际可能影响结论的分支。当前 4.5 MB 证书使用 `native_decide`，所以可信
计算基包含 Lean 内核、原生编译器和运行时；`Audit.lean` 会显示对应的生成公理。

## 无限棋盘覆盖

有限窗口证书还必须证明它覆盖无限棋盘，不能静默丢弃窗口外落子。`G(4)` 原型使用：

- 黑方只在 `6 x 5` 核心区内落子；
- 精确跟踪核心区向四周扩展 3 格的 halo；
- 白方在核心外的每枚棋子增加 `outsideCount`；
- `outsideCount = 4` 时保守地拒绝候选证书。

任意包含核心点的四连都完全位于 halo 中，因此会被精确检查；任意不包含核心点的
四连需要四枚核心外棋子，因此会被 `outsideCount` 拒绝。这是有限证书提升为无限棋盘
结论所需的覆盖引理，不能由搜索胜率代替。

## G(4) 证书

- 生成器：`tools/search_four.cpp`；
- 证书：`certificates/g4-v2.txt`；
- 核心区/halo/深度：`6 x 5`、`12 x 11`、5；
- 证书规模：43,408 个非强制黑方选择、43,121 个白方闭包状态；
- 独立重放器：`tools/verify_four_certificate.py`；
- Lean 结论：`ConnectPlay.firstWin_four : FirstWin 4`。

生成与独立重放：

```bash
g++ -std=c++20 -O3 tools/search_four.cpp -o /tmp/connectplay-search-four
/tmp/connectplay-search-four 5 2 2 certificates/g4-v2.txt
python tools/verify_four_certificate.py certificates/g4-v2.txt
lake build ConnectPlay.FourCertificate
```

v2 证书不逐条保存完整搜索树，而保存局部闭包：每个白方状态必须对双威胁、单威胁、
halo 内每个空点以及代表任意 halo 外落子的 `outside` 转移闭合。Lean 对这些有限数据统一
执行布尔检查，再证明检查成功可构造有限策略树。搜索器、Python 重放器和证书内容均不在
Lean 的可信边界内。
