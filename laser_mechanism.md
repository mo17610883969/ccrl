# Mari0 Laser（激光/光束）系统技术文档

## 概述

`laser.lua` 实现了 Mari0 关卡编辑器中的激光发射器实体。该系统包含三个核心机制：**光束射程计算**（含传送门/门等环境交互）、**动态碰撞检测与光束截断**、以及**信号输出链路**（与 `laserdetector` 配合实现逻辑电路）。

---

## 1. `lasertable` 数据结构与光束段表示

`self.lasertable` 是一个**扁平数组**（flat array），每 **5 个连续元素**描述一段光束（beam segment）：

| 偏移 | 含义 | 类型 | 说明 |
|------|------|------|------|
| `[i]` | 方向 | string | `"left"` / `"right"` / `"up"` / `"down"` |
| `[i+1]` | 起点 X | number | 该段光束的起始 tile X 坐标（对于水平光束为发射端；对于垂直光束为固定列） |
| `[i+2]` | 起点 Y | number | 该段光束的起始 tile Y 坐标 |
| `[i+3]` | rangex | number | X 方向延伸量。向右为正，向左为负 |
| `[i+4]` | rangey | number | Y 方向延伸量。向下为正，向上为负 |

**遍历方式**（见 `laser:update()` 第 53 行、`laser:updateoutputs()` 第 233 行）：

```lua
for i = 1, #self.lasertable, 5 do
    -- self.lasertable[i]   = direction
    -- self.lasertable[i+1] = startx
    -- self.lasertable[i+2] = starty
    -- self.lasertable[i+3] = rangex
    -- self.lasertable[i+4] = rangey
end
```

**多段光束**的产生原因：当激光穿过传送门（portal）时，`updaterange()` 会在传送门入口处截断当前段、保存之（第 359–363 行），然后从传送门出口开始计算新的一段（第 365–379 行）。因此 `lasertable` 可能包含多组 5 元素记录。

### 其他关键属性

| 属性 | 说明 |
|------|------|
| `self.cox`, `self.coy` | 发射器的 tile 坐标 |
| `self.dir` | 发射方向（`"left"` / `"right"` / `"up"` / `"down"`） |
| `self.enabled` | 是否激活（受 input 控制） |
| `self.blocked` | 上一帧是否有物体阻挡了光束 |
| `self.outtable` | 当前光束命中的 `laserdetector` 列表 |
| `self.r` | 编辑器元数据数组，`r[4]`/`r[5]` 为关联的输出目标坐标 |

---

## 2. `laser:update()` —— 碰撞检测与光束截断

### 2.1 帧启动延迟（第 46–49 行）

```lua
if self.framestart < 2 then
    self.framestart = self.framestart + 1
    return
end
```

前两帧跳过更新，等待关卡中所有实体完成初始化，避免引用尚未就绪的对象。

### 2.2 逐段碰撞检测

`update()` 遍历 `lasertable` 的每个光束段，根据方向构造 **AABB 矩形**，然后调用 `checkrect()` 检测碰撞。四个方向的处理逻辑对称，以下以 `"right"`（第 96–136 行）为例详解：

#### 步骤 A：构造碰撞矩形（第 98–101 行）

```lua
x = self.lasertable[i+1] - 1           -- 矩形左端 = 起点 tile 左边界
y = self.lasertable[i+2] - 0.5625      -- 矩形顶端（光束有 2/16 tile 的垂直厚度）
width = self.lasertable[i+3] + 1       -- 矩形宽度 = 延伸量 + 1
height = 2/16                          -- 固定高度 2/16 tile
```

> `0.5625 = 9/16`，即光束中心线相对于 tile 顶部的偏移。光束视觉上是 1 像素宽的线，碰撞体高度为 `2/16` tile。

#### 步骤 B：调用 `checkrect()` 检测碰撞（第 103 行）

```lua
local rectcol = checkrect(x, y, width, height, {"player", "box", "goomba", "koopa"})
```

`checkrect()`（定义于 `physics.lua` 第 402 行）对 `objects` 全局表中所有指定类型的活跃实体进行 **AABB 重叠检测**（调用 `aabb()` 函数）。返回一个扁平数组 `rectcol`，每两个元素为一组：`{类型名, 实例索引, ...}`。

#### 步骤 C：找到最近的阻挡物（第 109–117 行）

```lua
local smallestx = mapwidth + 1
local smallesti
for j = 1, #rectcol, 2 do
    if objects[rectcol[j]][rectcol[j+1]].x < smallestx then
        smallestx = objects[rectcol[j]][rectcol[j+1]].x
        smallesti = j
    end
end
```

对于 `"right"` 方向，选择 **X 坐标最小**（最靠左、离发射器最近）的碰撞实体。不同方向选取逻辑不同：

