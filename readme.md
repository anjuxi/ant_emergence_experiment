# Ant Emergence Experiment

A reproducible simulation of ant foraging: each ant follows three local rules, yet the colony grows foraging corridors between the nest and food sources. No external data is needed — NumPy and Matplotlib are enough to run it.

![demo](.\output\demo.gif)

## Overview

Emergence means that simple individual behavior produces structures no single agent understands. Ant foraging is a textbook case: there is no central planner and no global map. A lone ant does not know where the food is, but the colony keeps finding and reusing a route.

Each ant in this project follows three rules:

1. While searching, sample pheromone ahead, 50° to the left, and 50° to the right, then walk toward the strongest sample.
2. On finding food, pick up one unit and head back to the nest.
3. Keep depositing food pheromone on the way home.

Pheromone diffuses and evaporates. The more traffic a route receives, the stronger its scent becomes; the stronger the scent, the more likely later ants follow it. This positive feedback is the engine of emergence.

To show that the ants did not get smarter — the environment did — the script runs a control group with pheromone disabled and everything else unchanged. Both groups share the same random seed and behave identically until the first pheromone exists, so they discover food on the same step. Every difference after that point comes from the feedback loop.

```mermaid
flowchart LR
    A[Local rules<br/>sniff → move → deposit on return] --> B[Local pheromone field]
    B --> C[Later ants prefer the same route]
    C --> D[Scent gets reinforced]
    D --> B
    B --> E[Foraging corridor between nest and food]
```

One deliberate simplification: ants carrying food head straight home, assuming path integration. Real ants do use sun compass cues and step counting to estimate the direction of the nest. The simplification does not affect the point of the experiment, because the corridor still emerges from scratch out of locally deposited pheromone.

## Requirements

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![NumPy](https://img.shields.io/badge/NumPy-%E2%89%A51.24-013243?logo=numpy&logoColor=white)
![Matplotlib](https://img.shields.io/badge/Matplotlib-%E2%89%A53.7-11557C?logo=matplotlib&logoColor=white)
![Pillow](https://img.shields.io/badge/Pillow-%E2%89%A510.0-EE4B2B?logo=pillow&logoColor=white)

Pillow is only required for GIF export.

## Project structure

```text
ant-emergence-experiment/
├── ant_emergence.py      # simulation, control experiment, plots and animation
├── requirements.txt      # Python dependencies
├── readme.md             # English documentation
├── readme_CN.md          # Chinese documentation
└── .gitignore
```

Running the script writes `analysis.png` to the chosen directory; adding `--gif` also exports an animation.

## Getting started

Create an environment and install dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Run the full experiment and open the live animation:

```powershell
python ant_emergence.py
```

Run the statistics only and save the result figure:

```powershell
python ant_emergence.py --no-anim --save output
```

Export a shorter animation:

```powershell
python ant_emergence.py --steps 900 --ants 200 --no-anim --gif output/demo.gif
```

Command-line options:

| Option | Default | Description |
| --- | --- | --- |
| `--steps` | 1800 | Steps per experimental group |
| `--ants` | 320 | Number of ants |
| `--seed` | 7 | Random seed shared by both groups |
| `--no-anim` | off | Skip the live animation |
| `--save` | empty | Save the result figure to this directory |
| `--gif` | empty | Export the animation as a GIF |
| `--help` | - | Show all options |

The terminal reports total food delivered, the first food discovery step, mean round-trip time, and wall-clock runtime for each group.

## Reading the results

With default settings, both groups discover food around step 58 — that is luck and has nothing to do with pheromone. After that the curves split: the pheromone group typically delivers 3–4× more food, while mean round-trip time drops from roughly 680 steps to roughly 330 steps.

The result figure has three panels:

- Left: cumulative food delivered; the slope difference is the colony-level efficiency gap.
- Middle: log-scaled pheromone heatmap; bright strokes are corridors from the nest to food.
- Right: total output bars, annotated with the shared first-discovery step.

The heatmap usually shows only one or two bright corridors, with the others faint. This is symmetry breaking: an early route captures most of the traffic, gets brighter, and starves its competitors. It is a typical behavior of positive-feedback systems, not a missing feature.

## Tuning

All parameters live in the constants block at the top of the script:

- `V_世界边长`, `V_食物源最近`, `V_食物源最远`: larger worlds and more distant food make random search worse, which widens the pheromone advantage.
- `V_信息素蒸发`: how long the trail is remembered. Too high and corridors never form; too low and stale routes persist.
- `V_信息素扩散`: corridor width. Higher values produce a scent cloud; lower values produce a thin line.
- `V_感知距离`, `V_感知角度`: how far and how wide an ant can smell.
- `V_蚂蚁数量`: too few ants and the feedback loop never bootstraps.

Rerun the script after editing; no other files need changes.

## Contributing

Issues and pull requests are welcome. Before submitting, run `python ant_emergence.py --no-anim --save output` with default parameters to confirm nothing is broken, and update both readme option tables if you add a flag. Keep the existing Chinese comments and constant naming style.

## Contact

Dr. Ailan Anjuxi (谙弆悕)

📫 Email: anjuxi.ME@outlook.com

📞 SIP: sip:anjuxi@sip.linphone.org

> © 2026 谙弆悕博士（Ailan Anjuxi），All rights reserved.
