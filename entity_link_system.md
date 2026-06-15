# Mari0 关卡编辑器 — Entity 输入输出链接系统工作机制

## 目录

1. [系统总览](#1-系统总览)
2. [输入/输出设备定义与 ID 对应关系](#2-输入输出设备定义与-id-对应关系)
3. [link 数据在关卡文件中的存储格式](#3-link-数据在关卡文件中的存储格式)
4. [loadmap 解析流程](#4-loadmap-解析流程)
5. [link() 回调如何通过坐标匹配建立信号连接](#5-link-回调如何通过坐标匹配建立信号连接)
6. [运行时信号传递机制](#6-运行时信号传递机制)
7. [编辑器中链接的创建流程](#7-编辑器中链接的创建流程)

---

## 1. 系统总览

Mari0 的关卡编辑器采用了一套**观察者模式（Observer Pattern）**的信号链接系统。每个可交互设备要么是**输入设备（Input）**（接收信号并响应），要么是**输出设备（Output）**（产生信号并发送），部分设备兼具双重身份。

信号流方向为：

```
输出设备 (Output) ──信号──→ 输入设备 (Input)
  (按钮、激光探测器等)         (门、灯、激光发射器等)
```

链接关系在关卡数据中以**坐标对**形式存储，在关卡加载时通过 `link()` 回调函数进行**延迟解析**，将逻辑连接转化为运行时的对象引用。

---

## 2. 输入/输出设备定义与 ID 对应关系

### 2.1 定义位置

在 `game.lua` 第 49–53 行定义了全局的输入输出表：

```lua
-- game.lua:49-53
inputs = { "door", "groundlight", "wallindicator", "cubedispenser",
           "walltimer", "notgate", "laser", "lightbridge"}
inputsi = {28, 29, 30, 43, 44, 45, 46, 47, 48, 67, 74, 84,
           52, 53, 54, 55, 36, 37, 38, 39}

outputs = { "button", "laserdetector", "box", "pushbutton",
            "walltimer", "notgate"}
outputsi = {40, 56, 57, 58, 59, 20, 68, 69, 74, 84}
```

- `inputs` / `outputs`：设备类型名（字符串），用于在 `objects` 全局表中查找实例。
- `inputsi` / `outputsi`：对应的**实体瓦片编号（entity tile ID）**，用于在关卡数据 `map[x][y][2]` 中识别设备类型。

### 2.2 输入设备（Input）— 接收信号

| 设备名称 | 实体类型名 | 瓦片 ID（inputsi） | 说明 |
|----------|-----------|-------------------|------|
| 门 | `door` | 28, 29, 30 | 垂直门、水平门等变体 |
| 地灯 | `groundlight` | 43, 44, 45, 46, 47, 48 | 6 个方向变体 |
| 墙壁指示灯 | `wallindicator` | 67 | — |
| 方块分配器 | `cubedispenser` | 74 | — |
| 墙壁计时器 | `walltimer` | 84 | 同时也是输出设备 |
| 非门 | `notgate` | 52, 53, 54, 55 | 同时也是输出设备 |
| 激光发射器 | `laser` | 36, 37, 38, 39 | 4 个方向变体 |
| 光桥 | `lightbridge` | — (共用 laser ID) | 4 个方向变体 |

### 2.3 输出设备（Output）— 产生信号

| 设备名称 | 实体类型名 | 瓦片 ID（outputsi） | 说明 |
|----------|-----------|--------------------|-------|
| 按钮（地面） | `button` | 40 | 玩家/箱子踩下触发 |
| 激光探测器 | `laserdetector` | 56, 57, 58, 59 | 4 个方向变体 |
| 箱子 | `box` | 20 | 放在按钮上时触发 |
| 按压按钮 | `pushbutton` | 68, 69 | 左/右两个方向 |
| 墙壁计时器 | `walltimer` | 74 | 同时也是输入设备 |
| 非门 | `notgate` | 84 | 同时也是输入设备 |

### 2.4 双重身份设备

`walltimer` 和 `notgate` 同时出现在 `inputs` 和 `outputs` 表中，它们既能接收信号，又能转发/变换信号给下游设备：

- **walltimer**（`walltimer.lua:68-82`）：收到 `"on"` / `"toggle"` 信号后启动计时器，计时结束后向下游发送 `"off"` 信号。
- **notgate**（`notgate.lua:54-67`）：对输入信号取反——收到 `"on"` 时向下游发送 `"off"`，反之亦然。

---

## 3. link 数据在关卡文件中的存储格式

### 3.1 关卡文件中的原始格式

关卡文件中每个瓦片格的数据用 `-` 分隔。一个带链接的输入设备瓦片数据形如：

```
28-link-10-5
```

其中：
- `28` — 实体瓦片 ID（`r[1]`），表示这是一扇门（door）
- `link` — 固定关键字标记（`r[2]`，字符串，注意：不是数字）
- `10` — 链接目标的 X 坐标（`r[3]`，但在解析后变为 `r[4]`，见下文）
- `5` — 链接目标的 Y 坐标

实际上，`r` 数组的索引分布取决于实体自身的附加属性字段数量。对于大多数输入设备（door、laser、lightbridge 等），数据结构为：

```
r[1] = 实体瓦片ID
r[2] = "link"（关键字）
r[3] → 被解析为 tonumber 后存为 r[3]（但在 link() 中不直接使用）
r[4] = 链接目标 X 坐标（tonumber 后的值）
r[5] = 链接目标 Y 坐标
```

> **注意**：对于 `walltimer`，由于 `r[3]` 存储了计时器时长参数，link 数据被推到了 `r[4]="link"`, `r[5]=目标X`, `r[6]=目标Y`。

### 3.2 没有链接的设备

没有链接的设备数据中不包含 `"link"` 关键字，`r` 数组仅有实体自身属性：

```
28          → 一扇普通的门，没有链接
40          → 一个地面按钮（输出设备不需要存储链接数据）
```

---

## 4. loadmap 解析流程

`loadmap` 函数（`game.lua`）负责将关卡文件中的原始文本数据转化为运行时的对象图。链接相关流程分为三个阶段：

### 阶段一：解析原始瓦片数据（game.lua:2259-2277）

```lua
-- game.lua:2259-2277
for x = 1, #t/15 do
    map[x] = {}
    for y = 1, 15 do
        map[x][y] = {}
        map[x][y]["gels"] = {}

        local r = tostring(t[(y-1)*(#t/15)+x]):split("-")

        if tonumber(r[1]) > smbtilecount+portaltilecount+customtilecount then
            r[1] = 1
        end

        for i = 1, #r do
            if r[i] ~= "link" then
                map[x][y][i] = tonumber(r[i])  -- 数字字段转为数值
            else
                map[x][y][i] = r[i]             -- "link" 保持为字符串
            end
        end
```

**关键逻辑**：`split("-")` 将 `"28-link-10-5"` 拆分为 `{"28", "link", "10", "5"}`。随后逐个处理——数字转为 `tonumber`，唯独 `"link"` 保持为字符串。这使得后续可以通过 `r[i] == "link"` 检测链接是否存在。

解析后 `map[x][y]` 的数据为：`{28, "link", 10, 5}`。

### 阶段二：实例化实体对象（game.lua:2315-2384）

根据 `r[2]`（实体子类型标记）创建对应的 Lua 对象，并将完整的 `r` 数组传入构造函数：

```lua
-- game.lua:2316-2384（部分摘录）
elseif t == "doorver" then
    table.insert(objects["door"], door:new(x, y, r, "ver"))        -- r 传入
elseif t == "wallindicator" then
    table.insert(objects["wallindicator"], wallindicator:new(x, y, r))  -- r 传入
elseif t == "laserright" then
    table.insert(objects["laser"], laser:new(x, y, "right", r))    -- r 传入
elseif t == "lightbridgeright" then
    table.insert(objects["lightbridge"], lightbridge:new(x, y, "right", r))  -- r 传入
elseif t == "timer" then
    table.insert(objects["walltimer"], walltimer:new(x, y, r[3], r))  -- r[3]=时长, r 传入
elseif t == "notgate" then
    table.insert(objects["notgate"], notgate:new(x, y, r))         -- r 传入
```

每个实体在 `init` 中保存 `self.r = r`，例如：

```lua
-- lightbridge.lua:3-7
function lightbridge:init(x, y, dir, r)
    self.cox = x
    self.coy = y
    self.dir = dir
    self.r = r              -- 保存完整瓦片数据（含 link 信息）
```

**输出设备不需要接收 `r`**（如 `button:new(x, y)` 不传 `r`），因为链接信息存储在输入设备一侧。

### 阶段三：建立链接（game.lua:2460-2467）

所有实体实例化完毕后，统一调用 `link()` 方法：

```lua
-- game.lua:2460-2467
--Add links
for i, v in pairs(objects) do
    for j, w in pairs(v) do
        if w.link then
            w:link()
        end
    end
end
```

**为什么需要延迟链接？** 因为输入设备的 `link()` 需要通过坐标查找输出设备实例。如果在创建过程中立即链接，目标输出设备可能尚未被实例化。所以必须先创建所有实体，再统一解析链接。

---

## 5. link() 回调如何通过坐标匹配建立信号连接

### 5.1 标准模式（door / laser / lightbridge / wallindicator / groundlight）

以 `lightbridge.lua:15-27` 为例：

```lua
-- lightbridge.lua:15-27
function lightbridge:link()
    self.outtable = {}                          -- (1) 清空输出表
    if #self.r > 2 then                         -- (2) 检查是否有 link 数据
        for j, w in pairs(outputs) do           -- (3) 遍历所有输出设备类型
            for i, v in pairs(objects[w]) do    -- (4) 遍历该类型的每个实例
                if tonumber(self.r[4]) == v.cox
                   and tonumber(self.r[5]) == v.coy then  -- (5) 坐标匹配
                    v:addoutput(self)           -- (6) 注册到输出设备的 outtable
                    self.enabled = false        -- (7) 初始禁用，等待信号
                end
            end
        end
    end
end
```

**逐步解释**：

1. **清空 `outtable`**：防止重复调用 `link()` 时产生重复注册。
2. **`#self.r > 2`**：如果 `r` 数组只有 1-2 个元素（实体 ID + 子类型），说明没有链接数据，直接返回。
3. **遍历 `outputs` 全局表**：即 `{"button", "laserdetector", "box", "pushbutton", "walltimer", "notgate"}`。
4. **遍历该类型的每个实例**：通过 `objects[w]` 获取该类型的所有对象。
5. **坐标匹配**：将 `self.r[4]`（目标 X）和 `self.r[5]`（目标 Y）与每个输出设备的 `v.cox` / `v.coy` 比较。
6. **`v:addoutput(self)`**：将自身（输入设备）添加到输出设备的监听列表中。
7. **`self.enabled = false`**：laser 和 lightbridge 特有——被链接的设备默认关闭，等待输出设备的 `"on"` 信号激活。

`laser:link()`（`laser.lua:18-30`）与 `lightbridge:link()` 完全一致。

`door:link()`（`door.lua:35-46`）也相同，但没有第 7 步（不设 `enabled = false`，门默认处于激活状态）。

### 5.2 偏移模式（walltimer / notgate）

`walltimer` 的 `r` 数组中 `r[3]` 被计时器时长占用，导致 link 数据后移一位：

```lua
-- walltimer.lua:17-27
function walltimer:link()
    if #self.r > 3 then                         -- 注意：检查 > 3 而非 > 2
        for j, w in pairs(outputs) do
            for i, v in pairs(objects[w]) do
                if tonumber(self.r[5]) == v.cox -- 注意：r[5] 而非 r[4]
                   and tonumber(self.r[6]) == v.coy then  -- r[6] 而非 r[5]
                    v:addoutput(self)
                end
            end
        end
    end
end
```

数据结构对比：

| 设备 | r[1] | r[2] | r[3] | r[4] | r[5] | r[6] |
|------|------|------|------|------|------|------|
| door/laser/lightbridge | 实体ID | 子类型ID | `"link"` | 目标X | 目标Y | — |
| walltimer | 实体ID | 子类型ID | 时长值 | `"link"` | 目标X | 目标Y |

`notgate:link()`（`notgate.lua:15-25`）虽然检查 `#self.r > 3`，但仍使用 `r[4]` 和 `r[5]`，与标准模式一致。这是因为 `notgate` 的 `init` 没有额外的中间参数。

### 5.3 特殊逻辑（cubedispenser）

```lua
-- cubedispenser.lua:38-52
function cubedispenser:link()
    self.outtable = {}
    if #self.r > 2 then
        for j, w in pairs(outputs) do
            for i, v in pairs(objects[w]) do
                if tonumber(self.r[4]) == v.cox
                   and tonumber(self.r[5]) == v.coy then
                    v:addoutput(self)
                    -- 特殊逻辑：如果输出设备所在位置是箱子瓦片，标记已有箱子
                    if entityquads[map[v.cox][v.coy][2]].t == "box" then
                        self.boxexists = true
                    end
                end
            end
        end
    end
end
```

`cubedispenser` 在标准链接逻辑之外，还检查输出设备所在瓦片是否为 `box` 类型，如果是则设置 `self.boxexists = true`，表示分配器上方已有箱子。

### 5.4 addoutput() — 输出设备侧的注册

每个输出设备都实现了一个简单统一的 `addoutput` 方法：

```lua
-- button.lua:52-54
function button:addoutput(a)
    table.insert(self.outtable, a)
end

-- laserdetector.lua:47-49
function laserdetector:addoutput(a)
    table.insert(self.outtable, a)
end
```

将输入设备对象追加到 `self.outtable` 数组中，后续信号发送时遍历此数组。

---

## 6. 运行时信号传递机制

链接建立后，输出设备在运行时通过遍历 `outtable` 向所有已注册的输入设备发送信号。

### 6.1 按钮（button.lua:24-38）

```lua
-- button.lua:24-38
function button:update(dt)
    local colls = checkrect(self.x+5/16, self.y-2/16, 20/16, 1,
                            {"player", "goomba", "koopa", "box"})
    if (#colls > 0) ~= self.out then
        self.out = not self.out
        for i = 1, #self.outtable do
            if self.outtable[i].input then
                if self.out then
                    self.outtable[i]:input("on")    -- 踩下 → 发送 "on"
                else
                    self.outtable[i]:input("off")   -- 离开 → 发送 "off"
                end
            end
        end
    end
end
```

### 6.2 输入设备接收信号

三种信号类型：`"on"`（开启）、`"off"`（关闭）、`"toggle"`（切换）。

```lua
-- lightbridge.lua:29-40
function lightbridge:input(t)
    if t == "on" then
        self.enabled = true
        self:updaterange()
    elseif t == "off" then
        self.enabled = false
        self:updaterange()
    else    -- toggle
        self.enabled = not self.enabled
        self:updaterange()
    end
end
```

### 6.3 信号中继（walltimer / notgate）

双重身份设备通过 `out()` 方法将处理后的信号转发给下游：

```lua
-- walltimer.lua:60-66
function walltimer:out(t)
    for i = 1, #self.outtable do
        if self.outtable[i].input then
            self.outtable[i]:input(t)
        end
    end
end
```

---

## 7. 编辑器中链接的创建流程

### 7.1 开始链接（editor.lua:822-831）

玩家在编辑器中选择链接工具（linktool），**点击输入设备**（瓦片 ID 在 `inputsi` 中）：

```lua
-- editor.lua:822-831
if editorstate == "linktool" then
    local tileX, tileY = getMouseTile(x, y+8*scale)
    local r = map[tileX][tileY]
    if #r > 1 then
        local tile = r[2]
        --LIST OF NUMBERS THAT ARE ACCEPT AS OUTPUT (doors, lights)
        if tablecontains( inputsi, r[2] ) then
            linktoolX, linktoolY = tileX, tileY   -- 记录起始位置
        end
    end
```

### 7.2 完成链接（editor.lua:966-1005）

玩家**拖拽到输出设备**（瓦片 ID 在 `outputsi` 中）释放鼠标：

```lua
-- editor.lua:966-985
if editorstate == "linktool" then
    if linktoolX then
        local startx, starty = linktoolX, linktoolY
        local endx, endy = getMouseTile(x, y+8*scale)

        if startx ~= endx or starty ~= endy then
            local r = map[endx][endy]
            --LIST OF NUMBERS THAT ARE ACCEPTED AS INPUTS (buttons, laserdetectors)
            if #r > 1 and tablecontains( outputsi, r[2] ) then
                r = map[startx][starty]

                local i = 1
                while r[i] ~= "link" and i <= #r do
                    i = i + 1
                end

                map[startx][starty][i] = "link"       -- 写入 link 关键字
                map[startx][starty][i+1] = endx        -- 写入目标 X
                map[startx][starty][i+2] = endy        -- 写入目标 Y
            end
```

**写入逻辑**：从 `r` 数组末尾查找是否已有 `"link"` 标记。如果有则覆盖（修改链接目标），如果没有则在数组末尾追加 `"link", endx, endy`。

随后编辑器重新解析所有链接（editor.lua:990-1005）：

```lua
-- editor.lua:990-1005
--Update links
for i, v in pairs(objects) do         -- 先清空所有 outtable
    for j, w in pairs(v) do
        if w.outtable then
            w.outtable = {}
        end
    end
end

for i, v in pairs(objects) do         -- 再重新调用所有 link()
    for j, w in pairs(v) do
        if w.link then
            w:link()
        end
    end
end
```

---

## 附录：完整信号链路示例

```
玩家踩下按钮 (button)
    ↓ button:update() 检测到碰撞
    ↓ 遍历 self.outtable
    ↓
门 (door):input("on")     ← 门打开
激光 (laser):input("on")  ← 激光开启
光桥 (lightbridge):input("on")  ← 光桥展开
    ↓
    ↓ （如果激光命中探测器）
    ↓
激光探测器 (laserdetector):input("on")
    ↓ laserdetector:update() 检测状态变化
    ↓ 遍历 self.outtable
    ↓
非门 (notgate):input("on")
    ↓ notgate 取反为 "off"
    ↓ notgate:out("off")
    ↓
墙壁计时器 (walltimer):input("off")
    ↓ walltimer 启动计时
    ↓ 计时结束 → walltimer:out("off")
    ↓
门 (door):input("off")    ← 门关闭
```
