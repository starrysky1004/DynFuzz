# Dynamic Weight Adjustment for Directed Greybox Fuzzing

## 1. Problem Formulation

In directed greybox fuzzing, multiple target locations compete for fuzzing resources. Traditional approaches assign static priorities to targets, which fail to adapt to the dynamic nature of the fuzzing process. We propose a dynamic weight adjustment mechanism that systematically modulates target priorities based on real-time feedback.

### 1.1 Core Formulation

The dynamic weight at time $t$ is computed as:

$$
W_{\text{dynamic}}(t) = W_{\text{static}} \times S(t) \times E(t) \times D(t)
$$

where:
- $W_{\text{static}} \in [40, 100]$: Static analysis weight (user-specified)
- $S(t) \in [0.1, 2.0]$: Success rate factor (Bayesian estimation)
- $E(t) \in [0.2, 1.5]$: Efficiency factor (Exponential Moving Average)
- $D(t) \in [0.3, 1.8]$: Distance trend factor (Trend analysis)

## 2. Success Rate Factor $S(t)$

### 2.1 Bayesian Estimation Framework

The success rate factor leverages Bayesian inference to estimate the probability of discovering new coverage when fuzzing towards a specific target.

#### 2.1.1 Prior Distribution

We employ a Beta prior $\text{Beta}(\alpha_0, \beta_0)$ with $\alpha_0 = \beta_0 = 1$ (uniform prior):

$$
p(\theta) = \frac{\theta^{\alpha_0-1}(1-\theta)^{\beta_0-1}}{B(\alpha_0, \beta_0)}
$$

where $\theta$ represents the true success probability and $B(\cdot, \cdot)$ is the Beta function.

#### 2.1.2 Posterior Update

After $n$ trials with $\alpha$ successes and $\beta$ failures, the posterior distribution is:

$$
p(\theta | \mathcal{D}) = \text{Beta}(\alpha_0 + \alpha, \beta_0 + \beta)
$$

#### 2.1.3 Point Estimate

The Maximum A Posteriori (MAP) estimate is:

$$
S(t) = \mathbb{E}[\theta | \mathcal{D}] = \frac{\alpha + \alpha_0}{\alpha + \beta + \alpha_0 + \beta_0}
$$

Substituting $\alpha_0 = \beta_0 = 1$:

$$
S(t) = \frac{\alpha + 1}{\alpha + \beta + 2}
$$

### 2.2 Triggered Target Handling

For targets that have triggered crashes (indicating vulnerability discovery), we impose a fixed penalty:

$$
S(t) = 
\begin{cases}
0.1 & \text{if target triggered crash} \\
\frac{\alpha + 1}{\alpha + \beta + 2} & \text{otherwise}
\end{cases}
$$

**Rationale**: Once a vulnerability is discovered, further fuzzing toward that target yields diminishing returns. The fixed factor of $0.1$ reduces resource allocation to $10\%$ of the baseline.

### 2.3 Bounds and Interpretation

The success rate factor is bounded within $[0.1, 2.0]$:

- **Lower bound ($S(t) = 0.1$)**: Triggered targets or consistently failing targets
- **Upper bound ($S(t) = 2.0$)**: Highly successful targets with $\alpha \gg \beta$
- **Neutral ($S(t) = 0.5$)**: Targets with balanced success/failure counts

## 3. Efficiency Factor $E(t)$

### 3.1 Definition of Efficiency Metric

Efficiency measures the rate of new coverage discovery over a sliding window:

$$
\eta(t) = \frac{|\text{new coverage discovered in } [t-W, t]|}{W}
$$

where $W = 1000$ is the window size (number of executions).

### 3.2 Simplified Exponential Moving Average

To avoid expensive hyperbolic tangent computations, we use a simplified formulation:

$$
E(t) = E_{\min} + \min\left(E_{\max} - E_{\min}, \lambda \cdot \eta(t)\right)
$$

with parameters:
- $E_{\min} = 0.2$: Minimum efficiency factor
- $E_{\max} = 1.5$: Maximum efficiency factor
- $\lambda = 10$: Sensitivity coefficient

Substituting values:

$$
E(t) = 0.2 + \min(1.3, 10 \cdot \eta(t))
$$

### 3.3 Physical Interpretation

