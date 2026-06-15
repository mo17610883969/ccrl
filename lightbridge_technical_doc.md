# Mari0 硬光桥（Light Bridge）技术说明文档

> 源文件：`lightbridge.lua`（共 213 行）
> 依赖：`game.lua` 中的 `getPortal()` 全局函数（第 3265 行起）

---

## 一、总体架构

硬光桥系统由两个类构成：

| 类名 | 职责 | 所在行 |
|------|------|--------|
| `lightbridge` | 发射器实体，负责计算桥的路径并管理所有子段 | 第 1–128 行 |
| `lightbridgebody` | 桥体的单个物理片段（1 格宽），负责碰撞与挤压 | 第 132–213 行 |

一个 `lightbridge` 实例会生成多个 `lightbridgebody` 子对象，存入 `self.childtable`（第 9 行）和全局表 `objects["lightbridgebody"]` 中。

---

## 二、`updaterange()` — 路径步进算法（第 59–124 行）

### 2.1 清理阶段（第 60–63 行）

```lua
for i, v in pairs(self.childtable) do
    v.destroy = true       -- 标记所有旧子段为待销毁
end
self.childtable = {}       -- 清空子段引用表
```

每次重新计算路径前，先遍历 `self.childtable`，将每个子段的 `destroy` 标志设为 `true`。
子段的 `update()` 方法（第 197–203 行）检测到 `self.destroy == true` 后返回 `true`，由游戏引擎回收该对象。

### 2.2 初始化步进变量（第 69–74 行）

```lua
local dir = self.dir               -- 当前延伸方向（up/down/left/right）
local startx, starty = self.cox, self.coy  -- 发射器坐标（用于防回环检测）
local x, y = self.cox, self.coy    -- 当前步进游标
local firstcheck = true            -- 首次迭代标记
local quit = false                 -- 门阻挡终止标记
```

### 2.3 while 循环主条件（第 75 行）

```lua
while x >= 1 and x <= mapwidth
  and y >= 1 and y <= 15
  and tilequads[map[x][y][1]].collision == false
  and (x ~= startx or y ~= starty or dir ~= self.dir or firstcheck == true)
  and quit == false do
```

逐条解释：

| 条件 | 含义 |
|------|------|
| `x >= 1 and x <= mapwidth` | 水平不超出地图边界 |
| `y >= 1 and y <= 15` | 垂直不超出地图边界（地图固定 15 行高） |
| `tilequads[map[x][y][1]].collision == false` | 当前格子不是实心碰撞砖（墙壁会阻挡光桥） |
| `x ~= startx or y ~= starty or dir ~= self.dir or firstcheck` | **防回环保护**：如果经过 Portal 传送后又回到了起点同一位置同一方向，则停止；首次迭代用 `firstcheck` 豁免 |
| `quit == false` | 未被门（door）阻挡 |

### 2.4 四方向步进逻辑（第 78–90 行）

每次迭代沿 `dir` 方向前进一格，并在**前进前的位置**创建一个 `lightbridgebody` 子段：

```lua
if dir == "right" then
    x = x + 1
    -- 在 (x-1, y) 创建水平段
    table.insert(objects["lightbridgebody"], lightbridgebody:new(self, x-1, y, "hor"))
elseif dir == "left" then
    x = x - 1
    -- 在 (x+1, y) 创建水平段
    table.insert(objects["lightbridgebody"], lightbridgebody:new(self, x+1, y, "hor"))
elseif dir == "up" then
    y = y - 1
    -- 在 (x, y+1) 创建垂直段
    table.insert(objects["lightbridgebody"], lightbridgebody:new(self, x, y+1, "ver"))
elseif dir == "down" then
    y = y + 1
    -- 在 (x, y-1) 创建垂直段
    table.insert(objects["lightbridgebody"], lightbridgebody:new(self, x, y-1, "ver"))
end
```

**关键设计**：先将游标 `x/y` 前进一格，再在**前进前的格子**创建桥体段。这意味着发射器自身所在的格子不会被创建为桥体。

---

## 三、Portal 穿越机制（第 93–107 行）

### 3.1 检测当前格是否为 Portal 入口

```lua
local portalx, portaly, portalfacing, infacing = getPortal(x, y)
```

调用 `game.lua` 第 3265 行的全局函数 `getPortal(x, y)`。该函数的签名和返回值：

| 返回值 | 含义 |
|--------|------|
| `portalx, portaly` | 出口 Portal 的坐标（若未命中则返回 `false`） |
| `portalfacing` | 出口 Portal 的朝向（即传送后的新方向） |
| `infacing` | 入口 Portal 的朝向（即光桥进入时的方向） |

### 3.2 方向匹配条件（第 94 行）

```lua
if portalx ~= false and (
    (dir == "left"  and infacing == "right") or
    (dir == "right" and infacing == "left")  or
    (dir == "up"    and infacing == "down")  or
    (dir == "down"  and infacing == "up")
) then
```

