# 蚂蚁涌现实验。
# 这个实验想回答一个老问题：一只蚂蚁很笨，一群蚂蚁为什么看起来这么聪明？
# 做法是把每只蚂蚁压缩成三条规则：向前闻气味、往前走、回家路上留气味。
# 个体没有全局地图，也不知道食物在哪，但返程留下的信息素会被后来的蚂蚁接力放大，最终在巢穴和食物之间长出一条“高速路”。
# 对照组关掉信息素，蚂蚁只能随机搜索，用来反衬信息素带来的效率差异。
# 运行方式：python ant_emergence.py；只看统计结果可以用 --no-anim。

import argparse;
import os;
import time;
from dataclasses import dataclass, field;

import numpy as np;
import matplotlib.pyplot as plt;
from matplotlib.animation import FuncAnimation;
from matplotlib.colors import LinearSegmentedColormap;
from matplotlib.lines import Line2D;
from matplotlib.patches import Circle;

# 中文字体按 Windows、macOS、Linux 的常见字体依次尝试，避免图上出现方块。
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "PingFang SC", "Noto Sans CJK SC", "Arial Unicode MS"];
plt.rcParams["axes.unicode_minus"] = False;


# ==================== 常量定义 ====================
# 世界是一块环形网格，蚂蚁从一边走出去会从另一边回来，省掉边界处理带来的奇怪行为。
V_世界边长 = 200;
V_蚂蚁数量 = 320;
V_食物源数量 = 3;
V_食物源半径 = 4.0;
V_食物源储量 = 1400;
V_食物源最近 = 60.0;
V_食物源最远 = 85.0;
V_仿真步数 = 1800;
V_随机种子 = 7;

# 个体运动参数。
V_步长 = 1.0;
V_感知距离 = 7.0;
V_感知角度 = np.deg2rad(50.0);
V_感知噪声 = 0.12;
V_随机偏转 = np.deg2rad(12.0);
V_回家偏移 = np.deg2rad(5.0);

# 信息素参数。
V_信息素蒸发 = 0.010;
V_信息素扩散 = 0.12;
V_信息素沉积 = 1.0;
V_信息素阈值 = 1e-3;

# 巢穴判定半径。
V_巢穴半径 = 2.5;

# 动画参数。
V_每帧步数 = 6;

# 配色偏暖，底色用奶白，信息素用一支从奶白过渡到玫红的色阶。
V_底色 = "#FFFBF7";
V_信息素颜色 = ["#FFFBF7", "#FBE7EC", "#F3BFCB", "#DE8AA5", "#B85C82", "#7E2E4F"];


# ==================== 数据结构定义 ====================
@dataclass
class FoodPatch:
    # 一块圆形食物源，坐标是世界里的浮点位置，amount 是剩余份数。
    x: float;
    y: float;
    amount: int;


@dataclass
class Ant:
    # 一只蚂蚁只保存最少的状态：位置、朝向、是否扛着食物、这一趟什么时候出发。
    x: float;
    y: float;
    heading: float;
    carrying: bool = False;
    trip_start: int = 0;


@dataclass
class World:
    # 整个世界：环形网格上的信息素场，加上巢穴、食物和蚂蚁。
    size: int;
    nest_x: float;
    nest_y: float;
    pheromone: np.ndarray;
    ants: list;
    patches: list;
    use_pheromone: bool;
    step_count: int = 0;
    collected: int = 0;
    collected_history: list = field(default_factory=lambda: [0]);
    first_food_step: int = -1;
    trip_times: list = field(default_factory=list);


@dataclass
class ExperimentResult:
    # 一次实验的产出，绘图和终端汇报都从这里取数。
    name: str;
    history: np.ndarray;
    collected: int;
    first_food_step: int;
    mean_trip: float;
    elapsed: float;
    world: World;


# ==================== 核心逻辑实现 ====================
def wrap_delta(start, end, size):
    # 环形世界里从 start 到 end 的最短位移，防止蚂蚁跨过边界时方向被算反。
    return (end - start + size / 2.0) % size - size / 2.0;


def circular_distance(x1, y1, x2, y2, size):
    # 环形世界里两点的真实距离。
    dx = wrap_delta(x1, x2, size);
    dy = wrap_delta(y1, y2, size);
    return float(np.hypot(dx, dy));


