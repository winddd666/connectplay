# 有理权重定价入口与控制

新的四个独立入口为 `tools/prepare_rational_weighted_round.py`、`tools/run_rational_weighted_round.py`、`tools/search_rational_weighted_capacity.py` 和 `tools/verify_rational_weighted_capacity.py`。既有 binary 与 raw 模型、运行批保持冻结。模型使用已审查的 `rational_weighted_capacity.py` SHA `354d8a5efe93eaf8dee3d203399e0b1f2464312a6ad6480201a3ac2ff50beae5`。

准备器接收原 bound 文件及 SHA，逐字节传递 UTF-8 JSON 到模型；阈值由模型根据实际权重分母 LCM 和原 kind 最大值计算，不接收任意阈值覆盖。它逐实际块重建完整七连线交集，选所给已证普通证书中加权值最高的初值，不施加 raw 下限。runner 核对完整问题、kind、threshold、scale、原 bound 精确字节和实际初值；正式搜索必须位于注册 guard 中，先完整重放前代正负证据，再使用完整攻击池。

search / verify 报告同时保留 scaled 整数及精确 Fraction 值。`weighted_capacity_upper_bound` 明确为放大后的整数，`rational_weighted_capacity_upper_bound` 是分子分母；unknown 不进入证明 solver。完整结果在独立子进程重放之前保存，重放超限保留 `verification_pending`，不签作已证结果。

本机只在四格微型题上执行真实 native。独立 CLI 正、负、unknown、resume 四项通过：正例加权 2 / L2 = 1；负例严格上界同为 1；unknown 攻击池空且上界为 null；恢复后新增实际攻击才证明负界。带真实 L2 几何矩阵的 runner 又通过三项正、负、unknown 集成控制。

控制与源绑定报告 `certificates/defense-rational-weighted-capacity-v1/cli-integration-review-v1.json` SHA `722bd9da164fab5ad14833d5f8801a60ee98eee8e1a68257305eb2f4f329cd4b`；源码另存 `cli-source-reviewed-v1/`。search SHA `c33c6bc8de6bf5e4d6c4c4fc69d12d08370f5c015db02a5bbb5a0b3170d0cab6`，verify `6600b2d4e2884c10ba0636d7925c98678cb1e00f222f28eadeed562c1fc5ee3b`，prepare `7ea89dd0ca9fec9e43d26c2bab757f402203c4e6590fac0b3de6f092e9b9b203`，runner `95eac964e3d6afe87710736fdf9367a32a6f389c57b2265db6140ad2c2e70238`。Ruff 全部通过。

真实准备控制使用旧 293 库 geometry1 bound，SHA `51f451207ae651cc008f90cef6fe7731a5169aa301edd48542854cfdc18e46d7`；矩阵 SHA `84fe217d9e419c9a29d5b4352d75d25d48cc11893a1c682caec6f71188622201`。两 kind 的 scaled 阈值为 46 / 52，初值为 45 / 54，其中新 93 普通证书已经超过旧 kind1 阈值。这个矩阵只作准备控制，未部署真实 oracle；不会把旧库负界套给后来的新策略。正式权重等待静态配对闭合后的新 bound。