| 方向 | 选取策略 | 代码位置 |
|------|----------|----------|
| `"left"` | `x` **最大**（最靠右 = 离左侧发射器最近） | 第 67–75 行 |
| `"right"` | `x` **最小**（最靠左 = 离右侧发射器最近） | 第 109–117 行 |
| `"up"` | `y` **最大**（最靠下 = 离上方发射器最近） | 第 151–158 行 |
| `"down"` | `y` **最小**（最靠上 = 离下方发射器最近） | 第 192–199 行 |

#### 步骤 D：通知被碰撞的实体（第 119–121 行）

```lua
obj = objects[rectcol[smallesti]][rectcol[smallesti+1]]
if obj.laser then
    obj:laser("left")   -- 告知实体激光从哪个方向射来
end
```

如果碰撞实体实现了 `laser()` 方法，则以**激光入射的反方向**调用之。例如向右发射的光束打到玩家，调用 `player:laser("left")`。这通常用于触发玩家/敌人的特殊响应（如死亡动画或关卡逻辑）。

#### 步骤 E：截断光束（第 125–130 行）

```lua
local newtable = {}
for k = 1, i*5 do
    table.insert(newtable, self.lasertable[k])
end
newtable[i+3] = obj.x - newtable[i+1]   -- 将 rangex 缩短到碰撞物位置
self.lasertable = newtable
```

核心操作：**复制 lasertable 中当前段及之前所有段的数据，丢弃后续段**。然后修改当前段的 `rangex`（或 `rangey`），使其恰好延伸到碰撞物体的边缘，视觉上光束被"截断"在阻挡物处。

截断后立即调用 `self:updateoutputs()`（第 134 行）重新计算哪些 `laserdetector` 被激活，然后 `break` 退出循环——**每帧最多处理一次截断**。

### 2.3 无碰撞时的恢复逻辑（第 226–229 行）

```lua
if col == false and self.blocked == true then
    self.blocked = false
    self:updaterange()
end
```

如果本帧未检测到任何碰撞，但上一帧 `blocked` 为 `true`（阻挡物已移开），则调用 `updaterange()` **重新计算完整光束射程**。这确保了移走箱子后激光能恢复原始长度。

---

## 3. `laser:updaterange()` —— 光束射程计算（第 309–419 行）

### 3.1 基本逻辑

从发射器位置出发，沿 `self.dir` 方向逐 tile 步进，直到遇到以下终止条件之一（第 323 行 `while` 条件）：

- 超出地图边界（`x < 1` 或 `x > mapwidth` 或 `y < 1` 或 `y > 15`）
- 碰到有碰撞的 tile（`tilequads[map[x][y][1]].collision == true`，即实心砖块）
- 回到起点且方向与初始方向相同（防止无限循环）

### 3.2 传送门穿越（第 341–380 行）

调用 `getPortal(x, y)` 检测当前 tile 是否为传送门入口。如果激光方向与传送门入口朝向匹配，则：

1. **回退一步**（第 346–357 行）：将坐标退回传送门前的最后一个 tile
2. **保存当前段**（第 359–363 行）：`table.insert` 将 `{dir, startx, starty, rangex, rangey}` 追加到 `lasertable`
3. **跳转到出口**（第 365–379 行）：将 `(x, y, dir)` 设置为传送门出口位置和朝向，重置 `rangex/rangey = 0`，继续追踪

这就是 `lasertable` 可能包含多段光束的原因。

### 3.3 门（Door）阻挡（第 383–395 行）

遍历 `objects["door"]`，检查活跃的门是否与当前追踪位置重合。若命中则设 `quit = true` 终止追踪，光束在门前截止。

### 3.4 终止后处理（第 398–418 行）

循环结束后回退一步（因为最后一步碰到了实心 tile 或边界），然后将最后一段追加到 `lasertable`，并调用 `self:update()` 执行碰撞检测。

---

## 4. 信号输入机制

### 4.1 `laser:input(t)`（第 32–43 行）

```lua
function laser:input(t)
    if t == "on" then
        self.enabled = true
        self:updaterange()
    elseif t == "off" then
        self.enabled = false
        self:updaterange()
    else
        self.enabled = not self.enabled    -- toggle
        self:updaterange()
    end
end
```

接受三种输入：
- `"on"`：开启激光
- `"off"`：关闭激光
- **其他值**（如 `"toggle"`）：切换当前状态

每次状态变更后立即调用 `updaterange()` 重算光束。当 `enabled = false` 时，`updaterange()` 第 311–314 行会清空 `lasertable` 并调用 `updateoutputs()` 清除所有 detector 信号。

### 4.2 `laser:link()` —— 初始化输出连接（第 18–30 行）

```lua
function laser:link()
    self.outtable = {}
    if #self.r > 2 then
        for j, w in pairs(outputs) do
            for i, v in pairs(objects[w]) do
                if tonumber(self.r[4]) == v.cox and tonumber(self.r[5]) == v.coy then
                    v:addoutput(self)
                    self.enabled = false
                end
            end
        end
    end
end
```

