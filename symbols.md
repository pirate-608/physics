## 一、上下标与运算

| 功能 | LaTeX 代码 | 示例效果 | 说明 |
|------|------------|----------|------|
| 上标 | `a^{b}` | $a^{b}$ | 花括号内可写多个字符 |
| 下标 | `a_{b}` | $a_{b}$ | 同上 |
| 上下标同时 | `a_{b}^{c}` | $a_{b}^{c}$ | 顺序不限 |
| 嵌套 | `a_{b_{c}}` | $a_{b_{c}}$ | 多层下标 |
| 导数/撇 | `f'(x)` 或 `f^{\prime}` | $f'(x)$ | 单引号即为导数 |
| 二阶导 | `f''(x)` | $f''(x)$ | 两个单引号 |
| 偏导数 | `\frac{\partial f}{\partial x}` | $\frac{\partial f}{\partial x}$ | 偏微分符号 |
| 梯度 | `\nabla f` | $\nabla f$ | 那勃勒算子 |

## 二、根式与分式

| 功能 | LaTeX 代码 | 示例效果 |
|------|------------|----------|
| 平方根 | `\sqrt{x}` | $\sqrt{x}$ |
| n次根 | `\sqrt[n]{x}` | $\sqrt[n]{x}$ |
| 立方根 | `\sqrt[3]{x}` | $\sqrt[3]{x}$ |
| 分式 | `\frac{a}{b}` | $\frac{a}{b}$ |
| 行内分式 | `\tfrac{a}{b}` | $\tfrac{a}{b}$（更小） |
| 连分式 | `\cfrac{a}{b}` | 用于连分数，保持正常大小 |

## 三、对数与指数

| 功能 | LaTeX 代码 | 示例效果 |
|------|------------|----------|
| 自然对数 | `\ln x` | $\ln x$ |
| 常用对数 | `\log_{10} x` | $\log_{10} x$ |
| 任意底对数 | `\log_{a} b` | $\log_{a} b$ |
| 自然指数 | `e^{x}` 或 `\exp(x)` | $e^{x}$ 或 $\exp(x)$ |
| 常用指数 | `2^{n}` | $2^{n}$ |

## 四、极限与微积分

| 功能 | LaTeX 代码 | 示例效果 |
|------|------------|----------|
| 极限 | `\lim_{x \to a} f(x)` | $\lim_{x \to a} f(x)$ |
| 极限（行内） | `\lim\limits_{x \to a} f(x)` | $\lim\limits_{x \to a} f(x)$（下方显示） |
| 左极限 | `\lim_{x \to a^{-}}` | $\lim_{x \to a^{-}}$ |
| 右极限 | `\lim_{x \to a^{+}}` | $\lim_{x \to a^{+}}$ |
| 不定积分 | `\int f(x) dx` | $\int f(x) dx$ |
| 定积分 | `\int_{a}^{b} f(x) dx` | $\int_{a}^{b} f(x) dx$ |
| 二重积分 | `\iint_{D} f(x,y) dA` | $\iint_{D} f(x,y) dA$ |
| 三重积分 | `\iiint_{V} f(x,y,z) dV` | $\iiint_{V} f(x,y,z) dV$ |
| 环路积分 | `\oint_{C} \vec{F} \cdot d\vec{r}` | $\oint_{C} \vec{F} \cdot d\vec{r}$ |
| 微分算子 | `\frac{d}{dx}` | $\frac{d}{dx}$ |
| 偏微分 | `\frac{\partial}{\partial x}` | $\frac{\partial}{\partial x}$ |

## 五、求和、乘积与其他大型运算符

| 功能 | LaTeX 代码 | 示例效果 |
|------|------------|----------|
| 求和 | `\sum_{i=1}^{n} a_i` | $\sum_{i=1}^{n} a_i$ |
| 乘积 | `\prod_{i=1}^{n} a_i` | $\prod_{i=1}^{n} a_i$ |
| 并集 | `\bigcup_{i=1}^{n} A_i` | $\bigcup_{i=1}^{n} A_i$ |
| 交集 | `\bigcap_{i=1}^{n} A_i` | $\bigcap_{i=1}^{n} A_i$ |
| 上积 | `\coprod_{i=1}^{n} A_i` | $\coprod_{i=1}^{n} A_i$ |

## 六、高等数学常用符号

| 符号 | LaTeX 代码 | 含义 |
|------|------------|------|
| ∞ | `\infty` | 无穷大 |
| ∼ | `\sim` | 渐近等价 |
| ≈ | `\approx` | 约等于 |
| ≅ | `\cong` | 同构/全等 |
| ≪ | `\ll` | 远小于 |
| ≫ | `\gg` | 远大于 |
| ∝ | `\propto` | 正比于 |
| → | `\to` 或 `\rightarrow` | 趋向于 |
| ⇒ | `\Rightarrow` | 蕴含 |
| ⇔ | `\Leftrightarrow` | 当且仅当 |
| ∀ | `\forall` | 对于所有 |
| ∃ | `\exists` | 存在 |
| ∄ | `\nexists` | 不存在 |
| ∈ | `\in` | 属于 |
| ∉ | `\notin` | 不属于 |
| ⊂ | `\subset` | 子集 |
| ⊆ | `\subseteq` | 子集或相等 |
| ∅ | `\emptyset` 或 `\varnothing` | 空集 |
| ℝ | `\mathbb{R}` | 实数集（需 amssymb） |
| ℚ | `\mathbb{Q}` | 有理数集 |
| ℤ | `\mathbb{Z}` | 整数集 |
| ℕ | `\mathbb{N}` | 自然数集 |
| ℂ | `\mathbb{C}` | 复数集 |

## 七、括号自动调整（高数必备）

```latex
\left( \frac{a}{b} \right)     % 自动调整大小的括号
\left[ \int_{0}^{1} x dx \right] 
\left\{ \sum_{i=1}^{n} a_i \right\}
\left| \frac{\partial f}{\partial x} \right|
\left\| \vec{v} \right\|
```

## 八、完整示例（高数常用表达式）

```latex
% 导数定义
f'(x) = \lim_{h \to 0} \frac{f(x+h) - f(x)}{h}

% 泰勒展开
e^{x} = \sum_{n=0}^{\infty} \frac{x^{n}}{n!}

% 欧拉公式
e^{i\theta} = \cos\theta + i\sin\theta

% 定积分
\int_{a}^{b} f(x) dx = F(b) - F(a)

% 拉普拉斯算子
\nabla^{2} f = \frac{\partial^{2} f}{\partial x^{2}} + \frac{\partial^{2} f}{\partial y^{2}}

% 对数换底公式
\log_{a} b = \frac{\ln b}{\ln a}
```

## 快速记忆
- **上标**：`^`  
- **下标**：`_`  
- **分式**：`\frac{}{}`  
- **根号**：`\sqrt{}`  
- **对数**：`\ln`、`\log`  
- **极限**：`\lim`  
- **积分**：`\int`  
- **求和**：`\sum`  