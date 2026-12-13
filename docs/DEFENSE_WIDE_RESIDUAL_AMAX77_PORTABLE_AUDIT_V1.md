# amax77 便携 wide residual 静态构建审计

本审计对象为
`certificates/defense-wide-residual-amax77-portable-v1/wide-residual-static`。
二进制 SHA-256 为
`cea2593c5b0354b3c1380773f7779146aaef71c1687ba358a9918798d97589cb`，
大小为 2,554,752 bytes。

ELF 检查确认它是 x86-64 `EXEC` 文件，无程序解释器、无动态段；`ldd` 返回
`not a dynamic executable`。GNU 属性给出的最低所需 ISA 是
`x86-64-baseline`，Linux ABI tag 是 4.4.0，Build ID 是
`5aecca8ac8518f7e00fcb09b5b1e68888639b293`。

对应 C++ 源 `tools/local_game_wide_residual.cpp` 的 SHA-256 为
`d4ccf2d2a69a3773f36f6c677876a52f0f11a9b723d2f1d1a04393ff0eccd3b8`，
与原 wide residual 审计保存的源逐字一致。使用 GCC 16.2.1 和命令

```text
g++ -O3 -std=c++20 -Wall -Wextra -Werror -static \
  tools/local_game_wide_residual.cpp -o independent-rebuild-static
```

独立重建出的文件与审计对象逐字节相同，因此源、构建参数和最终二进制之间有可重复的
直接绑定。

测试包括 18 项 wide residual 测试，其中穷举 32,768 个四格超图族并检查完整双方
证明；另将静态文件直接用于 192 个随机六/八格博弈、前 40 个 triple-tile probe
保存的 192 个实际 36 格攻击核，以及 6 个完整 64 位边界样例。所有结果均与独立
Python 回放器相符；36 格证书共冷重放 6,777 个状态。超出 64 位的输入也按协议拒绝。

审计 manifest 位于
`certificates/defense-wide-residual-amax77-portable-v1/independent-audit-v1/audit.json`，
SHA-256 为
`c2e5496f61cb9e8ddcae9e9dde0f6233ba08e8b6eec31ecd8ae640fadc5e5339`。
它记录 `verified: true`、零失败、零错误、核心输入未变化、源文件哈希、ELF 属性、
逐字节重建结果和各项测试证据。本审计没有访问远端。

结论限于所列源与工具链身份、静态 ELF 属性和已执行的语义检查；它不声称穷举了所有
2--64 格超图。