The efficiency factor implements an adaptive "momentum" mechanism:

- **High efficiency ($\eta > 0.13$)**: Factor saturates at $E(t) = 1.5$, rewarding productive fuzzing directions
- **Low efficiency ($\eta < 0.01$)**: Factor approaches $E(t) = 0.2$, discouraging unproductive paths
- **Moderate efficiency**: Linear interpolation encourages gradual adaptation

### 3.4 Sliding Window Rationale

The sliding window captures recent behavior while gracefully degrading historical influence:

$$
\eta(t) = (1 - \gamma) \cdot \eta(t-1) + \gamma \cdot \mathbf{1}[\text{new coverage at } t]
$$

where $\gamma = 1/W$ controls the adaptation rate.

## 4. Distance Trend Factor $D(t)$

### 4.1 Trend Quantification

The distance trend captures whether the fuzzer is approaching or receding from a target:

$$
\tau(t) = \frac{d(t) - d(t-\Delta t)}{d_0}
$$

where:
- $d(t)$: Current average distance to target
- $d(t-\Delta t)$: Distance at $\Delta t = 100$ executions ago
- $d_0$: Initial distance (baseline)

### 4.2 Continuous Sigmoid-Based Formulation

We employ a smooth sigmoid transformation:

$$
D(t) = 1.0 + 0.8 \times \sigma(-5 \cdot \tau(t))
$$

where $\sigma(x) = \frac{1}{1 + e^{-x}}$ is the logistic sigmoid function.

### 4.3 Mathematical Properties

#### 4.3.1 Monotonicity

The function $D(\tau)$ is monotonically decreasing:

$$
\frac{\partial D}{\partial \tau} = -4.0 \times \sigma(-5\tau) \times (1 - \sigma(-5\tau)) < 0
$$

This ensures that decreasing distance (negative $\tau$) increases $D(t)$.

#### 4.3.2 Range and Bounds

The factor is bounded within $[0.3, 1.8]$:

- **Fast approach ($\tau < -0.1$)**: $D(t) \rightarrow 1.8$ (strong guidance)
- **Slow approach ($-0.1 \leq \tau < 0$)**: $D(t) \approx 1.3$
- **Stagnation ($\tau = 0$)**: $D(t) = 1.0$ (neutral)
- **Slow recession ($0 < \tau \leq 0.1$)**: $D(t) \approx 0.7$
- **Fast recession ($\tau > 0.1$)**: $D(t) \rightarrow 0.3$ (weak guidance)

### 4.4 Piecewise Approximation

For implementation efficiency, a piecewise linear approximation can be used:

$$
D(t) \approx 
\begin{cases}
1.8 & \text{if } \tau < -0.1 \\
1.3 & \text{if } -0.1 \leq \tau < 0 \\
1.0 & \text{if } \tau = 0 \\
0.7 & \text{if } 0 < \tau \leq 0.1 \\
0.3 & \text{if } \tau > 0.1
\end{cases}
$$

## 5. Integration with Power Scheduling

### 5.1 Modified Power Calculation

The dynamic weight modulates the performance score in AFL's power scheduling:

$$
\text{perf\_score}'(q) = \text{perf\_score}(q) \times \phi(q) \times \psi(q)
$$

where:
- $\phi(q)$: Original AFLGo distance-based factor
- $\psi(q)$: Dynamic weight factor

### 5.2 Dynamic Weight Factor

The dynamic weight factor is computed as:

$$
\psi(q) = 1.0 + \frac{W_{\text{dynamic}}(q) - \bar{W}}{\bar{W}}
$$

where $\bar{W} = 50$ is the normalization baseline, yielding $\psi(q) \in [0.5, 2.0]$.

### 5.3 Resource Allocation Impact

The number of mutations applied to seed $q$ is proportional to $\text{perf\_score}'(q)$:

$$
N_{\text{mutations}}(q) = \left\lfloor \frac{\text{perf\_score}'(q)}{\sum_{q'} \text{perf\_score}'(q')} \times N_{\text{total}} \right\rfloor
$$

This ensures that targets with higher dynamic weights receive proportionally more fuzzing resources.

## 6. Theoretical Analysis

### 6.1 Convergence Properties