def build_world(ants_count, seed, use_pheromone):
    # 搭一个实验世界：巢穴在正中间，食物源均匀分布在外圈，蚂蚁先在巢里挤成一团。
    rng = np.random.default_rng(seed);
    size = V_世界边长;
    center = size / 2.0;
    patches = [];
    angle_base = rng.uniform(0.0, 2.0 * np.pi);
    for i in range(V_食物源数量):
        # 三个食物源按 120 度排开，再加一点抖动，避免每次都在同一个方向。
        angle = angle_base + 2.0 * np.pi * i / V_食物源数量 + rng.uniform(-0.3, 0.3);
        distance = rng.uniform(V_食物源最近, V_食物源最远);
        patches.append(FoodPatch(center + np.cos(angle) * distance, center + np.sin(angle) * distance, V_食物源储量));
    ants = [];
    for _ in range(ants_count):
        ants.append(Ant(center + rng.normal(0.0, 1.0), center + rng.normal(0.0, 1.0), rng.uniform(0.0, 2.0 * np.pi)));
    return World(size, center, center, np.zeros((size, size), dtype=np.float32), ants, patches, use_pheromone);


def sample_pheromone(world, x, y):
    # 用双线性插值读取当前位置的气味浓度，比直接取整格更平滑，蚂蚁转向不会一顿一顿的。
    size = world.size;
    x = x % size;
    y = y % size;
    x0 = int(np.floor(x));
    y0 = int(np.floor(y));
    x1 = (x0 + 1) % size;
    y1 = (y0 + 1) % size;
    fx = x - x0;
    fy = y - y0;
    field = world.pheromone;
    return float(field[y0, x0] * (1.0 - fx) * (1.0 - fy) + field[y0, x1] * fx * (1.0 - fy)
                 + field[y1, x0] * (1.0 - fx) * fy + field[y1, x1] * fx * fy);


def ant_step(world, ant, rng):
    # 一只蚂蚁走一步：先决定方向，再移动，最后顺手留气味或者叼起食物。
    if ant.carrying:
        # 搬运食物的蚂蚁直奔巢穴；真实蚂蚁靠路径积分，这里把这段能力直接给它。
        dx = wrap_delta(ant.x, world.nest_x, world.size);
        dy = wrap_delta(ant.y, world.nest_y, world.size);
        ant.heading = float(np.arctan2(dy, dx) + rng.normal(0.0, V_回家偏移));
    else:
        if world.use_pheromone:
            # 觅食蚂蚁只做一件事：朝前、左前、右前三个点各闻一下，挑气味最浓的方向。
            # 三个样本都接近零时不做选择，退回到和对照组一样的随机游走。
            # 这样在第一条信息素出现之前，两组的随机数消耗和行为完全一致，首次发现食物的时间也相同。
            candidates = ant.heading + np.array([-V_感知角度, 0.0, V_感知角度]);
            samples = np.empty(3);
            for i, angle in enumerate(candidates):
                samples[i] = sample_pheromone(world, ant.x + np.cos(angle) * V_感知距离, ant.y + np.sin(angle) * V_感知距离);
            if float(np.max(samples)) > V_信息素阈值:
                scores = samples + rng.uniform(0.0, V_感知噪声, 3);
                ant.heading = float(candidates[int(np.argmax(scores))]);
                ant.heading += rng.normal(0.0, V_随机偏转 * 0.5);
            else:
                ant.heading += rng.normal(0.0, V_随机偏转);
        else:
            # 对照组没有信息素可闻，只能维持原来的朝向再加一点随机偏转。
            ant.heading += rng.normal(0.0, V_随机偏转);
    ant.x = (ant.x + np.cos(ant.heading) * V_步长) % world.size;
    ant.y = (ant.y + np.sin(ant.heading) * V_步长) % world.size;
    cell_x = int(ant.x) % world.size;
    cell_y = int(ant.y) % world.size;
    if ant.carrying:
        # 返程边走边撒食物信息素，后来的觅食蚂蚁就是顺着这条气味找到食物的。
        if world.use_pheromone:
            world.pheromone[cell_y, cell_x] += V_信息素沉积;
        if circular_distance(ant.x, ant.y, world.nest_x, world.nest_y, world.size) <= V_巢穴半径:
            ant.carrying = False;
            world.collected += 1;
            world.trip_times.append(world.step_count - ant.trip_start);
            ant.trip_start = world.step_count;
            ant.heading = rng.uniform(0.0, 2.0 * np.pi);
    else:
        # 落在食物源范围内就叼走一份，然后立刻掉头朝巢穴走。
        for patch in world.patches:
            if patch.amount > 0 and circular_distance(ant.x, ant.y, patch.x, patch.y, world.size) <= V_食物源半径:
                patch.amount -= 1;
                ant.carrying = True;
                ant.heading = float(np.arctan2(wrap_delta(ant.y, world.nest_y, world.size), wrap_delta(ant.x, world.nest_x, world.size)));
                if world.first_food_step < 0:
                    world.first_food_step = world.step_count;
                break;