在关卡加载时调用。如果 `self.r` 包含第 4、5 个元素（表示该激光发射器被某个逻辑门/开关的输出控制），则在所有可输出信号的实体（`outputs` 列表中的类型）中查找坐标匹配的对象，调用 `v:addoutput(self)` 将自己注册为该对象的下游——这样当开关状态变化时，会通过 `laser:input()` 控制激光的开关。同时默认将激光设为关闭状态（`self.enabled = false`），等待上游信号激活。

---

## 5. 信号输出机制

### 5.1 `laser:updateoutputs()`（第 232–260 行）

每次 `update()` 执行碰撞检测后（以及 `updaterange()` 末尾），都会调用此函数。它做两件事：

**第一步：扫描光束路径上的 detector**（第 233–255 行）

遍历 `lasertable` 的每一段，沿光束方向逐 tile 调用 `self:checktile(x, y)`。

**第二步：清除未命中的 detector**（第 257–259 行）

```lua
for i, v in pairs(self.outtable) do
    v:clear()
end
```

对上一帧记录在 `outtable` 中的所有 detector 调用 `clear()`。

### 5.2 `laser:checktile(x, y)`（第 262–270 行）

```lua
function laser:checktile(x, y)
    for i, v in pairs(objects["laserdetector"]) do
        if x == v.cox and y == v.coy and (v.cox ~= self.r[4] or v.coy ~= self.r[5]) then
            table.insert(self.outtable, v)
            v:input("on")
        end
    end
end
```

检查当前 tile 是否存在 `laserdetector`。条件 `(v.cox ~= self.r[4] or v.coy ~= self.r[5])` 排除自身的输出连接目标，避免信号回环。如果找到 detector：
- 将其加入 `self.outtable`（记录本帧命中）
- 调用 `v:input("on")` 向 detector 发送激活信号

### 5.3 `laserdetector` 侧的信号处理（`laserdetector.lua`）

`laserdetector` 作为接收端，其信号流转如下：

| 方法 | 行为 |
|------|------|
| `input("on")`（第 28–33 行） | 设 `self.out = "on"`，同时设 `allowclear = false` 阻止本帧被清除 |
| `clear()`（第 51–55 行） | 仅当 `allowclear == true` 时将 `out` 置为 `"off"`。被 `input()` 命中过的 detector 本帧不会被 clear |
| `update()`（第 15–25 行） | 每帧重置 `allowclear = true`；若 `out` 状态发生变化，向自己的 `outtable`（下游链路）广播新状态 |

**时序**：

1. **帧开始**：`laserdetector:update()` 重置 `allowclear = true`
2. **激光 update**：`laser:update()` → `updateoutputs()` → 对所有命中的 detector 调 `input("on")`，对未命中的调 `clear()`
3. **被命中的 detector**：`out = "on"`，`allowclear = false`（后续 clear 无效）
4. **未被命中的 detector**：`clear()` 将 `out` 设为 `"off"`
5. **下一帧 detector:update()**：检测到 `out` 变化，向下游广播

这样形成了一个**逐帧刷新**的信号系统：只要激光持续照射 detector，detector 就保持 `"on"`；一旦光束被阻断或发射器关闭，detector 在下一帧自动变为 `"off"`。

---

## 6. 整体数据流图

```
  [开关/逻辑门]
       │ output signal
       ▼
  laser:input(t)          ── 控制激光开关
       │
       ▼
  laser:updaterange()     ── 从发射器沿方向追踪，生成 lasertable
       │                      （处理传送门跳转、门阻挡、实心 tile 终止）
       ▼
  laser:update()          ── 逐段 AABB 碰撞检测
       │                      遇到 player/box/goomba/koopa → 截断光束
       │                      通知被碰撞实体 obj:laser(反方向)
       ▼
  laser:updateoutputs()   ── 沿光束路径逐 tile 扫描
       │                      命中 laserdetector → detector:input("on")
       │                      未命中 → detector:clear()
       ▼
  laserdetector:update()  ── 状态变化时向下游广播 (output 链路)
       │
       ▼
  [下游实体: 门、移动平台、其他激光等]
```

---

## 7. 关键设计要点

1. **光束截断是破坏性的**：碰撞后 `lasertable` 被直接替换为截断后的新表（第 90 行），后续段被丢弃。恢复需要重新调用 `updaterange()` 全量重算。

2. **每帧仅处理一次截断**：碰撞循环在 `break`（第 93/135/177/218 行）后立即退出，不会在同帧内处理多个碰撞体。这是因为截断后后续段已不存在。

3. **`block` 状态标记用于去抖**：`self.blocked` 防止在无碰撞时反复调用 `updaterange()`。只有从"被阻挡"变为"无阻挡"时才触发重算（第 226–229 行）。

4. **信号是逐帧刷新的**：`updateoutputs()` 每次都先 `clear()` 所有旧 detector，再由 `checktile()` 重新激活被照射的 detector。这保证了遮挡物移走后信号能正确消失。

5. **`checkrect` 的碰撞列表硬编码**：仅检测 `player`、`box`、`goomba`、`koopa` 四种实体（第 61/103/145/187 行），砖块等静态地形的阻挡由 `updaterange()` 中的 `tilequads` 碰撞检查处理。