**核心规则**：光桥必须**正面射入** Portal 才触发传送。即光桥的行进方向 `dir` 必须与入口 Portal 的朝向 `infacing` **相反**：

- 光桥向右（`right`）→ 必须从朝左（`left`）的 Portal 进入
- 光桥向下（`down`）→ 必须从朝上（`up`）的 Portal 进入
- 以此类推

如果光桥是从 Portal 背面/侧面经过，则不触发传送，桥体正常延伸。

### 3.3 坐标与方向转换（第 95–106 行）

```lua
x, y = portalx, portaly       -- 将游标跳到出口 Portal 坐标
dir = portalfacing             -- 更新延伸方向为出口朝向

-- 沿新方向再前进一格（跳过出口 Portal 自身所在的格子）
if dir == "right" then
    x = x + 1
elseif dir == "left" then
    x = x - 1
elseif dir == "up" then
    y = y - 1
elseif dir == "down" then
    y = y + 1
end
```

传送完成后，游标从出口 Portal 位置沿新方向**额外前进一格**，这样下一轮 while 循环将从出口前方的格子继续延伸，避免在出口 Portal 自身格子上重复创建桥体。

### 3.4 `getPortal()` 内部的方向映射逻辑（game.lua 第 3265–3345 行）

`getPortal()` 的核心思路是：

1. **Portal 占两格**：每个 Portal 有主格 `(portalX, portalY)` 和附加格（根据朝向偏移一格，见第 3269–3288 行的 `portal1xplus/yplus` 计算）。
2. **判断入口**：检查传入的 `(x, y)` 是否落在 Portal 1 或 Portal 2 的两格范围内（第 3291 行、第 3322 行）。
3. **计算出口偏移**：
   - 若两个 Portal **朝向不同**（如一个朝上一个朝右），需要根据进入的是 Portal 的哪一格来计算出口偏移量（第 3292–3314 行、第 3323–3344 行的分支逻辑），确保空间映射正确。
   - 若两个 Portal **朝向相同**，直接用简单的坐标差值平移（第 3316 行）：
     ```lua
     return v.portal2X+(x-v.portal1X), v.portal2Y+(y-v.portal1Y), v.portal2facing, v.portal1facing
     ```
4. **双向查找**：先查 Portal 1 → Portal 2（第 3290 行起），再查 Portal 2 → Portal 1（第 3321 行起），保证无论从哪个 Portal 进入都能正确传送。

---

## 四、门（Door）阻挡机制（第 110–122 行）

```lua
for i, v in pairs(objects["door"]) do
    if v.active then
        if v.dir == "ver" then
            if x == v.cox and (y == v.coy or y == v.coy-1) then
                quit = true
            end
        elseif v.dir == "hor" then
            if y == v.coy and (x == v.cox or x == v.cox+1) then
                quit = true
            end
        end
    end
end
```

激活状态的门占据两格空间。当桥体步进游标碰巧落在门的范围内时，设置 `quit = true`，while 循环在下一次判断时终止，桥体到此为止。

---

## 五、`lightbridgebody` 子对象

### 5.1 创建（`init`，第 134–159 行）

```lua
function lightbridgebody:init(parent, x, y, dir)
    parent:addChild(self)     -- 注册到发射器的 childtable
```

根据方向设定不同尺寸的碰撞盒：

| 方向 | 碰撞盒尺寸 | 偏移量 |
|------|-----------|--------|
| 水平 `"hor"` | `width=1, height=1/8` | `x = x-1, y = y-9/16` |
| 垂直 `"ver"` | `width=1/8, height=1` | `x = x-9/16, y = y-1` |

关键物理属性：
- `self.static = true`（第 152 行）：桥体段为静态物体，不受重力影响
- `self.category = 28`（第 154 行）：专属碰撞分类编号
- `self.mask = {true}`（第 156 行）：碰撞掩码

创建完成后立即调用 `self:pushstuff()`（第 158 行），将重叠的物体挤出桥体。

### 5.2 销毁机制（`update`，第 197–203 行）

```lua
function lightbridgebody:update(dt)
    if self.destroy then
        return true     -- 返回 true 通知引擎删除此对象
    else
        return false
    end
end
```

销毁由发射器的 `updaterange()` 触发（第 60–62 行设置 `v.destroy = true`）。这是一种**延迟销毁**模式：标记后等待引擎在下一帧的 `update` 调用中正式移除对象，保证在当帧内不会引起迭代器失效。

### 5.3 `pushstuff()` 物理挤压机制（第 161–195 行）

```lua
function lightbridgebody:pushstuff()
    local col = checkrect(self.x, self.y, self.width, self.height, {"box", "player"})
```

使用 `checkrect()` 检测桥体段碰撞盒内是否有 `box`（箱子）或 `player`（玩家）实体。对每个重叠的实体进行方向性挤出：

**垂直桥体段（`dir == "ver"`）的挤出逻辑（第 165–178 行）**：