def update_pheromone(world):
    # 信息素每步先向四周扩散一点，再整体蒸发一点，否则气味会永远堆在原地。
    field = world.pheromone;
    neighbor_mean = (np.roll(field, 1, axis=0) + np.roll(field, -1, axis=0)
                     + np.roll(field, 1, axis=1) + np.roll(field, -1, axis=1)) * 0.25;
    field = field * (1.0 - V_信息素扩散) + neighbor_mean * V_信息素扩散;
    field *= (1.0 - V_信息素蒸发);
    world.pheromone = field;


def step_world(world, rng):
    # 推进一个时间步：所有蚂蚁各走一步，然后统一更新信息素场并记账。
    for ant in world.ants:
        ant_step(world, ant, rng);
    if world.use_pheromone:
        update_pheromone(world);
    world.step_count += 1;
    world.collected_history.append(world.collected);


def run_experiment(name, steps, ants_count, use_pheromone, seed):
    # 跑一组实验，返回轨迹、总产出、首次发现食物的时间和平均往返耗时。
    rng = np.random.default_rng(seed);
    world = build_world(ants_count, seed, use_pheromone);
    start = time.perf_counter();
    for _ in range(steps):
        step_world(world, rng);
    elapsed = time.perf_counter() - start;
    mean_trip = float(np.mean(world.trip_times)) if world.trip_times else float("nan");
    return ExperimentResult(name, np.array(world.collected_history), world.collected, world.first_food_step, mean_trip, elapsed, world);


# ==================== 结果可视化 ====================
def make_colormap():
    # 把奶白到玫红的几个色标拼成一条连续色阶，专门给信息素场用。
    return LinearSegmentedColormap.from_list("ant_pheromone", V_信息素颜色);


def plot_analysis(result_on, result_off):
    # 画三张对照图：累计搬运曲线、信息素走廊、总产出柱状图。
    cmap = make_colormap();
    fig, axes = plt.subplots(1, 3, figsize=(15.0, 4.8), facecolor=V_底色);
    fig.suptitle("蚂蚁涌现实验：没有指挥者，路径自己长出来", fontsize=16, color="#3D2C29", y=0.99);

    # 第一张：两条累计曲线，斜率差就是群体效率差。
    ax = axes[0];
    ax.plot(np.arange(len(result_on.history)), result_on.history, color="#C2185B", lw=2.6, label="有信息素");
    ax.plot(np.arange(len(result_off.history)), result_off.history, color="#9E9E9E", lw=2.6, label="无信息素");
    ax.set_title("累计搬运食物", fontsize=13, color="#3D2C29");
    ax.set_xlabel("仿真步数", fontsize=11);
    ax.set_ylabel("食物份数", fontsize=11);
    ax.legend(frameon=False, fontsize=11, loc="upper left");
    ax.grid(alpha=0.15);
    ax.spines["top"].set_visible(False);
    ax.spines["right"].set_visible(False);

    # 第二张：把信息素取对数画出来，走廊和细枝末节都能看清。
    ax = axes[1];
    field = np.log1p(result_on.world.pheromone);
    size = result_on.world.size;
    ax.imshow(field, origin="lower", extent=(0, size, 0, size), cmap=cmap, interpolation="bilinear");
    for patch in result_on.world.patches:
        ax.add_patch(Circle((patch.x, patch.y), V_食物源半径, color="#8FAE7B", alpha=0.45, lw=0));
    ax.plot(result_on.world.nest_x, result_on.world.nest_y, marker="*", ms=18, color="#5C4033", mec=V_底色, mew=0.8);
    ax.set_title("信息素场里的觅食走廊", fontsize=13, color="#3D2C29");
    ax.set_xlim(0, size);
    ax.set_ylim(0, size);
    ax.set_aspect("equal");
    ax.set_xticks([]);
    ax.set_yticks([]);
    for spine in ax.spines.values():
        spine.set_visible(False);

    # 第三张：总产出柱状图，顺便把首次发现食物的时间标在标题里。
    ax = axes[2];
    values = [result_on.collected, result_off.collected];
    bars = ax.bar(["有信息素", "无信息素"], values, color=["#C2185B", "#BDBDBD"], width=0.55);
    for bar, value in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2.0, value, f"{value} 份", ha="center", va="bottom", fontsize=11, color="#3D2C29");
    ax.set_title(f"总产出对比\n首次发现食物：第 {result_on.first_food_step} 步（两组相同）", fontsize=13, color="#3D2C29");
    ax.set_ylabel("食物份数", fontsize=11);
    ax.set_ylim(0, max(values) * 1.25 + 1);
    ax.grid(axis="y", alpha=0.15);
    ax.spines["top"].set_visible(False);
    ax.spines["right"].set_visible(False);

    fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.94));
    return fig;


