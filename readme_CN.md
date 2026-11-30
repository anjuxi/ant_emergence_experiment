# 蚂蚁涌现实验

一个可复现的蚁群觅食仿真：每只蚂蚁只会三条规则，群体却在巢穴和食物之间自己“长”出觅食走廊。项目不依赖任何外部数据，装上 NumPy 和 Matplotlib 就能跑。

![demo](.\output\demo.gif)

## 项目介绍

涌现指的是个体层面很简单，群体层面却出现个体不具备的结构。蚂蚁觅食是讲这件事最合适的例子：没有指挥中心，没有全局地图，单只蚂蚁连“食物在哪”都不知道，但蚁群总能找到并反复使用一条路线。

这个项目把每只蚂蚁压缩成三条规则：

1. 觅食时向前、左前、右前各闻一下，朝信息素最浓的方向走。
2. 找到食物就叼一份，转身回巢。
3. 回巢路上不断留下食物信息素。

信息素会扩散、会蒸发。一条路线被走得越多，气味越浓；气味越浓，后来者越容易走上来。这个正反馈就是涌现的发动机。

为了证明“不是蚂蚁变聪明了，而是环境被改变了”，项目同时跑一组对照实验：关掉信息素，其他规则保持不变。两组使用同一个随机种子，在第一条信息素出现之前行为完全一致，所以首次发现食物的步数相同；之后的差距全部来自反馈回路。

```mermaid
flowchart LR
    A[个体规则<br/>闻气味 → 走一步 → 返程留气味] --> B[局部信息素场]
    B --> C[后来者更容易走上同一条路]
    C --> D[气味被反复加强]
    D --> B
    B --> E[巢穴到食物的觅食走廊]
```

模型有一处刻意的简化：搬运食物的蚂蚁直接朝巢穴走，相当于默认它们具备路径积分能力。真实蚂蚁也确实会利用太阳方位和步数估算回巢方向。这个简化不影响实验想说明的问题，因为走廊本身仍然是从零开始、由个体留下的气味自发形成的。

## 依赖说明

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![NumPy](https://img.shields.io/badge/NumPy-%E2%89%A51.24-013243?logo=numpy&logoColor=white)
![Matplotlib](https://img.shields.io/badge/Matplotlib-%E2%89%A53.7-11557C?logo=matplotlib&logoColor=white)
![Pillow](https://img.shields.io/badge/Pillow-%E2%89%A510.0-EE4B2B?logo=pillow&logoColor=white)

Pillow 只在导出 GIF 时用到，不导出动画可以不装。

## 项目结构

```text
蚂蚁涌现实验/
├── ant_emergence.py      # 仿真核心、对照实验、结果图与实时动画
├── requirements.txt      # Python 依赖
├── readme.md             # 英文说明
├── readme_CN.md          # 中文说明
└── .gitignore
```

运行后会在指定目录生成 `analysis.png`，如果加了 `--gif` 还会生成动画文件。

## 使用说明

创建环境并安装依赖：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

直接运行，先看统计结果，再弹出实时动画：

```powershell
python ant_emergence.py
```

只跑实验、保存结果图，不开窗口：

```powershell
python ant_emergence.py --no-anim --save output
```

导出短版动画：

```powershell
python ant_emergence.py --steps 900 --ants 200 --no-anim --gif output/demo.gif
```

命令行参数：

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `--steps` | 1800 | 每个实验组跑多少步 |
| `--ants` | 320 | 蚂蚁数量 |
| `--seed` | 7 | 随机种子，两组共用 |
| `--no-anim` | 关闭 | 只跑实验，不开实时动画 |
| `--save` | 空 | 把结果图保存到指定目录 |
| `--gif` | 空 | 把实时动画导出成 GIF |
| `--help` | - | 查看全部参数 |

终端会依次报告两组的总搬运量、首次发现食物的步数、平均往返耗时和运行时间。

## 实验结果怎么看

默认参数下，两组都会在第 58 步左右第一次找到食物，这是运气，和信息素无关。此后曲线开始分叉：有信息素的一组搬运量通常是对照组的 3 到 4 倍，平均往返耗时也从 600 多步降到 300 多步。

结果图有三块：

- 左图是累计搬运曲线，斜率差就是群体效率差。
- 中图是信息素的对数热力图，亮色线条就是从巢穴延伸到食物的走廊。
- 右图是总产出柱状图，标题里标出了两组相同的首次发现步数。

信息素热力图里通常只会出现一到两条特别亮的走廊，另外几条很淡。这是对称性破缺：先被踩出来的路线会吸走大部分流量，越走越亮，其他路线得不到足够补充。这不是代码漏了什么，而是正反馈系统的典型行为。

## 自己调参数

所有参数都在文件顶部的常量区，直接改就行：

- `V_世界边长`、`V_食物源最近`、`V_食物源最远`：世界越大、食物越远，随机搜索越吃亏，信息素的优势越明显。
- `V_信息素蒸发`：控制气味的“记忆长度”。调太大，走廊来不及形成；调太小，旧路线迟迟不消失。
- `V_信息素扩散`：控制走廊宽度。调大以后气味更像一团雾，调小则更像一条细线。
- `V_感知距离`、`V_感知角度`：决定蚂蚁一次能闻多远、看多宽。
- `V_蚂蚁数量`：数量太少时，正反馈建立不起来，两组差距会缩小。

改完直接重跑脚本即可，不需要改其他文件。

## 贡献指南

欢迎提 issue 或 pull request。提交前请做两件事：用默认参数跑一遍 `python ant_emergence.py --no-anim --save output` 确认没有报错；新增参数时同步更新两份 readme 的参数表。代码风格保持现有的中文注释和常量命名即可。

## 联系作者

谙弆悕博士（Ailan Anjuxi）

📫 邮箱：anjuxi.ME@outlook.com

📞 SIP 电话：sip:anjuxi@sip.linphone.org

> © 2026 谙弆悕博士（Ailan Anjuxi），All rights reserved.