```
         ┌───────────┐
         │ 桥体段     │  ← 宽度 1/8
         └───────────┘

   如果实体向右移动 (speedx >= 0):
     优先推向右侧 (self.x + self.width)
     若右侧被占 → 推向左侧 (self.x - v.width)

   如果实体向左移动 (speedx < 0):
     优先推向左侧 (self.x - v.width)
     若左侧被占 → 推向右侧 (self.x + self.width)
```

具体实现通过**二次 `checkrect` 检测**判断目标位置是否被其他物体占据：

```lua
if v.speedx >= 0 then
    if #checkrect(self.x + self.width, v.y, v.width, v.height,
                  {"exclude", v}, true) > 0 then
        v.x = self.x - v.width     -- 右侧被占，推向左
    else
        v.x = self.x + self.width  -- 推向右
    end
else
    if #checkrect(self.x - v.width, v.y, v.width, v.height,
                  {"exclude", v}, true) > 0 then
        v.x = self.x + self.width  -- 左侧被占，推向右
    else
        v.x = self.x - v.width     -- 推向左
    end
end
```

**水平桥体段（`dir == "hor"`）的挤出逻辑（第 179–193 行）**：

逻辑对称，沿 Y 轴挤出：

```
   如果实体向上移动 (speedy <= 0):
     优先推向上方 (self.y - v.height)
     若上方被占 → 推向下方 (self.y + self.height)

   如果实体向下移动 (speedy > 0):
     优先推向下方 (self.y + self.height)
     若下方被占 → 推向上方 (self.y - v.height)
```

**挤压策略总结**：

1. **顺应运动方向**：优先将物体推向其当前运动方向的一侧，减少突兀感
2. **碰撞回避**：通过 `checkrect` 的 `{"exclude", v}` 参数（排除自身）检测目标位置是否被占
3. **强制分离**：即使两侧都被占，仍然选择一个方向执行推送（不会卡死在桥体内）

---

## 六、`addChild()` 注册机制（第 126–128 行）

```lua
function lightbridge:addChild(t)
    table.insert(self.childtable, t)
end
```

由 `lightbridgebody:init()` 第 135 行调用 `parent:addChild(self)` 触发。发射器通过 `childtable` 维护对所有桥体段的引用，以便在 `updaterange()` 中统一标记销毁。

---

## 七、信号控制（`input`，第 29–40 行）

```lua
function lightbridge:input(t)
    if t == "on" then
        self.enabled = true
    elseif t == "off" then
        self.enabled = false
    else
        self.enabled = not self.enabled   -- 切换
    end
    self:updaterange()
end
```

硬光桥可以通过 `link()` 方法（第 15–27 行）连接到地图中的输出信号源。接收到 `"on"`/`"off"`/切换信号后，重新执行 `updaterange()` 重建整条桥体路径。

---

## 八、完整数据流图

```
发射器 lightbridge
  │
  ├── updaterange()
  │     │
  │     ├── 1. 标记所有旧 childtable 子段为 destroy=true
  │     │
  │     ├── 2. while 循环步进:
  │     │     │
  │     │     ├── 沿 dir 方向前进 1 格
  │     │     ├── 在旧格创建 lightbridgebody（new → init → addChild）
  │     │     │     └── init 中调用 pushstuff() 挤出重叠物体
  │     │     │
  │     │     ├── getPortal(x, y) 检测 Portal
  │     │     │     ├── 命中且方向匹配 → 跳转到出口，更新 dir
  │     │     │     └── 未命中 → 继续原方向
  │     │     │
  │     │     └── 检测 door 阻挡 → quit=true 终止循环
  │     │
  │     └── 循环终止条件:
  │           ├── 超出地图边界
  │           ├── 碰到碰撞砖（实心墙）
  │           ├── 回到起点（防无限回环）
  │           └── 被门阻挡
  │
  └── childtable[] ──→ lightbridgebody 实例们
        │
        ├── update(dt): 检查 destroy 标志 → 返回 true 销毁
        ├── draw(): 渲染桥体精灵（水平/垂直旋转）
        └── pushstuff(): 将重叠的 box/player 挤出碰撞盒
```

---

## 九、关键设计要点

1. **全量重建策略**：`updaterange()` 每次被调用时先销毁所有旧段再重新创建，而非增量更新。这在桥体长度有限（地图最宽约数十格）的情况下开销可忽略，且逻辑简洁、不易出错。

2. **Portal 方向约束**：只有正面射入 Portal（行进方向与入口朝向相反）才触发传送。这防止了光桥从 Portal 侧面或背面"穿透"的不合理行为。

3. **防回环检测**：while 条件中的 `(x ~= startx or y ~= starty or dir ~= self.dir or firstcheck)` 确保光桥在两个 Portal 之间形成闭环时能正确终止，而不是无限创建桥体段。

4. **延迟销毁模式**：通过 `destroy` 标志 + `update()` 返回值实现对象的延迟移除，避免在遍历过程中删除对象导致的迭代器失效问题。