def run_animation(ants_count, steps, seed, gif_path=""):
    # 实时演示：左半边是蚂蚁，底图是正在生长的信息素场。
    rng = np.random.default_rng(seed + 101);
    world = build_world(ants_count, seed + 101, True);
    cmap = make_colormap();
    fig, ax = plt.subplots(figsize=(7.8, 7.8), facecolor=V_底色);
    fig.subplots_adjust(left=0.04, right=0.96, bottom=0.04, top=0.92);
    ax.set_facecolor(V_底色);
    ax.set_xlim(0, V_世界边长);
    ax.set_ylim(0, V_世界边长);
    ax.set_aspect("equal");
    ax.set_xticks([]);
    ax.set_yticks([]);
    for spine in ax.spines.values():
        spine.set_visible(False);
    ax.set_title("蚂蚁涌现实验 · 实时演示", fontsize=15, color="#3D2C29");

    image = ax.imshow(np.zeros((V_世界边长, V_世界边长)), origin="lower", extent=(0, V_世界边长, 0, V_世界边长), cmap=cmap, interpolation="bilinear", vmin=0.0, vmax=1.0);
    food_circles = [];
    for patch in world.patches:
        circle = Circle((patch.x, patch.y), V_食物源半径, color="#8FAE7B", alpha=0.55, lw=0);
        ax.add_patch(circle);
        food_circles.append(circle);
    ax.add_patch(Circle((world.nest_x, world.nest_y), V_巢穴半径 * 2.2, color="#5C4033", alpha=0.12, lw=0));
    ax.plot(world.nest_x, world.nest_y, marker="*", ms=17, color="#5C4033", mec=V_底色, mew=0.8);
    search_scatter = ax.scatter([], [], s=9, color="#6B5B54", lw=0);
    carry_scatter = ax.scatter([], [], s=14, color="#C2185B", lw=0);
    status = ax.text(4, V_世界边长 - 5, "", fontsize=11, color="#3D2C29");

    # 图例手工拼出来，避免默认图例框挡住画面。
    handles = [Line2D([], [], marker="o", ls="", color="#6B5B54", label="觅食中", ms=6),
               Line2D([], [], marker="o", ls="", color="#C2185B", label="搬运中", ms=6),
               Line2D([], [], marker="o", ls="", color="#8FAE7B", label="食物源", ms=8),
               Line2D([], [], marker="*", ls="", color="#5C4033", label="巢穴", ms=11)];
    ax.legend(handles=handles, loc="upper right", frameon=False, fontsize=10, ncol=2, labelcolor="#3D2C29");

    def update(frame):
        # 每帧推进若干步，让动画在普通机器上也能跟得上。
        for _ in range(V_每帧步数):
            step_world(world, rng);
        field = np.log1p(world.pheromone);
        image.set_data(field);
        image.set_clim(0.0, max(1.0, float(np.percentile(field, 99.5))));
        searching = [(ant.x, ant.y) for ant in world.ants if not ant.carrying];
        carrying = [(ant.x, ant.y) for ant in world.ants if ant.carrying];
        search_scatter.set_offsets(np.array(searching) if searching else np.empty((0, 2)));
        carry_scatter.set_offsets(np.array(carrying) if carrying else np.empty((0, 2)));
        for circle, patch in zip(food_circles, world.patches):
            circle.set_alpha(0.2 + 0.55 * patch.amount / V_食物源储量);
        status.set_text(f"第 {world.step_count} 步 · 已搬运 {world.collected} 份");
        return image, search_scatter, carry_scatter, status;

    frames = max(1, steps // V_每帧步数);
    animation = FuncAnimation(fig, update, frames=frames, interval=40, blit=False);
    if gif_path:
        animation.save(gif_path, writer="pillow", fps=20);
        plt.close(fig);
    else:
        plt.show();


# ==================== 主流程 ====================
def main():
    # 解析参数，先跑对照组实验，再画结果图，最后按需播放动画。
    parser = argparse.ArgumentParser(description="蚂蚁涌现实验：个体只会闻味走路，群体自己走出觅食高速路。");
    parser.add_argument("--steps", type=int, default=V_仿真步数, help="每个实验组跑多少步");
    parser.add_argument("--ants", type=int, default=V_蚂蚁数量, help="蚂蚁数量");
    parser.add_argument("--seed", type=int, default=V_随机种子, help="随机种子");
    parser.add_argument("--no-anim", action="store_true", help="只跑实验，不打开实时动画");
    parser.add_argument("--save", type=str, default="", help="把结果图保存到指定目录");
    parser.add_argument("--gif", type=str, default="", help="把实时动画导出成 GIF");
    args = parser.parse_args();
    if args.no_anim or args.gif:
        # 没有窗口或者要批量导出时切到无界面后端，避免脚本卡在弹窗上。
        plt.switch_backend("Agg");
    if args.no_anim and not args.save and not args.gif:
        print("提示：--no-anim 模式下结果图不会弹出，可以加 --save output 把它保存下来！");

    print("——" * 50);
    print("蚂蚁涌现实验开始：每只蚂蚁只会闻气味、往前走、回家路上留气味！");
    print(f"世界 {V_世界边长}×{V_世界边长}，蚂蚁 {args.ants} 只，每组跑 {args.steps} 步！");

    print("——" * 50);
    print("实验组（有信息素）正在运行，请稍等！");
    result_on = run_experiment("有信息素", args.steps, args.ants, True, args.seed);
    print(f"实验组完成：搬运 {result_on.collected} 份食物，首次发现食物在第 {result_on.first_food_step} 步！");
    print(f"平均往返耗时 {result_on.mean_trip:.1f} 步，用时 {result_on.elapsed:.1f} 秒！");

    print("——" * 50);
    print("对照组（无信息素）正在运行，请稍等！");
    result_off = run_experiment("无信息素", args.steps, args.ants, False, args.seed);
    print(f"对照组完成：搬运 {result_off.collected} 份食物，首次发现食物在第 {result_off.first_food_step} 步！");
    print(f"平均往返耗时 {result_off.mean_trip:.1f} 步，用时 {result_off.elapsed:.1f} 秒！");

    print("——" * 50);
    ratio = result_on.collected / max(1, result_off.collected);
    print(f"两组都在第 {result_on.first_food_step} 步第一次找到食物，说明在第一条信息素出现前，谁也没占便宜！");
    print(f"之后信息素开始起作用：同样的蚂蚁、同样的世界，搬运效率变成 {ratio:.1f} 倍！");
    print(f"差异来自反馈回路：走得越多，气味越浓；气味越浓，后来者越容易跟上来！");

    figure = plot_analysis(result_on, result_off);
    if args.save:
        os.makedirs(args.save, exist_ok=True);
        save_path = os.path.join(args.save, "analysis.png");
        figure.savefig(save_path, dpi=160, bbox_inches="tight", facecolor=V_底色);
        print(f"结果图已经保存到 {save_path}！");

    if args.gif:
        print("——" * 50);
        print("正在导出动画，帧数有点多，请稍等！");
        run_animation(args.ants, args.steps, args.seed, args.gif);
        print(f"动画已经保存到 {args.gif}！");
    elif not args.no_anim:
        plt.show();
        run_animation(args.ants, args.steps, args.seed);

    print("——" * 50);
    print("✅ 实验完成：个体只会闻气味和走路，群体却自己走出了觅食高速路！");


if __name__ == "__main__":
    main();