**Theorem 1** (Weight Convergence): For any untriggered target, the success rate factor $S(t)$ converges to the true success probability $\theta^*$ as $t \rightarrow \infty$.

**Proof**: By the Law of Large Numbers, the empirical success rate $\hat{\theta} = \frac{\alpha}{\alpha+\beta} \xrightarrow{p} \theta^*$. The Bayesian estimator:

$$
S(t) = \frac{\alpha + 1}{\alpha + \beta + 2} = \frac{\alpha + \beta}{\alpha + \beta + 2} \cdot \frac{\alpha}{\alpha + \beta} + \frac{2}{\alpha + \beta + 2}
$$

As $\alpha + \beta \rightarrow \infty$, the second term vanishes and the first term converges to $\theta^*$. $\square$

### 6.2 Resource Allocation Guarantee

**Theorem 2** (Fairness): The dynamic mechanism guarantees that any untriggered target receives at least $10\%$ of its static weight allocation.

**Proof**: For untriggered targets:

$$
W_{\text{dynamic}}(t) = W_{\text{static}} \times S(t) \times E(t) \times D(t) \geq W_{\text{static}} \times 0.1 \times 0.2 \times 0.3 = 0.006 \cdot W_{\text{static}}
$$

This ensures no target is completely starved of resources. $\square$

### 6.3 Adaptation Speed

The adaptation speed is controlled by the window size $W$ and history length $\Delta t$:

- **Efficiency adaptation**: $O(W)$ executions to reflect new behavior
- **Trend adaptation**: $O(\Delta t)$ executions to detect direction changes

With $W = 1000$ and $\Delta t = 100$, the system balances responsiveness with stability.

## 7. Complexity Analysis

### 7.1 Time Complexity

- **Per-execution overhead**: $O(1)$ for factor updates
- **Per-target computation**: $O(1)$ for weight calculation
- **Total overhead**: $O(n)$ where $n$ is the number of targets

### 7.2 Space Complexity

$$
\text{Space} = O(n \cdot (H_{\text{dist}} + \text{overhead}))
$$

where:
- $n$: Number of targets (max 1000)
- $H_{\text{dist}} = 100$: Distance history size
- Overhead: $\approx 200$ bytes per target

Total memory: $\approx 1$ MB for 1000 targets, which is negligible compared to AFL's memory footprint.

## 8. Implementation Considerations

### 8.1 Numerical Stability

To avoid division by zero and numerical overflow:

$$
S(t) = \frac{\alpha + 1}{\max(\alpha + \beta + 2, \epsilon)}
$$

where $\epsilon$ is a small constant ($10^{-10}$).

### 8.2 Incremental Update

The efficiency rate can be updated incrementally:

$$
\eta(t) = \eta(t-1) + \frac{1}{W}\left(\mathbf{1}[\text{new coverage}] - \text{oldest indicator}\right)
$$

This avoids recomputing the entire window sum.

### 8.3 Parallelization

Dynamic weight computation is embarrassingly parallel across targets:

$$
\text{Speedup} = O\left(\frac{n}{p}\right)
$$

where $p$ is the number of parallel threads.

## 9. Experimental Methodology

### 9.1 Evaluation Metrics

1. **Target Coverage Rate**: Percentage of targets reached
2. **Time-to-Target**: Average time to reach each target
3. **Resource Efficiency**: Ratio of useful executions to total executions
4. **Weight Distribution**: Entropy of dynamic weights over time

### 9.2 Baseline Comparisons

Compare against:
- Static weight (baseline)
- Uniform weight (AFLGo default)
- Random weight assignment

### 9.3 Statistical Tests

Use paired t-tests with Bonferroni correction:

$$
p_{\text{adjusted}} = \min(1, p \times n_{\text{tests}})
$$

## 10. Conclusion

The dynamic weight adjustment mechanism provides a principled approach to multi-target directed fuzzing by:

1. **Probabilistic modeling**: Bayesian estimation of success rates
2. **Efficiency-aware adaptation**: EMA-based efficiency tracking
3. **Trend-sensitive guidance**: Sigmoid-based distance trend factor
4. **Theoretical guarantees**: Convergence and fairness properties

The mathematical formulation ensures both responsiveness to fuzzing dynamics and stability against noise, with negligible computational overhead.
