"""Generated from validated drafts by .research-work/new-courses/splice_course.py; edit the drafts, not this file.

Lessons 32.1-32.9 as spec dictionaries for advanced_quant_common.build_course, and
their real-world applications. Every worksheet is recomputed in backend/tests/test_course_deep_learning_finance.py."""

LESSONS = [
    {
        "id": '32.1',
        "part": 1,
        "title": 'Multilayer perceptrons: forward pass, backpropagation and regularization',
        "objective": 'Run a small multilayer perceptron forward and backward by hand, check one gradient by finite differences, take an SGD step, and choose scaling, regularization and early stopping that respect the time order of financial data.',
        "principle": r"""Lesson 7.12 counted the parameters of a small dense network and asked that any neural extension first beat ridge and forest baselines on chronological validation. Lesson 7.8 fitted imputation and scaling inside the training pipeline. This lesson opens the network itself: how a multilayer perceptron (MLP) computes a forecast, how backpropagation computes every gradient in one pass, and which regularization choices survive the low signal-to-noise ratio of returns.

**The model.** A one-hidden-layer MLP maps a feature vector $x\in\mathbb R^{p}$ to a forecast through
$$a=Wx+b,\qquad h=\phi(a),\qquad \hat y=v^\top h+c,$$
where $W$ is the $m\times p$ first-layer weight matrix, $b$ its biases, $\phi$ an elementwise activation, and $v$ and $c$ the output weights and bias. Three activations matter here:
- **tanh**, $\phi(a)=\tanh a$, is centred on zero, bounded in $(-1,1)$, and has slope $\phi'(a)=1-\tanh^2 a$, which is below 0.01 once $|a|$ exceeds 3. A unit in that region has **saturated** and passes almost no gradient back.
- **ReLU**, $\phi(a)=\max(0,a)$, has slope 1 or 0. A unit whose pre-activation is negative on every training row stops updating.
- **The logistic sigmoid**, $\sigma(z)=1/(1+e^{-z})$, turns an output logit into a probability.

**Losses.** For a return forecast the squared loss is $L=\tfrac12(\hat y-y)^2$. For an up/down label $y\in\{0,1\}$ with $p=\sigma(\hat y)$, the binary cross-entropy is $L=-[y\ln p+(1-y)\ln(1-p)]$. In both cases the derivative with respect to the output is the **output error**: $\hat y-y$ for squared loss, and $p-y$ for cross-entropy on a sigmoid. Everything below that error is the same computation.

**Backpropagation.** Rumelhart, Hinton and Williams (1986) described back-propagation, a procedure that trains multilayer networks by repeatedly adjusting the weights to reduce the error between outputs and targets. The gradients come from the chain rule, applied backward through the layers. With $\delta_{\text{out}}=\partial L/\partial\hat y$:
- the output layer has $\partial L/\partial v_j=\delta_{\text{out}}h_j$ and $\partial L/\partial c=\delta_{\text{out}}$;
- each hidden unit receives $\delta_j=\delta_{\text{out}}\,v_j\,\phi'(a_j)$, which is $\delta_{\text{out}}v_j(1-h_j^2)$ for tanh;
- the first layer has $\partial L/\partial W_{jk}=\delta_j x_k$ and $\partial L/\partial b_j=\delta_j$.

The backward pass costs a small constant multiple of the forward pass, whatever the number of parameters. A finite-difference gradient needs two extra forward passes per parameter, so it serves only as a check. The central difference $[L(\theta+\varepsilon)-L(\theta-\varepsilon)]/(2\varepsilon)$ has an error of order $\varepsilon^2$. The rule $\partial L/\partial W_{jk}=\delta_jx_k$ has two practical consequences. A feature's raw scale multiplies its gradient, and an unscaled feature can push $a_j$ into saturation, where $\phi'(a_j)\approx0$ freezes the unit.

**Scaling and initialization.** Standardize each feature with means and standard deviations fitted on the training period only, as in Lesson 7.8. Draw initial weights with a variance that shrinks with the layer's size, so that pre-activations start with variance of order one. PyTorch's `nn.Linear` default and `nn.init.kaiming_uniform_` set the variance proportional to one over the fan-in, and `nn.init.xavier_uniform_` sets it to $\sigma^2=2/(\text{fan}_{\text{in}}+\text{fan}_{\text{out}})$; Goodfellow, Bengio and Courville discuss the reasoning in their chapter on optimization.

**Regularization.**
- **Weight decay** adds $\tfrac{\lambda}{2}\lVert w\rVert^2$ to the loss, so every gradient gains $\lambda w$ and weights shrink toward zero.
- **Dropout** zeroes a random fraction of hidden units on each training step and rescales the survivors; at prediction time all units are used.
- **Early stopping** keeps the parameters from the epoch with the lowest loss on a validation fold. With time-ordered data that fold comes after the training period and before the test period, and the test period plays no part in picking the epoch. A randomly shuffled validation fold leaks, because neighbouring days share regimes and overlapping labels (Lesson 7.7).

**Low signal-to-noise.** Most of a daily return's variance is unpredictable, so a flexible model finds structure in noise. For ordinary least squares with $k$ regressors, an intercept and $n$ observations of a target with no predictable component, the in-sample $R^2$ has expectation $k/(n-1)$. A network has more effective freedom than its input count suggests. Gu, Kelly and Xiu (2020) compared machine-learning methods for measuring US equity risk premiums, identified trees and neural networks as the best performers, and traced the gains to nonlinear interactions among predictors. The authors report that network performance peaks at three hidden layers and then declines, with an out-of-sample $R^2$ of 0.33% for one hidden layer (NN1) against 0.40% for three (NN3): extra depth buys little when the signal is this weak.

**Evidence.** Synthetic and theoretical: the inputs, weights and target of the worked example and of the learning-rate failure are constructed, and the backpropagation formulas and the noise-only $R^2$ expectation are exact results under the stated assumptions. Historical observations enter only through the cited study, the depth comparison of Gu, Kelly and Xiu (2020) on US equities, as the authors report it.""",
        "case": r"""Cedar Capital's equity desk runs a deliberately tiny MLP on one stock-day. The two inputs are a 20-day momentum z-score, $x_1=0.8$, and a 20-day volatility z-score, $x_2=-0.5$, both standardized with training-period statistics. The target is the next day's return in training standard deviations, $y=0.25$. The weights are $W=\begin{pmatrix}0.4&-0.6\\0.3&0.8\end{pmatrix}$, $b=(0.1,-0.2)$, $v=(0.7,-0.5)$ and $c=0.05$: nine parameters in all.

**Step 1: forward pass.** The pre-activations are $a_1=0.4(0.8)-0.6(-0.5)+0.1=0.72$ and $a_2=0.3(0.8)+0.8(-0.5)-0.2=-0.36$. The hidden activations are $h_1=\tanh 0.72=0.616909$ and $h_2=\tanh(-0.36)=-0.345214$. The prediction is $\hat y=0.7(0.616909)-0.5(-0.345214)+0.05=0.654444$, so the loss is $L=\tfrac12(0.404444)^2=0.081787$.

**Step 2: backward pass.** The output error is $\delta_{\text{out}}=0.404444$. The output-layer gradients are $\partial L/\partial v_1=0.404444\times0.616909=0.249505$, $\partial L/\partial v_2=-0.139620$ and $\partial L/\partial c=0.404444$. The hidden deltas are
$$\delta_1=0.404444\times0.7\times(1-0.616909^2)=0.404444\times0.7\times0.619423=0.175365$$
and $\delta_2=0.404444\times(-0.5)\times(1-0.345214^2)=-0.178122$. The first-layer gradients follow from $\delta_jx_k$: 0.140292 for $w_{11}$, −0.087683 for $w_{12}$, −0.142498 for $w_{21}$ and 0.089061 for $w_{22}$. The bias gradients equal the deltas, 0.175365 and −0.178122.

**Step 3: gradient check.** Perturbing $w_{11}$ by $\pm10^{-4}$ and differencing the two losses gives 0.140292, and the two differ only in the tenth decimal place. A gap of the same order as the gradient itself would point to a sign or indexing error in the backward pass.

**Step 4: one SGD step.** With learning rate 0.1, every parameter moves by −0.1 times its gradient. The loss on this example falls from 0.081787 to 0.049634, a change of −0.032153. The first-order prediction, $-\eta\lVert g\rVert^2$, is −0.036341. The gap comes from the curvature of the loss over a step of finite size.

**Step 5: the same network as a classifier.** Read $\hat y=0.654444$ as a logit for an up-day label of 1. Then $p=\sigma(0.654444)=0.658011$, the cross-entropy is $-\ln 0.658011=0.418533$, and the output error becomes $p-1=-0.341989$. Steps 2 to 4 would repeat with this error in place of 0.404444.

**Step 6: what an unscaled input does.** Suppose the volatility feature arrives as 25 percentage points instead of a z-score. Then $a_1=0.32-0.6\times25+0.1=-14.58$, and the tanh slope falls from 0.619423 to 8.67e-13, that is, 0.000000000000867. Every gradient passing through unit 1 shrinks by a factor of about a trillion, so the unit stops learning.

**Step 7: how much noise a model can fit.** Had the desk fitted OLS with 8 regressors to 251 days of a return with no predictable component, its expected in-sample $R^2$ would be 8/250 = 3.20%. If the true predictable share of daily variance is below one percent, an in-sample fit of a few percent says almost nothing on its own.""",
        "workflow": r"""**Tools.** In PyTorch, `loss.backward()` runs Step 2 for every parameter, and `torch.autograd.gradcheck` repeats Step 3 in double precision. The recipe below uses synthetic data, splits it chronologically, fits the scaler on the training rows only, trains a small MLP with decoupled weight decay (`AdamW`), and keeps the epoch with the lowest validation loss. The last 250 rows stay untouched as a test period. It runs as written with PyTorch 2.15.0 and numpy 2.5.5; printed values depend on the random number generators and the library versions:

```python
import torch
from torch import nn

torch.manual_seed(0)
n, k = 1500, 8
X = torch.randn(n, k)                          # synthetic features, rows in date order
y = 0.05 * X[:, :1] + torch.randn(n, 1)        # weak signal, heavy noise
tr, va = slice(0, 1000), slice(1000, 1250)     # train, then validation; rows 1250+ are the test
mu, sd = X[tr].mean(0), X[tr].std(0)           # scaler fitted on training rows only
Z = (X - mu) / sd

model = nn.Sequential(nn.Linear(k, 4), nn.Tanh(), nn.Linear(4, 1))
opt = torch.optim.AdamW(model.parameters(), lr=1e-2, weight_decay=1e-2)
loss_fn = nn.MSELoss()
best, best_epoch, best_state = float("inf"), -1, None
for epoch in range(200):
    model.train()
    opt.zero_grad()
    loss = loss_fn(model(Z[tr]), y[tr])
    loss.backward()
    opt.step()
    model.eval()
    with torch.no_grad():
        val = loss_fn(model(Z[va]), y[va]).item()
    if val < best:
        best, best_epoch = val, epoch
        best_state = {name: t.clone() for name, t in model.state_dict().items()}
model.load_state_dict(best_state)
print("best epoch:", best_epoch, "validation MSE:", round(best, 4))
```

`torch.optim.Adam` also accepts `weight_decay`, but there it adds an L2 term to the gradient before the adaptive scaling, while `AdamW` decays the weights directly. The same value does not give the same regularization in the two.

**Diagnostics.**
- Check gradients by finite differences on a tiny copy of the network before trusting a custom layer or loss.
- Track the share of tanh units with $|a|>3$, or of ReLU units that are zero on every row of a batch. A rising share points to a scaling or learning-rate problem.
- Plot training and validation loss by epoch. A validation minimum within the first few epochs, followed by a steady rise while training loss keeps falling, is what fitting noise looks like.
- Compare against a zero forecast, a training-mean forecast and ridge on the same split. A network that cannot beat ridge on validation has not earned its parameters.
- Rerun with several seeds. If the chosen epoch or the validation loss moves a lot between seeds, the comparison between candidate models is not resolved.

**Failure modes.**
- Fitting the scaler, or any feature transformation, on the full sample. Test-period means and volatilities then shape the training inputs.
- Choosing the stopping epoch, the width or the learning rate by looking at test-period loss. The test period then becomes another validation fold, and its score no longer estimates future error.
- Shuffling rows into training and validation folds when labels overlap in time.
- Reading a low training loss as evidence. The network in the example has nine parameters, and a single row can be fitted exactly.

**When the model fails.** Step 4 behaved because a learning rate of 0.1 kept the step where the loss is close to its linear approximation. Raise the rate to 2.0 and change nothing else. The first-order prediction becomes a fall of 0.726818, nearly nine times the current loss of 0.081787, which no step can deliver because the loss cannot go below zero. The step overshoots: the prediction swings from 0.654444 past the target of 0.25 to −0.8144, and the loss rises to 0.566481. Two more steps at the same rate give 0.662137 and then 3.873412, while the gradient norm grows from 0.6028 to 6.1969, so training is diverging. At a rate of 0.5 the same first step lowers the loss to 0.000480. Step 4's own comparison catches the problem at the first step: the first-order rule predicts a fall and the loss rises instead, so the step has left the region where the approximation holds. In a full training run the same failure shows as a rising training loss and gradient norms that grow by orders of magnitude, and the fix is a smaller rate, checked the same way.

**What to report.** The split dates, the scaler's fitted statistics, the architecture and parameter count, the optimizer and its settings, the seeds, the stopping rule with the chosen epoch, and validation loss beside the baselines. Report the test score once, after every choice is frozen.""",
        "formula": '\\delta_{\\text{out}}=\\hat y-y,\\qquad \\frac{\\partial L}{\\partial v_j}=\\delta_{\\text{out}}h_j,\\qquad \\delta_j=\\delta_{\\text{out}}\\,v_j\\,(1-h_j^2),\\qquad \\frac{\\partial L}{\\partial W_{jk}}=\\delta_j\\,x_k',
        "language": 'python',
        "code": r"""from math import exp, log

def tanh(a):
    e2 = exp(2 * a)
    return (e2 - 1) / (e2 + 1)

# Cedar's toy MLP: 2 inputs, 2 tanh hidden units, 1 linear output.
# Inputs are z-scores whose means and standard deviations were fitted on training days only.
x1 = 0.8      # 20-day momentum, z-score
x2 = -0.5     # 20-day volatility, z-score
y = 0.25      # next-day return, in training standard deviations
w11 = 0.4
w12 = -0.6
w21 = 0.3
w22 = 0.8
b1 = 0.1
b2 = -0.2
v1 = 0.7
v2 = -0.5
c = 0.05

def loss_at(p11, p12, p21, p22, q1, q2, r1, r2, r0):
    g1 = tanh(p11 * x1 + p12 * x2 + q1)
    g2 = tanh(p21 * x1 + p22 * x2 + q2)
    out = r1 * g1 + r2 * g2 + r0
    return 0.5 * (out - y) ** 2

# Forward pass.
a1 = w11 * x1 + w12 * x2 + b1
a2 = w21 * x1 + w22 * x2 + b2
h1 = tanh(a1)
h2 = tanh(a2)
yhat = v1 * h1 + v2 * h2 + c
loss = 0.5 * (yhat - y) ** 2
print("Pre-activation 1:", f"{a1:.4f}")
print("Pre-activation 2:", f"{a2:.4f}")
print("Hidden activation 1:", f"{h1:.6f}")
print("Hidden activation 2:", f"{h2:.6f}")
print("Prediction:", f"{yhat:.6f}")
print("Loss:", f"{loss:.6f}")

# Backward pass: the chain rule from the output back to the first layer.
d_out = yhat - y
gv1 = d_out * h1
gv2 = d_out * h2
gc = d_out
d1 = d_out * v1 * (1 - h1 * h1)
d2 = d_out * v2 * (1 - h2 * h2)
gw11 = d1 * x1
gw12 = d1 * x2
gw21 = d2 * x1
gw22 = d2 * x2
gb1 = d1
gb2 = d2
print("Output error:", f"{d_out:.6f}")
print("Gradient v1:", f"{gv1:.6f}")
print("Gradient v2:", f"{gv2:.6f}")
print("Gradient output bias:", f"{gc:.6f}")
print("Hidden delta 1:", f"{d1:.6f}")
print("Hidden delta 2:", f"{d2:.6f}")
print("Gradient w11:", f"{gw11:.6f}")
print("Gradient w12:", f"{gw12:.6f}")
print("Gradient w21:", f"{gw21:.6f}")
print("Gradient w22:", f"{gw22:.6f}")
print("Gradient b1:", f"{gb1:.6f}")
print("Gradient b2:", f"{gb2:.6f}")

# Finite-difference check of one gradient (central difference).
eps = 0.0001
fd = (loss_at(w11 + eps, w12, w21, w22, b1, b2, v1, v2, c) - loss_at(w11 - eps, w12, w21, w22, b1, b2, v1, v2, c)) / (2 * eps)
print("Finite-difference gradient w11:", f"{fd:.6f}")
print("Backprop minus finite difference:", f"{abs(gw11 - fd):.1e}")

# One SGD step with learning rate 0.1, then the new loss on the same example.
lr = 0.1
new_loss = loss_at(w11 - lr * gw11, w12 - lr * gw12, w21 - lr * gw21, w22 - lr * gw22,
                   b1 - lr * gb1, b2 - lr * gb2, v1 - lr * gv1, v2 - lr * gv2, c - lr * gc)
gsq = gw11 * gw11 + gw12 * gw12 + gw21 * gw21 + gw22 * gw22 + gb1 * gb1 + gb2 * gb2 + gv1 * gv1 + gv2 * gv2 + gc * gc
print("Loss after one SGD step:", f"{new_loss:.6f}")
print("First-order predicted loss change:", f"{-lr * gsq:.6f}")
print("Actual loss change:", f"{new_loss - loss:.6f}")

# The same output read as a logit for an up/down label of 1, with cross-entropy loss.
p_up = 1 / (1 + exp(-yhat))
print("Probability of an up day:", f"{p_up:.6f}")
print("Cross-entropy loss:", f"{-log(p_up):.6f}")
print("Cross-entropy output error:", f"{p_up - 1:.6f}")

# Saturation: feed volatility unscaled (25 percentage points instead of a z-score).
a1_raw = w11 * x1 + w12 * 25 + b1
h1_raw = tanh(a1_raw)
print("Unscaled pre-activation 1:", f"{a1_raw:.4f}")
print("Tanh slope, scaled input:", f"{1 - h1 * h1:.6f}")
print("Tanh slope, unscaled input:", f"{1 - h1_raw * h1_raw:.2e}")

# Fitting noise: expected in-sample R-squared of OLS with k regressors and no true signal.
k = 8
n = 251
print("Parameters in this MLP:", 2 * 2 + 2 + 2 + 1)
print("Noise-only expected in-sample R-squared percent:", f"{k / (n - 1) * 100:.2f}")

# When the model fails: the same first step with learning rate 2.0, then two more.
from math import sqrt

def loss_grad(p):
    # p lists w11, w12, w21, w22, b1, b2, v1, v2, c; returns the loss and its nine gradients.
    q1 = tanh(p[0] * x1 + p[1] * x2 + p[4])
    q2 = tanh(p[2] * x1 + p[3] * x2 + p[5])
    e = p[6] * q1 + p[7] * q2 + p[8] - y
    e1 = e * p[6] * (1 - q1 * q1)
    e2 = e * p[7] * (1 - q2 * q2)
    return [0.5 * e * e, e1 * x1, e1 * x2, e2 * x1, e2 * x2, e1, e2, e * q1, e * q2, e]

def step(p, rate):
    g = loss_grad(p)
    return [p[0] - rate * g[1], p[1] - rate * g[2], p[2] - rate * g[3], p[3] - rate * g[4], p[4] - rate * g[5],
            p[5] - rate * g[6], p[6] - rate * g[7], p[7] - rate * g[8], p[8] - rate * g[9]]

def grad_norm(p):
    g = loss_grad(p)
    s = 0.0
    for j in range(1, 10):
        s += g[j] * g[j]
    return sqrt(s)

p0 = [w11, w12, w21, w22, b1, b2, v1, v2, c]
p1 = step(p0, 2.0)
p2 = step(p1, 2.0)
p3 = step(p2, 2.0)
print("First-order predicted change at learning rate 2.0:", f"{-2.0 * gsq:.6f}")
print("Prediction after one step at learning rate 2.0:", f"{loss_grad(p1)[9] + y:.4f}")
print("Loss after one step at learning rate 2.0:", f"{loss_grad(p1)[0]:.6f}")
print("Loss after two steps at learning rate 2.0:", f"{loss_grad(p2)[0]:.6f}")
print("Loss after three steps at learning rate 2.0:", f"{loss_grad(p3)[0]:.6f}")
print("Gradient norm at the start:", f"{grad_norm(p0):.4f}")
print("Gradient norm after three steps at learning rate 2.0:", f"{grad_norm(p3):.4f}")
print("Loss after one step at learning rate 0.5:", f"{loss_grad(step(p0, 0.5))[0]:.6f}")""",
        "expected": None,
        "task": "Keep Cedar's weights from the example (W rows 0.4, −0.6 and 0.3, 0.8; b = (0.1, −0.2); v = (0.7, −0.5); c = 0.05) and take a new stock-day: momentum z-score x1 = −0.3, volatility z-score x2 = 1.2 and target y = −0.4. Compute the forward pass, the squared loss, the output error, all nine gradients, a central finite-difference check of the gradient for w22 with ε = 0.0001, and the loss after one SGD step with learning rate 0.05. Then explain why the gradient for w12 is four times the size of the gradient for w11, and what would change if the volatility z-score had been computed with full-sample instead of training-period statistics.",
        "solution": "Pre-activations: a1 = 0.4(−0.3) − 0.6(1.2) + 0.1 = −0.74 and a2 = 0.3(−0.3) + 0.8(1.2) − 0.2 = 0.67, so h1 = tanh(−0.74) = −0.629145 and h2 = tanh(0.67) = 0.584980. The prediction is 0.7(−0.629145) − 0.5(0.584980) + 0.05 = −0.682892, the loss is ½(−0.282892)² = 0.040014 and the output error is −0.282892. Output-layer gradients: v1 0.177980, v2 −0.165486, c −0.282892. Hidden deltas: δ1 = −0.282892 × 0.7 × (1 − 0.629145²) = −0.119641 and δ2 = −0.282892 × (−0.5) × (1 − 0.584980²) = 0.093043. First-layer gradients δj·xk: w11 0.035892, w12 −0.143570, w21 −0.027913, w22 0.111651; bias gradients −0.119641 and 0.093043. The central difference for w22 gives 0.111651, matching backpropagation. After one step with learning rate 0.05 the loss is 0.030776, a fall of 0.009238 against a first-order prediction of 0.009860. The w12 gradient is δ1 × 1.2 and the w11 gradient is δ1 × (−0.3): both share the hidden delta, so their ratio is the ratio of the inputs, 1.2/0.3 = 4, and the sign flips because x1 is negative. Input scale sets gradient scale, which is why features are standardized. With full-sample statistics, the volatility z-score would use the test period's mean and standard deviation; the arithmetic of backpropagation would be unchanged, but every training input would carry test-period information, so the validation and test losses would no longer measure performance on unseen data.",
        "questions": [
            ("In a tanh hidden unit, the pre-activation is a = 1.0, the unit's output weight is v = 0.6 and the output error is 0.5. What is the hidden delta passed back to the unit's input weights?", '0.126', '0.300', '0.059', "The hidden delta is δ = 0.5 × 0.6 × (1 − tanh²(1.0)) = 0.5 × 0.6 × (1 − 0.761594²) = 0.5 × 0.6 × 0.419974 = 0.126. The figure 0.300 = 0.5 × 0.6 leaves out the activation's slope. The figure 0.059 = 0.5 × 0.6 × σ(1)(1 − σ(1)) = 0.5 × 0.6 × 0.196612 uses the sigmoid's slope for a tanh unit."),
            ('A desk trains an MLP on 2015–2020 daily data, holds out 2021 as validation and 2022 as the test period. Which way of choosing the early-stopping epoch keeps the 2022 test score an honest estimate?', 'Lowest 2021 validation loss, fixed before 2022 is scored', 'Lowest loss on a random 20% of days drawn from 2015–2022', 'Lowest average of the 2021 and 2022 losses taken together', 'The stopping epoch is a fitted choice, so it may use only data before the test period, and the validation fold should follow the training period in time. A random 20% of days from 2015–2022 includes 2022 days and neighbours of training days, so the test year shapes the choice. Averaging the 2021 and 2022 losses uses the test year directly. In both cases the 2022 score becomes another validation result.'),
            ('An analyst fits OLS with 12 regressors and an intercept to 241 daily observations of a return that has no predictable component. What in-sample R² should the analyst expect from noise alone?', '5.0%', '5.4%', '0.0%', 'With k regressors, an intercept and n observations of pure noise, the in-sample R² has expectation k/(n − 1) = 12/240 = 5.0%. The figure 5.4% = 13/240 counts the intercept as a regressor. The figure 0.0% assumes that a fit without true signal finds nothing, but least squares always fits part of the noise in sample.'),
            ('To check a backpropagation gradient of 0.20, an engineer evaluates the loss at w + 0.001 and w − 0.001 and gets 0.08240 and 0.08200. What does the central difference give, and what does it say about the backpropagation code?', '0.20, so the gradient checks out', '0.40, so the gradient is too small by half', '0.0004, so the gradient is far too large', 'The central difference is (0.08240 − 0.08200)/(2 × 0.001) = 0.0004/0.002 = 0.20, which matches. The figure 0.40 divides by 0.001 instead of 2 × 0.001. The figure 0.0004 is the raw change in loss, not divided by the step at all.'),
        ],
        "references": [
            ('Rumelhart, Hinton & Williams 1986 · Learning representations by back-propagating errors', 'https://doi.org/10.1038/323533a0'),
            ('Gu, Kelly & Xiu 2020 · Empirical Asset Pricing via Machine Learning', 'https://doi.org/10.1093/rfs/hhaa009'),
            ('Goodfellow, Bengio & Courville 2016 · Deep Learning', 'https://www.deeplearningbook.org/'),
        ],
        "terms": [
            ('Backpropagation', "Computing every gradient of a network's loss in one backward pass by applying the chain rule from the output layer back to the inputs."),
            ('Saturation', "The state of a bounded activation such as tanh when its input is far from zero: its slope is close to zero, so almost no gradient reaches the unit's weights."),
            ('Early stopping', 'Keeping the parameters from the training epoch with the lowest loss on a validation fold that comes after the training data in time and before the test data.'),
        ],
    },
    {
        "id": '32.2',
        "part": 1,
        "title": 'Recurrent networks: vanishing gradients, LSTM and GRU cells',
        "objective": 'Run one-unit LSTM and GRU cells through a short return sequence by hand, compare how fast gradients fade along a plain recurrent path and an LSTM cell path, and set up sequence windows, state handling and scaling without leaking future data.',
        "principle": r"""Lesson 32.1 backpropagated through a network with no memory. A recurrent network reuses the same weights at every time step and carries a hidden state forward, so one sequence of daily returns becomes one deep computation. Lesson 7.12 required that a sequence window's last input precede the decision cutoff; this lesson adds what happens inside the window.

**A plain recurrent network.** With input $x_t$ and hidden state $h_t$,
$$h_t=\tanh(Wx_t+Uh_{t-1}+b).$$
Backpropagation through time (BPTT) unrolls the loop and applies the chain rule across steps. For one unit, the sensitivity of a late state to an early one is a product of per-step factors,
$$\frac{\partial h_T}{\partial h_t}=\prod_{s=t+1}^{T}u\,(1-h_s^2).$$
When the factors sit below one in absolute value, the product shrinks geometrically and early inputs receive almost no gradient: the **vanishing gradient**. When they exceed one, the product **explodes**, and gradient clipping becomes necessary. In matrix form the factors are Jacobians, and their norms play the same role. Hochreiter and Schmidhuber (1997) described this decaying error backflow as the reason recurrent networks struggled to learn long time lags.

**The LSTM cell.** Hochreiter and Schmidhuber's long short-term memory adds a cell state $c_t$ that is updated additively, with multiplicative gates that open and close access to it. The form used in today's libraries, for one unit, is
$$f_t=\sigma(w_fx_t+u_fh_{t-1}+b_f),\quad i_t=\sigma(\cdot),\quad o_t=\sigma(\cdot),\quad g_t=\tanh(w_gx_t+u_gh_{t-1}+b_g),$$
$$c_t=f_t\,c_{t-1}+i_t\,g_t,\qquad h_t=o_t\tanh(c_t),$$
where $i_t$ and $o_t$ have their own weights. The input gate $i_t$ admits the candidate $g_t$, the output gate $o_t$ exposes the cell, and the forget gate $f_t$ decides how much of the old cell to keep. The 1997 paper used input and output gates around a cell with a fixed self-connection, its "constant error carousel"; the forget gate was added by Gers, Schmidhuber and Cummins (2000). Along the cell path, $\partial c_t/\partial c_{t-1}=f_t$ when the gates are held fixed. So the gradient carried by the cell shrinks only as fast as the forget gates close, and a network that learns $f_t$ near one can carry information across many steps. A positive forget-gate bias makes that the starting point. This direct path is not the full derivative, because the gates also depend on $h_{t-1}$, but it is the route that lets long-range gradients survive.

**The GRU.** Cho et al. (2014) proposed a lighter gated unit with a reset gate $r_t$ and an update gate $z_t$. In PyTorch's convention,
$$n_t=\tanh\big(w_nx_t+r_t(u_nh_{t-1}+b_{hn})+b_n\big),\qquad h_t=(1-z_t)\,n_t+z_t\,h_{t-1}.$$
An update gate near one keeps the old state, and a reset gate near zero forms the candidate as if there were no history. Cho et al. apply the reset gate to $h_{t-1}$ before the recurrent weights, while PyTorch applies it after them and includes a recurrent bias; for one unit without that bias the two coincide. A GRU has three weight blocks to the LSTM's four, so at a given width it has fewer parameters and costs less per step.

**Training on long series.**
- **Truncated BPTT** backpropagates through at most $k$ steps. It bounds memory and cost, and it also caps the lag over which a dependence can be learned directly.
- **Stateless** training resets the state to zero at the start of each window. At prediction time the network then needs the same window length of history as warm-up.
- **Stateful** training carries the state from one chunk of a series to the next, cutting the gradient at chunk boundaries. Chunks must then be fed in time order, both in training and in production.

**Where leakage enters.** A window that ends at day $t$ may use inputs up to $t$ only, and its target lies after $t$. Windows whose targets cross the boundary into validation or test must be purged, as in Lessons 7.7 and 5.41. Scaling is fitted on the training period alone. Fitting it on the full sample does more than shift the test inputs: every training input is divided by a volatility that includes the test period.

**Evidence.** Synthetic and theoretical: the returns and weights in this lesson are constructed, and the gate values and gradient products follow from them exactly through the cell equations and the chain rule. The only market evidence is historical, the study summarized in the next paragraph.

**Evidence.** Fischer and Krauss (2018) applied LSTMs to predict out-of-sample directional movements of S&P 500 constituents from 1992 to 2015. The authors report that the LSTMs outperformed a random forest, a deep feed-forward net and logistic regression, that the outperformance against the market was clear from 1992 to 2009, and that from 2010 the excess returns appear to have been arbitraged away, with profitability around zero after transaction costs.""",
        "case": r"""Cedar's research desk feeds four synthetic daily returns of its first asset, already scaled with training-period statistics, $x=(0.5,\,-1.0,\,1.5,\,0.2)$, through one-unit cells with fixed weights. The LSTM uses $(w,u,b)=(0.5,0.2,3.0)$ for the forget gate, $(0.8,-0.3,0)$ for the input gate, $(1.0,0.4,0)$ for the candidate and $(0.6,0.1,0.2)$ for the output gate. Both states start at zero.

**Step 1: the LSTM, step by step.** At $t=1$, $f_1=\sigma(0.5\times0.5+3.0)=0.9627$, $i_1=\sigma(0.4)=0.5987$, $g_1=\tanh(0.5)=0.4621$ and $o_1=\sigma(0.5)=0.6225$. The cell becomes $c_1=0.9627\times0+0.5987\times0.4621=0.2767$, and $h_1=0.6225\tanh(0.2767)=0.1679$. Continuing:
- $t=2$: gates $f,i,g,o$ = 0.9265, 0.2994, −0.7319, 0.4054; cell 0.0372 and hidden 0.0151. The negative return's candidate nearly cancels the stored cell.
- $t=3$: 0.9771, 0.7677, 0.9062, 0.7505; cell 0.7321 and hidden 0.4686.
- $t=4$: 0.9606, 0.5049, 0.3692, 0.5907; cell 0.889621 and hidden 0.420110.

**Step 2: the GRU on the same sequence.** With $(w,u,b)$ of $(0.7,0.3,0)$ for the reset gate, $(-0.4,0.5,0.5)$ for the update gate and $(0.9,0.6,0)$ for the candidate:
- $t=1$: $r=0.5866$, $z=0.5744$, candidate $n=\tanh(0.45)=0.4219$, so $h_1=(1-0.5744)\times0.4219=0.1795$.
- $t=2$: $r=0.3439$, $z=0.7290$, $n=-0.6978$, $h_2=-0.0582$. The high update gate keeps most of $h_1$.
- $t=3$: $r=0.7374$, $z=0.4678$, $n=0.8678$, $h_3=0.4347$.
- $t=4$: $r=0.5672$, $z=0.6542$, $n=0.3167$, final $h_4=0.393859$.

**Step 3: how much gradient survives.** A plain recurrent unit with $w=1.0$ and $u=0.9$ on the same inputs gives $\partial h_4/\partial h_1=0.104203$, a geometric-mean factor of 0.4706 per step. The LSTM's direct cell path gives $\partial c_4/\partial c_1=f_2f_3f_4=0.869569$, or 0.9545 per step. Extended to 60 steps at those rates, the plain unit passes back 2.28e-20 of the gradient and the LSTM cell path 0.0611. Rerun with a forget bias of 1.0 instead of 3.0, the same sequence gives $\partial c_4/\partial c_1=0.411184$, 0.7436 per step and 1.91e-8 over 60 steps: a cell whose gates do not stay open also loses long lags, though far more slowly than the plain unit (0.7436 against 0.4706 per step).

**Step 4: what the parameter count buys.** PyTorch gives each gate block an input matrix, a recurrent matrix and two bias vectors, so a block has $mp+m^2+2m$ parameters. With $p=3$ input series and $m=8$ hidden units that is 104 per block: 416 for the LSTM's four blocks and 312 for the GRU's three.

**Step 5: a scaling leak.** Twelve synthetic daily returns, in percent, split into 8 training days (0.4, −0.3, 0.6, −0.2, 0.1, 0.5, −0.4, 0.3) and 4 turbulent test days (−2.1, 1.8, −2.5, 2.2). The training mean and population standard deviation are 0.1250 and 0.3597. On the full sample they are 0.0333 and 1.2873. The first test day, −2.1%, scales to −6.1859 with the training scaler and to −1.6572 with the full-sample one. The training inputs move too: day 3 (0.6%) is 1.3206 with the training scaler and 0.4402 with the full-sample scaler. Every training window is compressed by the test period's volatility, so the network is fitted on inputs that already know a turbulent period is coming.""",
        "workflow": r"""**Tools.** `torch.nn.LSTM` and `torch.nn.GRU` implement the cells of Steps 1 and 2 for whole layers. The recipe below builds 20-day windows from synthetic returns of three assets, fits the scaler on the training rows only, keeps every training target inside the training period, trains a stateless LSTM with gradient clipping, and prints the result. It runs as written with PyTorch 2.15.0 and numpy 2.5.5; printed values depend on the random number generators and the library versions:

```python
import torch
from torch import nn

torch.manual_seed(0)
T, n_assets, L, split = 1200, 3, 20, 900
r = 0.01 * torch.randn(T, n_assets)            # synthetic daily returns of three assets
mu, sd = r[:split].mean(0), r[:split].std(0)   # scaler fitted on training rows only
z = (r - mu) / sd
ends = range(L - 1, split - 1)                 # window ends t; target day t + 1 < split
X = torch.stack([z[t - L + 1:t + 1] for t in ends])     # (N, L, 3)
y = z[[t + 1 for t in ends], :1]                         # next-day return of asset 0

class Net(nn.Module):
    def __init__(self):
        super().__init__()
        self.lstm = nn.LSTM(input_size=n_assets, hidden_size=8, batch_first=True)
        self.head = nn.Linear(8, 1)

    def forward(self, x):
        out, (h, c) = self.lstm(x)             # stateless: h and c start at zero per window
        return self.head(out[:, -1])

net = Net()
opt = torch.optim.Adam(net.parameters(), lr=1e-3)
for step in range(50):
    opt.zero_grad()
    loss = nn.functional.mse_loss(net(X), y)
    loss.backward()
    norm = nn.utils.clip_grad_norm_(net.parameters(), max_norm=1.0)
    opt.step()
print("windows:", tuple(X.shape), "train MSE:", round(loss.item(), 4), "grad norm:", round(norm.item(), 4))
```

For stateful training, pass the previous chunk's `(h, c)` into the next call and cut the graph with `h, c = h.detach(), c.detach()`, which is truncated BPTT. Swapping in `nn.GRU` changes the state to a single tensor.

**Diagnostics.**
- Log the gradient norm that `clip_grad_norm_` returns. Frequent clipping, or a norm that becomes NaN, means exploding gradients; a norm that falls toward zero while the loss stalls suggests vanishing ones.
- Start the network from two different initial states and compare the predictions after the warm-up window. If they still differ, the warm-up is too short for stateless use.
- Perturb an input after day $t$ and confirm that no prediction made at or before $t$ changes.
- Compare against an autoregressive linear model and an MLP on the same flattened window. If the recurrent model does not beat both on validation, its memory is not adding information.
- Inspect the forget and update gates on validation data. Gates that sit near zero mean the cell is not carrying information across days.

**Failure modes.**
- Fitting the scaler on the full sample, which rescales every training window with test-period volatility (Step 5).
- Windows whose target crosses into the validation or test period, or validation windows drawn at random from the whole history.
- Stateful training with shuffled batches, which carries state between unrelated windows.
- Deploying a stateless model with less history than it was trained on, so that the first predictions depend on the zero initial state.

**When the model fails.** Step 3's per-step factor of 0.9545 is a property of the inputs as much as of the cell. Feed the same LSTM, forget bias 3.0, the four turbulent test days of Step 5, scaled with the training scaler as they must be: z-scores of −6.1859, 4.6568, −7.2980 and 5.7689. The forget gates on steps 2 to 4 become 0.9952, 0.3760 and 0.9972, so the day at −7.2980 keeps only 0.3760 of the cell. The cell-path product falls to 0.373170 and the per-step factor to 0.7199, against 0.869569 and 0.9545 on the calm sequence, and over 60 steps the cell passes back 2.74e-9 of the gradient instead of 0.0611. The candidate is saturated on all four days, with a magnitude of at least 0.9998. These inputs lie 4.7 to 7.3 training standard deviations from the mean, outside the range a trained network is fitted on, and the long memory measured on calm validation data is gone in this regime. Two diagnostics catch it: the share of inputs with $\lvert z\rvert>4$ against its share in training, and the forget gates on recent data beside those on validation data.

**What to report.** The window length, the target horizon, the split dates with the purge rule, the scaler's statistics, stateless or stateful training with the truncation length, the clipping threshold, the gradient-norm history, the seeds, and validation loss beside the linear and MLP baselines.""",
        "formula": 'c_t=f_t\\,c_{t-1}+i_t\\,g_t,\\qquad h_t=o_t\\tanh(c_t),\\qquad h^{\\text{GRU}}_t=(1-z_t)\\,n_t+z_t\\,h_{t-1},\\qquad \\frac{\\partial h_T}{\\partial h_t}\\Big|_{\\text{RNN}}=\\prod_{s=t+1}^{T}u\\,(1-h_s^2)',
        "language": 'python',
        "code": r"""from math import exp, log, sqrt

def sig(a):
    return 1 / (1 + exp(-a))

def tanh(a):
    e2 = exp(2 * a)
    return (e2 - 1) / (e2 + 1)

# Four synthetic daily returns of Cedar's first asset, already scaled with training-period statistics.
xs = [0.5, -1.0, 1.5, 0.2]

# One-unit LSTM: input weight w, recurrent weight u and bias b for each gate.
wf = 0.5
uf = 0.2
wi = 0.8
ui = -0.3
bi = 0.0
wg = 1.0
ug = 0.4
bg = 0.0
wo = 0.6
uo = 0.1
bo = 0.2

def run_lstm(bf, show):
    h = 0.0
    c = 0.0
    fprod = 1.0
    for t in range(4):
        x = xs[t]
        f = sig(wf * x + uf * h + bf)
        i = sig(wi * x + ui * h + bi)
        g = tanh(wg * x + ug * h + bg)
        o = sig(wo * x + uo * h + bo)
        c = f * c + i * g
        h = o * tanh(c)
        if t > 0:
            fprod = fprod * f
        if show:
            print(f"LSTM step {t + 1} gates f i g o:", f"{f:.4f}", f"{i:.4f}", f"{g:.4f}", f"{o:.4f}")
            print(f"LSTM step {t + 1} cell and hidden:", f"{c:.4f}", f"{h:.4f}")
    return [h, c, fprod]

res = run_lstm(3.0, True)
h = res[0]
c = res[1]
fprod = res[2]
print("LSTM final hidden state:", f"{h:.6f}")
print("LSTM final cell state:", f"{c:.6f}")

# One-unit GRU in PyTorch's convention: h = (1 - z) n + z h_prev.
wr = 0.7
ur = 0.3
br = 0.0
wz = -0.4
uz = 0.5
bz = 0.5
wn = 0.9
un = 0.6
bn = 0.0
hg = 0.0
for t in range(4):
    x = xs[t]
    r = sig(wr * x + ur * hg + br)
    z = sig(wz * x + uz * hg + bz)
    cand = tanh(wn * x + r * (un * hg) + bn)
    hg = (1 - z) * cand + z * hg
    print(f"GRU step {t + 1} gates r z and candidate:", f"{r:.4f}", f"{z:.4f}", f"{cand:.4f}")
    print(f"GRU step {t + 1} hidden:", f"{hg:.4f}")
print("GRU final hidden state:", f"{hg:.6f}")

# Gradient attenuation from step 4 back to step 1.
w = 1.0
u = 0.9
hr = 0.0
rprod = 1.0
for t in range(4):
    hr = tanh(w * xs[t] + u * hr)
    if t > 0:
        rprod = rprod * u * (1 - hr * hr)
print("Plain RNN dh4/dh1:", f"{rprod:.6f}")
print("LSTM direct cell path dc4/dc1:", f"{fprod:.6f}")
grnn = exp(log(abs(rprod)) / 3)
glstm = exp(log(fprod) / 3)
print("Plain RNN factor per step:", f"{grnn:.4f}")
print("LSTM forget factor per step:", f"{glstm:.4f}")
print("Plain RNN factor over 60 steps:", f"{exp(60 * log(grnn)):.2e}")
print("LSTM forget factor over 60 steps:", f"{exp(60 * log(glstm)):.4f}")
low = run_lstm(1.0, False)
glow = exp(log(low[2]) / 3)
print("Forget bias 1.0, dc4/dc1:", f"{low[2]:.6f}")
print("Forget bias 1.0, factor per step:", f"{glow:.4f}")
print("Forget bias 1.0, factor over 60 steps:", f"{exp(60 * log(glow)):.2e}")

# Parameter counts of one PyTorch layer with 3 inputs and 8 hidden units (two bias vectors per gate).
p_in = 3
m = 8
print("LSTM layer parameters:", 4 * (m * p_in + m * m + 2 * m))
print("GRU layer parameters:", 3 * (m * p_in + m * m + 2 * m))

# Scaling leak: training days are the first 8 of 12 synthetic returns (percent).
rets = [0.4, -0.3, 0.6, -0.2, 0.1, 0.5, -0.4, 0.3, -2.1, 1.8, -2.5, 2.2]
mtr = sum(rets[0:8]) / 8
mfull = sum(rets) / 12
vtr = 0.0
for t in range(8):
    vtr += (rets[t] - mtr) ** 2
vfull = 0.0
for t in range(12):
    vfull += (rets[t] - mfull) ** 2
sdtr = sqrt(vtr / 8)
sdfull = sqrt(vfull / 12)
print("Training mean and sd:", f"{mtr:.4f}", f"{sdtr:.4f}")
print("Full-sample mean and sd:", f"{mfull:.4f}", f"{sdfull:.4f}")
print("Day 9 z-score, training scaler:", f"{(rets[8] - mtr) / sdtr:.4f}")
print("Day 9 z-score, full-sample scaler:", f"{(rets[8] - mfull) / sdfull:.4f}")
print("Day 3 z-score, training scaler:", f"{(rets[2] - mtr) / sdtr:.4f}")
print("Day 3 z-score, full-sample scaler:", f"{(rets[2] - mfull) / sdfull:.4f}")

# When the model fails: the four turbulent test days, scaled with the training scaler, through the same LSTM.
def lstm_gates(seq, bf):
    # Forget gates on steps 2-4 and the smallest candidate magnitude.
    h = 0.0
    c = 0.0
    f2 = 0.0
    f3 = 0.0
    f4 = 0.0
    gmin = 1.0
    for t in range(4):
        x = seq[t]
        f = sig(wf * x + uf * h + bf)
        i = sig(wi * x + ui * h + bi)
        g = tanh(wg * x + ug * h + bg)
        o = sig(wo * x + uo * h + bo)
        c = f * c + i * g
        h = o * tanh(c)
        gmin = min(gmin, abs(g))
        if t == 1:
            f2 = f
        if t == 2:
            f3 = f
        if t == 3:
            f4 = f
    return [f2, f3, f4, gmin]

zturb = [(rets[8] - mtr) / sdtr, (rets[9] - mtr) / sdtr, (rets[10] - mtr) / sdtr, (rets[11] - mtr) / sdtr]
tg = lstm_gates(zturb, 3.0)
tprod = tg[0] * tg[1] * tg[2]
tstep = exp(log(tprod) / 3)
print("Turbulent z-score, day 10:", f"{zturb[1]:.4f}")
print("Turbulent z-score, day 11:", f"{zturb[2]:.4f}")
print("Turbulent z-score, day 12:", f"{zturb[3]:.4f}")
print("Turbulent forget gate f2:", f"{tg[0]:.4f}")
print("Turbulent forget gate f3:", f"{tg[1]:.4f}")
print("Turbulent forget gate f4:", f"{tg[2]:.4f}")
print("Turbulent cell path dc4/dc1:", f"{tprod:.6f}")
print("Turbulent forget factor per step:", f"{tstep:.4f}")
print("Turbulent forget factor over 60 steps:", f"{exp(60 * log(tstep)):.2e}")
print("Turbulent smallest candidate magnitude:", f"{tg[3]:.4f}")""",
        "expected": None,
        "task": "Keep every weight from the example and feed the new synthetic sequence x = (−0.8, 0.3, 1.2, −0.5). Compute the LSTM's gates, cell and hidden state at each step, the GRU's final hidden state, the plain recurrent product ∂h4/∂h1 (w = 1.0, u = 0.9), the LSTM forget-gate product f2·f3·f4, and both per-step factors extended to 60 steps. Then lower the LSTM forget bias from 3.0 to 1.0 and recompute the forget-gate product and its 60-step extension. Explain what the comparison says about which lags each cell can learn, and why the forget bias is an initialization choice rather than a fixed property of the LSTM.",
        "solution": "LSTM with forget bias 3.0: step 1 gates f, i, g, o = 0.9309, 0.3452, −0.6640, 0.4305, cell −0.2293, hidden −0.0970; step 2: 0.9581, 0.5669, 0.2554, 0.5915, cell −0.0749, hidden −0.0442; step 3: 0.9732, 0.7258, 0.8282, 0.7141, cell 0.5282, hidden 0.3457; step 4: 0.9437, 0.3767, −0.3467, 0.4836, final cell 0.367861 and final hidden 0.170302. The GRU's final hidden state is 0.174490. The plain recurrent product is ∂h4/∂h1 = 0.299158, or 0.6688 per step, which extends to 3.30e-11 over 60 steps. The LSTM forget-gate product is 0.9581 × 0.9732 × 0.9437 = 0.879939, or 0.9583 per step, which extends to 0.0775 over 60 steps. With a forget bias of 1.0 the gates fall to about 0.76: the product is 0.437009, 0.7589 per step, and 0.437009^20 = 6.45e-8 over 60 steps (the 60 steps are 20 repetitions of the three-step product). That cell also loses long lags, though far more slowly than the plain unit's 3.30e-11. The plain unit's gradient fades at a rate set by u times the tanh slope, which it cannot raise without risking explosion; the LSTM's cell path fades only as fast as the forget gates close, and the network can learn gates near one. The forget bias sets where training starts: a large positive bias starts the cell remembering, but training can still move the gates, and the gates depend on the inputs, so the per-step factor changes from day to day.",
        "questions": [
            ('An LSTM unit has forget gate 0.8, previous cell state 1.5, input gate 0.4, candidate −0.5 and output gate 0.6. What is its new hidden state?', '0.457', '0.600', '0.543', 'The new cell is c = 0.8 × 1.5 + 0.4 × (−0.5) = 1.2 − 0.2 = 1.0, and the hidden state is o·tanh(c) = 0.6 × tanh(1.0) = 0.6 × 0.7616 = 0.457. The figure 0.600 = 0.6 × 1.0 leaves out the tanh on the cell. The figure 0.543 = 0.6 × tanh(1.5) uses the previous cell state instead of the updated one.'),
            ('A plain recurrent unit has recurrent weight u = 0.9, and the tanh slope averages 0.5 along a sequence. Roughly what fraction of a gradient survives 10 steps back?', '0.00034', '0.349', '0.00098', "Each step multiplies the gradient by u times the tanh slope, 0.9 × 0.5 = 0.45, so 10 steps give 0.45^10 = 0.00034. The figure 0.349 = 0.9^10 ignores the activation's slope. The figure 0.00098 = 0.5^10 ignores the recurrent weight."),
            ("In PyTorch's GRU the new state is h_t = (1 − z_t)·n_t + z_t·h_{t−1}, where n_t is the candidate. A unit has update gate z_t = 0.9 on some day. What does that mean for the unit's state?", 'It keeps 90% of its old state and takes 10% from the candidate', 'It takes 90% of the candidate and keeps 10% of its old state', 'It drops 90% of its old state before forming the candidate', "With z_t = 0.9 the update is 0.1·n_t + 0.9·h_{t−1}, so the old state dominates and the unit barely moves. Reading z as the weight on the candidate reverses the convention. Removing old state before the candidate is formed is the reset gate's role, not the update gate's."),
            ('An analyst standardizes a three-asset return panel for 2010–2024 with its full-sample mean and standard deviation, then trains an LSTM on 2010–2019 and tests it on 2020–2024. What fixes the evaluation?', 'Refit the scaler on 2010–2019 and apply it unchanged to 2020–2024', 'Keep the scaler: standardization uses no target, so it cannot leak', 'Scale 2020–2024 with its own mean and standard deviation instead', 'The scaler is a fitted transformation, so it must be learned from training data and then applied unchanged. A full-sample standard deviation includes test-period volatility and compresses every training window. Having no target does not help, because the leak is in the inputs. Scaling the test years with their own statistics also uses test-period information, and it hides exactly the shift that the test is meant to reveal.'),
        ],
        "references": [
            ('Hochreiter & Schmidhuber 1997 · Long Short-Term Memory', 'https://doi.org/10.1162/neco.1997.9.8.1735'),
            ('Gers, Schmidhuber & Cummins 2000 · Learning to Forget: Continual Prediction with LSTM', 'https://doi.org/10.1162/089976600300015015'),
            ('Cho et al. 2014 · Learning Phrase Representations using RNN Encoder-Decoder for Statistical Machine Translation', 'https://arxiv.org/abs/1406.1078'),
            ('Fischer & Krauss 2018 · Deep learning with long short-term memory networks for financial market predictions', 'https://doi.org/10.1016/j.ejor.2017.11.054'),
        ],
        "terms": [
            ('Vanishing gradient', 'The shrinking of a gradient as it is passed back through many recurrent steps, because each step multiplies it by a factor below one; early inputs then barely affect training.'),
            ('Cell state', "The LSTM's internal memory, updated additively by the input gate and kept or erased by the forget gate, which lets gradients travel across many steps."),
            ('Truncated BPTT', 'Backpropagation through time limited to a fixed number of recent steps, which bounds cost and memory but also the lags a model can learn directly.'),
        ],
    },
    {
        "id": '32.3',
        "part": 1,
        "title": 'Temporal convolutional networks: causal, dilated and residual',
        "objective": 'Compute a two-layer causal dilated convolution by hand, derive and verify its receptive field, prove causality with a perturbation test, and build a TCN in PyTorch whose padding cannot read future days.',
        "principle": r"""Lesson 32.2 carried memory through a recurrent state, one step after another. A temporal convolutional network (TCN) reaches back through time with convolutions instead: each output is a weighted sum of a fixed set of past inputs, and stacking layers with growing gaps between taps covers long histories in a few layers.

**Causal convolution.** A one-dimensional convolution with kernel size $k$ and dilation $d$ computes, for each day $t$,
$$y_t=b+\sum_{j=0}^{k-1}w_j\,x_{t-j\,d}.$$
It is **causal** because every tap looks back: $t-jd\le t$. Days before the start of the series are filled with zeros, which is called left padding. A convolution that is centred on $t$, as image networks and the "same" padding mode use, also reads $x_{t+1}$ or later. In a forecasting model that is a leak, and nothing in the training loss will reveal it: the model simply learns to use the future.

**Dilation and the receptive field.** The dilation is the spacing between taps. With dilation 1 a kernel of size 2 reads $x_t$ and $x_{t-1}$; with dilation 2 it reads $x_t$ and $x_{t-2}$. Stacking one causal convolution per layer with dilations $d_1,\dots,d_L$ gives an output that depends on
$$r=1+(k-1)\sum_{i=1}^{L}d_i$$
consecutive days, the **receptive field**. Each layer adds $(k-1)d_i$ days of reach. With dilations doubling, $1,2,4,\dots,2^{L-1}$, the sum is $2^L-1$, so the reach grows exponentially with depth: for $k=2$, eight layers cover 256 days. Without dilation, the same reach would take 255 layers. The receptive field is an upper bound on dependence, not a guarantee of it: a ReLU unit that stays off for a given input passes no change through, so a perturbation test can show fewer outputs moving than the receptive field allows.

**Residual blocks.** Deep stacks train more easily when each block learns a correction to its input, $o=\phi(x+F(x))$, with a $1\times1$ convolution on the skip path when the channel counts differ. Bai, Kolter and Koltun (2018) defined a generic TCN from causal dilated convolutions and residual blocks. Each residual block has two layers of dilated causal convolution, and in their Figure 1 and reference code both layers share the block's dilation. Under that convention every block adds $2(k-1)d_i$, so the receptive field is $1+2(k-1)\sum_id_i$; this count is the course's own derivation, not a formula stated in the paper. The authors evaluated it on standard tasks used to benchmark recurrent networks and report that this simple convolutional architecture outperformed canonical recurrent networks such as LSTMs across a diverse range of tasks and datasets while showing a longer effective memory. Those tasks were not financial forecasting problems, so the result is a reason to include a TCN in a comparison, not a reason to expect it to win on returns.

**Parallelism.** In training, a convolutional layer computes every day's output at once, so the sequential depth is the number of layers. A recurrent network has to step through the days one at a time. In streaming use, a TCN needs the last $r$ inputs, or cached intermediate activations, to produce each new output.

**Where the design came from.** WaveNet (van den Oord et al. 2016) is an autoregressive model of raw audio in which each sample is conditioned on all previous ones; it uses stacks of dilated causal convolutions whose dilations double from layer to layer up to a limit and then repeat, which makes very long contexts affordable. In finance, DeepLOB (Zhang, Zohren and Roberts 2019) applies convolutional filters to the structure of the limit order book across price levels and adds LSTM modules for longer time dependencies. The authors report that it outperformed existing algorithms on a public benchmark order-book dataset, that it delivered stable out-of-sample prediction accuracy on one year of London Stock Exchange quotes, and that it transferred to instruments outside its training set. Prediction accuracy on price moves is not trading profit after costs, and the lesson makes no claim about the latter.

**Leakage beyond padding.** Two more ways a convolutional model reads the future: normalization layers whose statistics are computed over a whole sequence that extends past the decision day, and training windows whose last input falls after the start of the validation period. The perturbation test below catches the first, because a statistic computed over the whole sequence moves earlier outputs when a later input changes. It cannot catch the second, which is a split error: an assertion that every training window ends before the validation period starts is the check for that.

**Evidence.** Synthetic and theoretical: the eight returns and the weights are constructed, and the receptive-field count and the causality argument are exact properties of the architecture. The results of Bai, Kolter and Koltun (2018) and of Zhang, Zohren and Roberts (2019) are empirical findings on the datasets those authors used, in DeepLOB's case historical order-book data.""",
        "case": r"""Cedar's desk runs a toy TCN on eight synthetic daily returns, already scaled with training statistics: $x_0,\dots,x_7=0.3,\,-0.5,\,0.8,\,0.1,\,-0.9,\,0.4,\,1.2,\,-0.2$.

- **Layer 1:** causal, $k=2$, $d=1$: $h_t=\max(0,\;0.6\,x_t-0.4\,x_{t-1}+0.1)$.
- **Layer 2:** causal, $k=2$, $d=2$, linear, with a residual skip: $y_t=0.5\,h_t+0.7\,h_{t-2}+x_t$.

Missing days before $t=0$ are zeros.

**Step 1: layer 1.** For day 0, $h_0=\max(0,0.18-0+0.1)=0.2800$. For day 2, $h_2=\max(0,0.48+0.2+0.1)=0.7800$. Days 1, 3, 4 and 7 have negative pre-activations, so their outputs are 0. Days 5 and 6 give 0.7000 and 0.6600.

**Step 2: layer 2 and the residual.** Day 2 combines $h_2$, $h_0$ and $x_2$: $y_2=0.5(0.78)+0.7(0.28)+0.8=1.3860$. Day 6 gives $y_6=0.5(0.66)+0.7(0)+1.2=1.5300$, because $h_4=0$. The eight outputs are 0.4400, −0.5000, 1.3860, 0.1000, −0.3540, 0.7500, 1.5300 and 0.2900.

**Step 3: the receptive field.** With $k=2$ and dilations 1 and 2, $r=1+(2-1)(1+2)=4$: output $y_t$ can depend on $x_{t-3}$ to $x_t$, because $h_t$ reads $x_t,x_{t-1}$ and $h_{t-2}$ reads $x_{t-2},x_{t-3}$. A change on day 3 can therefore reach outputs on days 3 to 6. Raising $x_3$ from 0.1 to 1.1 moves only 2 of them, days 3 and 5. Day 4's layer-1 unit stays off both before and after the change ($0.6(-0.9)-0.4x_3+0.1<0$ for both values), so outputs 4 and 6, which read $h_4$, do not move. The receptive field bounds the dependence, and the ReLU decides how much of it a particular input uses.

**Step 4: the causality test.** Raising the last day, $x_7$, from −0.2 to 0.8 moves no earlier output: the count of outputs before day 7 that changed is 0. Now take a centred kernel of width 3, $-0.4x_{t-1}+0.6x_t+0.3x_{t+1}$, as a candidate replacement for layer 1, and evaluate that layer on its own. The same change moves 1 of its earlier outputs: the centred layer's own day-6 output goes from 0.5000 to 0.8000. These are the layer's outputs, not the TCN's. A model built on that layer would use day 7's return when forecasting from day 6, wherever later layers pass the day-6 value through.

**Step 5: depth for a long reach.** To cover a 252-day year with one convolution per layer, $k=2$ and doubling dilations, the desk needs 8 layers, reaching 256 days. With Bai, Kolter and Koltun's two convolutions per block and $k=3$, 6 blocks reach $1+2\times2\times63=253$ days.""",
        "workflow": r"""**Tools.** PyTorch's `nn.Conv1d` has no causal mode. Its `padding` argument pads both ends, and `padding="same"` centres the kernel, which is exactly the leak of Step 4. Pad on the left only with `torch.nn.functional.pad` and use `padding=0`. The recipe below builds three residual blocks with dilations 1, 2 and 4 on synthetic data for three assets and finds the first day whose output moves when day 40 is perturbed. It runs as written with PyTorch 2.15.0 and numpy 2.5.5; printed values depend on the random number generators and the library versions:

```python
import torch
from torch import nn
import torch.nn.functional as F

class CausalConv1d(nn.Module):
    def __init__(self, c_in, c_out, k, d):
        super().__init__()
        self.pad = (k - 1) * d
        self.conv = nn.Conv1d(c_in, c_out, kernel_size=k, dilation=d)

    def forward(self, x):                          # x: (batch, channels, time)
        return self.conv(F.pad(x, (self.pad, 0)))  # left padding only

class Block(nn.Module):
    def __init__(self, c_in, c_out, k, d):
        super().__init__()
        self.conv1 = CausalConv1d(c_in, c_out, k, d)
        self.conv2 = CausalConv1d(c_out, c_out, k, d)
        self.skip = nn.Conv1d(c_in, c_out, 1) if c_in != c_out else nn.Identity()

    def forward(self, x):
        y = F.relu(self.conv1(x))
        y = F.relu(self.conv2(y))
        return F.relu(y + self.skip(x))

torch.manual_seed(0)
net = nn.Sequential(Block(3, 8, 2, 1), Block(8, 8, 2, 2), Block(8, 8, 2, 4))
x = torch.randn(1, 3, 64)                          # synthetic: 3 assets, 64 days
x2 = x.clone()
x2[..., 40] += 10.0                                # perturb day 40 for every asset
with torch.no_grad():
    moved = (net(x2) - net(x)).abs().sum(dim=1).squeeze(0) > 0
print("receptive field:", 1 + 2 * (2 - 1) * (1 + 2 + 4))
print("first day that moved:", int(moved.nonzero()[0]))
```

The receptive field here is $1+2(2-1)(1+2+4)=15$ days. The first day that moves must be 40 or later; any earlier day means a future read.

**Diagnostics.**
- Run the perturbation test on every architecture change, including the trained model: change inputs after day $t$ and assert that no output up to day $t$ moves.
- Compute the receptive field from the configuration and check it against the history the data pipeline supplies. A window shorter than $r$ means the first outputs are built partly from padding zeros.
- Compare the TCN with an LSTM of similar size, a linear autoregression on the same $r$ days, and a zero forecast, on the same chronological split.
- Watch the share of ReLU units that are never active. A block whose units are all off passes only its skip connection.

**Failure modes.**
- `padding="same"`, or symmetric padding without trimming the end, in a forecasting model.
- Trimming the wrong end after symmetric padding. With `padding=(k-1)*d`, the causal outputs are the first $T$; dropping the first $(k-1)d$ instead keeps the ones that read the future.
- A receptive field far longer than the training history, so that most of every training window is padding.
- Normalizing over a sequence that extends past the decision day.

**When the model fails.** Every convolution in Cedar's TCN is causal, yet the model can still read the future through its inputs. Suppose the desk standardizes each 8-day window by its own mean and standard deviation, as a per-window normalization layer does, instead of using training-period statistics. The window's mean is 0.1500 and its standard deviation 0.6384; raising day 7 from −0.2 to 0.8, the change of Step 4, moves them to 0.2750 and 0.6553. Every standardized input shifts, so all 7 earlier outputs move, against 0 for the TCN of Step 4; day 2's output, for example, goes from 1.7460 to 1.4141. Here all 7 earlier standardized inputs fall when day 7 rises, so a model trained on such windows can infer later returns from earlier positions, and its backtest leaks while the receptive-field formula still says that day 2 depends only on days up to 2. The perturbation test of Step 4 catches the leak at once, provided it perturbs the raw inputs and runs the whole pipeline, normalization included, not the convolutions alone. Normalizing with training-period statistics, as the example does, or with statistics of days up to $t$ only, keeps the count at zero.

**What to report.** The kernel size, dilations, blocks and convolutions per block, the receptive field computed by formula, the padding method, the result of the perturbation test, the window length supplied at training and at inference, and validation loss against the LSTM, linear and zero baselines.""",
        "formula": 'y_t=b+\\sum_{j=0}^{k-1}w_j\\,x_{t-jd},\\qquad r=1+(k-1)\\sum_{i=1}^{L}d_i,\\qquad r_{\\text{two convs per block}}=1+2(k-1)\\sum_{i=1}^{L}d_i',
        "language": 'python',
        "code": r"""# Eight synthetic daily returns (scaled with training statistics) for Cedar's TCN demo.
xs = [0.3, -0.5, 0.8, 0.1, -0.9, 0.4, 1.2, -0.2]

# Layer 1: causal kernel 2, dilation 1 (today and one day back), ReLU.
w0 = 0.6
w1 = -0.4
b = 0.1
# Layer 2: causal kernel 2, dilation 2 (today and two days back), linear, plus a residual skip.
v0 = 0.5
v1 = 0.7
c = 0.0

def relu(a):
    return max(0.0, a)

def layer1(x, t):
    prev = 0.0
    if t >= 1:
        prev = x[t - 1]
    return relu(w0 * x[t] + w1 * prev + b)

def tcn_out(x, t):
    back = 0.0
    if t >= 2:
        back = layer1(x, t - 2)
    return v0 * layer1(x, t) + v1 * back + c + x[t]

for t in range(8):
    print(f"Day {t} layer-1 output:", f"{layer1(xs, t):.4f}")
for t in range(8):
    print(f"Day {t} TCN output:", f"{tcn_out(xs, t):.4f}")
k = 2
print("Receptive field in days:", 1 + (k - 1) * (1 + 2))

# Which outputs move when day 3 is raised by 1?
xp = [0.3, -0.5, 0.8, 1.1, -0.9, 0.4, 1.2, -0.2]
moved = 0
first = -1
last = -1
for t in range(8):
    if abs(tcn_out(xp, t) - tcn_out(xs, t)) > 1e-12:
        moved += 1
        if first < 0:
            first = t
        last = t
print("Outputs moved by a change on day 3:", moved)
print("First and last day moved:", first, last)

# Causality: raise the last day by 1; outputs before it must not move.
xq = [0.3, -0.5, 0.8, 0.1, -0.9, 0.4, 1.2, 0.8]
early = 0
for t in range(7):
    if abs(tcn_out(xq, t) - tcn_out(xs, t)) > 1e-12:
        early += 1
print("Causal TCN, earlier outputs moved by day 7:", early)

# A centred kernel of width 3 reads one day ahead.
u_back = -0.4
u_now = 0.6
u_ahead = 0.3

def centred(x, t):
    prev = 0.0
    nxt = 0.0
    if t >= 1:
        prev = x[t - 1]
    if t <= 6:
        nxt = x[t + 1]
    return u_back * prev + u_now * x[t] + u_ahead * nxt

leak = 0
for t in range(7):
    if abs(centred(xq, t) - centred(xs, t)) > 1e-12:
        leak += 1
print("Centred kernel, earlier outputs moved by day 7:", leak)
print("Centred day 6 output before and after:", f"{centred(xs, 6):.4f}", f"{centred(xq, 6):.4f}")

# Layers needed for a 252-day receptive field with doubling dilations 1, 2, 4, ...
need = 0
rf = 1
for layer in range(12):
    if rf < 252:
        rf = rf + (k - 1) * (2 ** layer)
        need += 1
print("Layers for 252 days, one conv per layer, k = 2:", need)
print("Receptive field reached:", rf)
need2 = 0
rf2 = 1
for layer in range(12):
    if rf2 < 252:
        rf2 = rf2 + 2 * (3 - 1) * (2 ** layer)
        need2 += 1
print("Blocks for 252 days, two convs per block, k = 3:", need2)
print("Receptive field reached, two convs per block:", rf2)

# When the model fails: each 8-day window standardized by its own mean and sd, which include later days.
from math import sqrt

def window_stats(x):
    m = sum(x) / 8
    v = 0.0
    for t in range(8):
        v += (x[t] - m) ** 2
    return [m, sqrt(v / 8)]

def standardize(x):
    st = window_stats(x)
    m = st[0]
    s = st[1]
    return [(x[0] - m) / s, (x[1] - m) / s, (x[2] - m) / s, (x[3] - m) / s,
            (x[4] - m) / s, (x[5] - m) / s, (x[6] - m) / s, (x[7] - m) / s]

zs = standardize(xs)
zq = standardize(xq)
moved_norm = 0
for t in range(7):
    if abs(tcn_out(zq, t) - tcn_out(zs, t)) > 1e-12:
        moved_norm += 1
print("Window mean, original:", f"{window_stats(xs)[0]:.4f}")
print("Window sd, original:", f"{window_stats(xs)[1]:.4f}")
print("Window mean, day 7 raised:", f"{window_stats(xq)[0]:.4f}")
print("Window sd, day 7 raised:", f"{window_stats(xq)[1]:.4f}")
fell = 0
for t in range(7):
    if zq[t] < zs[t]:
        fell += 1
print("Earlier standardized inputs that fall when day 7 rises:", fell)
print("Window-normalized TCN, earlier outputs moved by day 7:", moved_norm)
print("Window-normalized day 2 output before:", f"{tcn_out(zs, 2):.4f}")
print("Window-normalized day 2 output after:", f"{tcn_out(zq, 2):.4f}")""",
        "expected": None,
        "task": "Keep the example's two layers and weights, and feed the new synthetic series x0, …, x7 = −0.4, 0.6, 0.2, −0.7, 0.5, 0.9, −0.3, 0.1. Compute every layer-1 output and every TCN output. Raise day 2 from 0.2 to 1.2 and list which outputs move, and compare that list with the days the receptive field allows. Then raise day 7 from 0.1 to 1.1 and check causality for the TCN and for the centred kernel −0.4·x(t−1) + 0.6·x(t) + 0.3·x(t+1). Finally, give the receptive field if layer 2's dilation were 4 instead of 2, and explain why a perturbation test can move fewer outputs than the receptive field allows but must never move an earlier one.",
        "solution": 'Layer 1, h(t) = max(0, 0.6x(t) − 0.4x(t−1) + 0.1): days 0 to 7 give 0, 0.62, 0, 0, 0.68, 0.44, 0, 0.28; for example h1 = 0.36 + 0.16 + 0.1 = 0.62, and h0 = max(0, −0.24 + 0.1) = 0. The TCN outputs y(t) = 0.5h(t) + 0.7h(t−2) + x(t) are −0.4000, 0.9100, 0.2000, −0.2660, 0.8400, 1.1200, 0.1760 and 0.5480; for example y3 = 0 + 0.7 × 0.62 − 0.7 = −0.266. Raising day 2 to 1.2 can reach days 2 to 5 (r = 4), but only days 2 and 4 move: h2 turns on (0.72 − 0.24 + 0.1 = 0.58), which changes y2 and, through the dilation-2 tap, y4, while h3 stays off (0.6(−0.7) − 0.4x2 + 0.1 < 0 for both values), so y3 and y5 do not move. Raising day 7 moves no earlier TCN output (count 0), while the centred kernel moves day 6, from −0.5100 to −0.2100, because it reads x7 when computing day 6. With dilations 1 and 4, r = 1 + (2 − 1)(1 + 4) = 6 days. A perturbation can move fewer outputs than r allows because a ReLU unit that is off before and after the change passes nothing, so the receptive field is an upper bound on dependence. It can never move an earlier output in a causal network, because no tap reads a later day; any earlier movement means the model reads the future.',
        "questions": [
            ('A TCN has one causal convolution per layer, kernel size 3 and dilations 1, 2, 4 and 8. How many consecutive days can one output depend on?', '31 days', '9 days', '61 days', 'With one convolution per layer, r = 1 + (k − 1)Σd = 1 + 2 × (1 + 2 + 4 + 8) = 31. The figure 9 = 1 + 2 × 4 counts layers and ignores the dilations. The figure 61 = 1 + 2 × 2 × 15 applies the two-convolutions-per-block formula of Bai, Kolter and Koltun, which this network does not use.'),
            ('In PyTorch, which setup makes nn.Conv1d with kernel size 3 and dilation 2 causal for a daily forecasting model?', 'Left-pad by 4 with F.pad and set padding=0', "Set padding='same' so outputs align with inputs", 'Set padding=4 and drop the first 4 outputs', "A causal layer needs (k − 1)d = 4 zeros on the left only. padding='same' splits the padding across both ends, so the output for day t reads day t + 2. padding=4 pads both ends and returns T + 4 outputs; the causal ones are the first T, so dropping the first 4 keeps the outputs that read up to 4 days ahead."),
            ('A TCN uses kernel size 2, one convolution per layer and dilations that double from 1. What is the fewest number of layers that covers a 500-day receptive field?', '9 layers', '8 layers', '499 layers', 'With doubling dilations, r = 1 + (2 − 1)(2^L − 1) = 2^L, so 2^L ≥ 500 needs L = 9, which reaches 512 days. Eight layers reach only 256 days: log2(500) = 8.97 rounded down. The figure 499 is the number of layers without dilation, where each layer adds one day.'),
            ('A perturbation test raises the input on day 50 of a trained sequence model and finds that the outputs for days 48 and 49 moved. What does this show?', 'The model reads future inputs, so its backtest leaks', 'Expected: dilation lets each output reach days on both sides', 'Expected: a residual skip connection carries day 50 back to earlier days', "In a causal model, output t depends only on inputs up to day t, so changing day 50 can move only outputs from day 50 on. Movement on days 48 and 49 means some layer reads ahead, for example a centred kernel or symmetric padding. Dilation spaces a causal kernel's taps further into the past; it adds no taps on the future side. A residual connection adds a block's input for the same day t to its output, so it cannot carry day 50 to day 48."),
        ],
        "references": [
            ('Bai, Kolter & Koltun 2018 · An Empirical Evaluation of Generic Convolutional and Recurrent Networks for Sequence Modeling', 'https://arxiv.org/abs/1803.01271'),
            ('van den Oord et al. 2016 · WaveNet: A Generative Model for Raw Audio', 'https://arxiv.org/abs/1609.03499'),
            ('Zhang, Zohren & Roberts 2019 · DeepLOB: Deep Convolutional Neural Networks for Limit Order Books', 'https://doi.org/10.1109/TSP.2019.2907260'),
        ],
        "terms": [
            ('Causal convolution', 'A convolution whose output for day t uses only inputs from day t and earlier, implemented by padding the start of the series and never the end.'),
            ('Dilation', "The spacing between a convolution kernel's taps. Doubling it from layer to layer makes the receptive field grow exponentially with depth."),
            ('Receptive field', 'The number of consecutive input days that can affect one output: 1 + (k − 1) times the sum of the dilations, with one convolution per layer.'),
        ],
    },
    {
        "id": '32.4',
        "part": 1,
        "title": 'Transformers for time series: attention, causal masks and patching',
        "objective": 'Compute scaled dot-product attention by hand with and without a causal mask, show why attention needs positional information, count the cost that patching saves, and set up masks in PyTorch without reversing their meaning.',
        "principle": r"""Lessons 32.2 and 32.3 gave a forecast access to the past through a recurrent state or a stack of convolutions. Attention gives every position direct access to every other position it is allowed to see, with weights that depend on the content of the inputs.

**Scaled dot-product attention.** Stack $T$ input vectors as the rows of $X$ and project them into queries, keys and values: $Q=XW_Q$, $K=XW_K$ and $V=XW_V$, with $d$ columns in $Q$ and $K$. Vaswani et al. (2017) defined
$$\text{Attention}(Q,K,V)=\operatorname{softmax}\!\Big(\frac{QK^\top}{\sqrt d}\Big)V,$$
with the softmax taken across each row. Row $t$ of the weight matrix is a probability distribution over the positions that query $t$ reads, and the output for $t$ is the weighted average of their values. The division by $\sqrt d$ matters: if the components of a query and a key are independent with mean zero and variance one, their dot product has variance $d$. Without the scaling, large $d$ pushes the softmax toward a single position, where its gradients are tiny.

**Causal masks.** In a forecasting model, position $t$ must not attend to $s>t$. The mask sets those scores to $-\infty$ before the softmax, so their weights are exactly zero and each row still sums to one over the positions it may read. Vaswani et al. masked the decoder in this way to keep generation autoregressive. Without the mask, a model trained to predict day $t+1$ from the outputs at $t$ can read day $t+1$'s inputs directly.

**Positional information.** Attention without a mask treats its inputs as a set: permute the other tokens and the output for a given token does not change, because the weighted sum does not care about order. Order has to be injected. Vaswani et al. added sinusoidal encodings, $PE(\text{pos},2i)=\sin(\text{pos}/10000^{2i/d})$ and $PE(\text{pos},2i+1)=\cos(\text{pos}/10000^{2i/d})$, to the inputs; learned position embeddings are the common alternative. A causal mask also breaks the symmetry, since what each position can read depends on where it sits.

**Multi-head attention.** Instead of one attention with $d$ dimensions, $h$ heads each attend with $d/h$ dimensions and their own projections, and the concatenated results are projected back. Different heads can weight different lags or features.

**Cost.** Each head computes a $T\times T$ score matrix, so time grows as $T^2d$ and memory as $T^2$ per head and layer. A year of daily data is manageable; a day of one-second bars is not, without changing what a token is.

**Patching.** Nie et al. (2023) proposed PatchTST, which splits each series into subseries-level patches that serve as the input tokens, and processes each channel separately with shared weights. With patch length $P$ and stride $S$, a window of $L$ steps yields $\lfloor (L-P)/S\rfloor+1$ patches when the window is not padded at the end, so the attention cost falls roughly by the square of the stride. PatchTST itself pads the end of the window with $S$ copies of the last value before patching, which gives $\lfloor (L-P)/S\rfloor+2$ patches: 42 for $L=336$, $P=16$ and $S=8$, its PatchTST/42 setting, so its attention cost falls by exactly $S^2=64$. The authors report that patching keeps local information inside each token, lets the model attend to a longer history for the same cost, and improved long-term forecasting accuracy significantly against the Transformer-based models they compared.

**The linear-baseline critique.** Zeng et al. (2023) argued that the permutation-invariant nature of self-attention inevitably loses temporal information, even with positional encodings. They introduced one-layer linear models, LTSF-Linear, and report that on nine real-life datasets these outperformed the existing Transformer-based long-term forecasting models in all cases, often by a large margin. The lesson for a quantitative desk is procedural: no attention model enters a comparison without a linear model on the same lookback window, on the same chronological split, as in Lesson 3.15's rolling evaluation. Daily returns, with their weak signal, are a setting where the burden of proof is on the larger model.

**Evidence.** Synthetic and theoretical: the four days, the projections and the patch settings are constructed, and the attention weights, the masking and the token counts follow exactly from the definitions. The findings of Nie et al. (2023) and Zeng et al. (2023) are empirical results on the historical benchmark series those authors used.""",
        "case": r"""Cedar's desk embeds four days of one asset as two synthetic scaled features, a return z-score and a volume-change z-score: day 1 $(0.5,-0.2)$, day 2 $(-1.0,0.4)$, day 3 $(0.8,0.9)$ and day 4 $(0.3,-0.6)$. With $d=2$, the projections are
$$W_Q=\begin{pmatrix}0.6&-0.2\\0.3&0.8\end{pmatrix},\quad W_K=\begin{pmatrix}0.5&0.4\\-0.3&0.7\end{pmatrix},\quad W_V=\begin{pmatrix}1.0&0.2\\-0.5&0.6\end{pmatrix},$$
applied to row vectors, so $q_t=x_tW_Q$.

**Step 1: scores for day 2.** Day 2's query is $(-1.0,0.4)W_Q=(-0.48,0.52)$. Its scaled scores against the four keys are −0.0832, 0.1663, 0.3052 and −0.2223. For example, day 3's key is $(0.8,0.9)W_K=(0.13,0.95)$, and $(-0.48\times0.13+0.52\times0.95)/\sqrt2=0.3052$.

**Step 2: unmasked weights.** The softmax of those scores gives day 2 the weights 0.2161, 0.2773, 0.3186 and 0.1880. Day 2 puts 0.5066 of its attention on days 3 and 4, which it would not know on day 2. Its unmasked output is $(0.0212,\,0.1734)$. The four unmasked rows are:
- day 1: 0.2647, 0.2336, 0.2180, 0.2837;
- day 2: 0.2161, 0.2773, 0.3186, 0.1880;
- day 3: 0.2675, 0.1521, 0.3459, 0.2345;
- day 4: 0.2544, 0.2725, 0.1811, 0.2919.

**Step 3: the causal mask.** Masking the later days and renormalizing gives:
- day 1: 1.0000, so its output is its own value, $(0.6000,-0.0200)$;
- day 2: 0.4380 and 0.5620, output $(-0.4117,\,0.0137)$;
- day 3: 0.3494, 0.1987 and 0.4518, output $(0.1294,\,0.3172)$;
- day 4: unchanged from the unmasked row, output $(0.0642,\,0.0450)$.

Every masked row sums to 1.000000. Day 4 can see everything, so masking changes nothing for the last day: a leak shows up in the earlier positions, which is where training targets sit.

**Step 4: attention is blind to order.** Shuffle days 1 to 3 into the order 3, 1, 2 and keep day 4 last. Without a mask or positional encoding, day 4's output is $(0.0642,\,0.0450)$ in both orders. Add the $d=2$ sinusoidal encoding, $(\sin\text{pos},\cos\text{pos})$ for positions 0 to 3, and day 4's output becomes $(0.8010,-0.3060)$ in the original order and $(0.7999,-0.3754)$ in the shuffled one. The encoding gives order a way in: shuffling now moves the output, mostly in the second coordinate. Zeng et al. argue that encodings of this kind preserve only part of the ordering information, which is why a model that should depend on order is tested against one that cannot ignore it.

**Step 5: what patching saves.** A 336-day lookback has $336^2=112{,}896$ attention scores per head. Patches of 16 days with stride 8 and no end padding give 41 tokens and 1,681 scores, a reduction by a factor of 67.16, close to the square of the stride. With PatchTST's end padding the same setting, PatchTST/42, gives 42 tokens and 1,764 scores, a reduction by exactly 64, the square of the stride.""",
        "workflow": r"""**Tools.** `torch.nn.MultiheadAttention` computes the projections, heads and output projection of Steps 1 to 3. Its boolean `attn_mask` uses `True` for positions that may **not** be attended. `torch.nn.functional.scaled_dot_product_attention` uses the opposite convention: there `True` means the position takes part. Mixing the two reverses the mask. The recipe below builds a causal mask, checks that rows sum to one and that no weight falls on a later day, and confirms the two conventions agree once the mask is inverted. It runs as written with PyTorch 2.15.0 and numpy 2.5.5; printed values depend on the random number generators and the library versions:

```python
import torch
from torch import nn
import torch.nn.functional as F

torch.manual_seed(0)
B, T, E = 2, 6, 16
x = torch.randn(B, T, E)                                   # synthetic embedded tokens
mha = nn.MultiheadAttention(embed_dim=E, num_heads=4, batch_first=True)
blocked = torch.triu(torch.ones(T, T, dtype=torch.bool), diagonal=1)   # True = may not attend
with torch.no_grad():
    out, w = mha(x, x, x, attn_mask=blocked)               # w: (B, T, T), averaged over heads
print("rows sum to one:", torch.allclose(w.sum(-1), torch.ones(B, T)))
print("largest weight on a later day:", float(w.masked_select(blocked.expand(B, T, T)).max()))

q = k = v = x.view(B, T, 4, 4).transpose(1, 2)            # (B, heads, T, head_dim)
y = F.scaled_dot_product_attention(q, k, v, attn_mask=~blocked)   # here True = may attend
y2 = F.scaled_dot_product_attention(q, k, v, is_causal=True)
print("explicit mask matches is_causal:", torch.allclose(y, y2, atol=1e-6))
```

`batch_first=True` makes the layer read tensors as (batch, time, features); the default is (time, batch, features). By default the returned weights are averaged over heads; pass `average_attn_weights=False` to inspect each head. `nn.Transformer.generate_square_subsequent_mask(T)` returns the same mask as a float tensor with $-\infty$ above the diagonal.

**Diagnostics.**
- Assert that every attention row sums to one and that the weights above the diagonal are exactly zero, as in the recipe.
- Run the perturbation test of Lesson 32.3: change the inputs after day $t$ and check that no output up to day $t$ moves.
- Shuffle the lookback window and refit. If validation loss barely changes, the model is not using order, and a linear model on the same window is the natural comparison.
- Compare with LTSF-Linear-style linear models, an LSTM and a zero forecast on the same lookback and the same chronological split, with several seeds each.
- Inspect the attention maps on validation days only, and treat them as descriptions of the fitted model, not as evidence about markets.

**Failure modes.**
- A reversed mask from mixing the two PyTorch conventions, or no mask in an encoder used for forecasting.
- Positional encodings that differ between training and inference, for example a lookback window of a different length.
- Patches that straddle the decision day, so that the last token contains the first target day.
- Normalizing each series with statistics from the whole sequence, including the forecast horizon.
- Declaring a Transformer better on one split, without a linear baseline and without a measure of the sampling error of the difference.

**When the model fails.** A mask means nothing apart from the function that reads it. Build the causal mask in the convention of `scaled_dot_product_attention`, where `True` means a query may attend, and pass it to `nn.MultiheadAttention`, which reads `True` as blocked. Every query is then barred from itself and the past and may read only later days. On Cedar's four days, day 1 spreads its attention over days 2 to 4 as 0.3177, 0.2964 and 0.3859. Day 2 splits it 0.6289 and 0.3711 between days 3 and 4, so its output becomes (0.4428, 0.3289) instead of the causal (−0.4117, 0.0137), and day 3 copies day 4's value, (0.6000, −0.3000). Day 4 has no later day to read, so its weights are undefined. Trained this way, days 1 to 3 read the day their targets come from, while the last position, the one a live forecast uses, has nothing to attend to. The rows for days 1 to 3 still sum to 1.0000, so a row-sum check on them passes. What catches the reversal on those rows is the recipe's other check, the largest weight on a later day, which is 1.0000 instead of zero, together with the perturbation test of Lesson 32.3.

**What to report.** The lookback, patch length and stride, the number of tokens, the heads and model width, the mask convention with its unit test, the positional encoding, the split dates, and validation loss beside the linear, recurrent and zero baselines, with the spread across seeds.""",
        "formula": '\\text{Attention}(Q,K,V)=\\operatorname{softmax}\\!\\Big(\\frac{QK^\\top}{\\sqrt d}+M\\Big)V,\\qquad M_{ts}=\\begin{cases}0,&s\\le t\\\\-\\infty,&s>t\\end{cases},\\qquad N_{\\text{patch}}=\\Big\\lfloor\\frac{L-P}{S}\\Big\\rfloor+1\\ \\ (\\text{no end padding})',
        "language": 'python',
        "code": r"""from math import exp, sqrt, sin, cos
import numpy as np

# Four days of two scaled features for one asset (synthetic): return z-score, volume-change z-score.
X = [[0.5, -0.2], [-1.0, 0.4], [0.8, 0.9], [0.3, -0.6]]
WQ = [[0.6, -0.2], [0.3, 0.8]]
WK = [[0.5, 0.4], [-0.3, 0.7]]
WV = [[1.0, 0.2], [-0.5, 0.6]]
idx = np.array(range(4))

def proj(x, W):
    # Row vector x times the 2x2 matrix W.
    return [x[0] * W[0][0] + x[1] * W[1][0], x[0] * W[0][1] + x[1] * W[1][1]]

def score(rows, t, j):
    q = proj(rows[t], WQ)
    k = proj(rows[j], WK)
    return (q[0] * k[0] + q[1] * k[1]) / sqrt(2)

def weights(rows, t, causal):
    last = 3
    if causal:
        last = t
    top = -1e9
    for j in range(4):
        if j <= last:
            top = max(top, score(rows, t, j))
    e = idx * 0.0
    for j in range(4):
        if j <= last:
            e = np.where(idx == j, exp(score(rows, t, j) - top), e)
    return e / sum(e)

def output(rows, a):
    o0 = 0.0
    o1 = 0.0
    for j in range(4):
        v = proj(rows[j], WV)
        o0 += a[j] * v[0]
        o1 += a[j] * v[1]
    return [o0, o1]

q2 = proj(X[1], WQ)
print("Day 2 query:", f"{q2[0]:.4f}", f"{q2[1]:.4f}")
print("Day 2 scaled scores:", f"{score(X, 1, 0):.4f}", f"{score(X, 1, 1):.4f}", f"{score(X, 1, 2):.4f}", f"{score(X, 1, 3):.4f}")
for t in range(4):
    a = weights(X, t, False)
    print(f"Day {t + 1} unmasked weights:", f"{a[0]:.4f}", f"{a[1]:.4f}", f"{a[2]:.4f}", f"{a[3]:.4f}")
a2 = weights(X, 1, False)
o2 = output(X, a2)
print("Day 2 unmasked output:", f"{o2[0]:.4f}", f"{o2[1]:.4f}")
print("Day 2 unmasked weight on days 3 and 4:", f"{a2[2] + a2[3]:.4f}")
for t in range(4):
    a = weights(X, t, True)
    o = output(X, a)
    print(f"Day {t + 1} causal weights:", f"{a[0]:.4f}", f"{a[1]:.4f}", f"{a[2]:.4f}", f"{a[3]:.4f}")
    print(f"Day {t + 1} causal row sum:", f"{sum(a):.6f}")
    print(f"Day {t + 1} causal output:", f"{o[0]:.4f}", f"{o[1]:.4f}")

# Order blindness: shuffle days 1-3, keep day 4 last, no mask and no positional encoding.
S = [X[2], X[0], X[1], X[3]]
o_orig = output(X, weights(X, 3, False))
o_shuf = output(S, weights(S, 3, False))
print("Day 4 output, original order, no encoding:", f"{o_orig[0]:.4f}", f"{o_orig[1]:.4f}")
print("Day 4 output, shuffled order, no encoding:", f"{o_shuf[0]:.4f}", f"{o_shuf[1]:.4f}")

# Sinusoidal positional encoding for d = 2: PE(pos) = (sin(pos), cos(pos)), positions 0-3.
def add_pe(rows):
    return [[rows[0][0] + sin(0), rows[0][1] + cos(0)], [rows[1][0] + sin(1), rows[1][1] + cos(1)],
            [rows[2][0] + sin(2), rows[2][1] + cos(2)], [rows[3][0] + sin(3), rows[3][1] + cos(3)]]

P = add_pe(X)
PS = add_pe(S)
p_orig = output(P, weights(P, 3, False))
p_shuf = output(PS, weights(PS, 3, False))
print("Day 4 output, original order, with encoding:", f"{p_orig[0]:.4f}", f"{p_orig[1]:.4f}")
print("Day 4 output, shuffled order, with encoding:", f"{p_shuf[0]:.4f}", f"{p_shuf[1]:.4f}")

# Cost: attention scores grow with the square of the number of tokens.
L = 336
P_len = 16
stride = 8
n_patch = (L - P_len) // stride + 1
print("Attention scores, 336 daily tokens:", L * L)
print("Patch tokens, length 16, stride 8:", n_patch)
print("Attention scores, patch tokens:", n_patch * n_patch)
print("Reduction factor:", f"{L * L / (n_patch * n_patch):.2f}")
# PatchTST pads the end with stride copies of the last value: one more patch.
n_pad = n_patch + 1
print("Patch tokens with PatchTST end padding:", n_pad)
print("Attention scores with end padding:", n_pad * n_pad)
print("Reduction factor with end padding:", f"{L * L / (n_pad * n_pad):.2f}")

# When the model fails: a mask built as "True = may attend" but read as "True = blocked".
# Each query may then attend only to later days; day 4 has none left and is skipped.
def rev_weights(rows, t):
    top = -1e9
    for j in range(4):
        if j > t:
            top = max(top, score(rows, t, j))
    e = idx * 0.0
    for j in range(4):
        if j > t:
            e = np.where(idx == j, exp(score(rows, t, j) - top), e)
    return e / sum(e)

r1 = rev_weights(X, 0)
r2 = rev_weights(X, 1)
r3 = rev_weights(X, 2)
o2r = output(X, r2)
o3r = output(X, r3)
print("Reversed mask, day 1 weight on day 2:", f"{r1[1]:.4f}")
print("Reversed mask, day 1 weight on day 3:", f"{r1[2]:.4f}")
print("Reversed mask, day 1 weight on day 4:", f"{r1[3]:.4f}")
print("Reversed mask, day 2 weight on day 3:", f"{r2[2]:.4f}")
print("Reversed mask, day 2 weight on day 4:", f"{r2[3]:.4f}")
print("Reversed mask, day 2 output, first coordinate:", f"{o2r[0]:.4f}")
print("Reversed mask, day 2 output, second coordinate:", f"{o2r[1]:.4f}")
print("Reversed mask, day 3 output, first coordinate:", f"{o3r[0]:.4f}")
print("Reversed mask, day 3 output, second coordinate:", f"{o3r[1]:.4f}")
print("Reversed mask, row sum day 1:", f"{sum(r1):.4f}")
print("Reversed mask, row sum day 2:", f"{sum(r2):.4f}")
print("Reversed mask, row sum day 3:", f"{sum(r3):.4f}")
late = max(max(r1[1], max(r1[2], r1[3])), max(max(r2[2], r2[3]), r3[3]))
print("Reversed mask, largest weight on a later day:", f"{late:.4f}")""",
        "expected": None,
        "task": "Keep Cedar's projections and change day 2's features to (0.4, 0.7), leaving days 1, 3 and 4 as in the example. Compute day 2's query and scaled scores, its unmasked weights and the weight it puts on days 3 and 4, the four causal weight rows with their sums, and the causal output for day 2. Then repeat the order test for day 4 with the shuffled order 3, 1, 2, 4, with and without the sinusoidal encoding. Finally, count the tokens and attention scores for a 512-day lookback cut into patches of 32 days with stride 16, without end padding. Explain why the causal mask leaves day 4 unchanged, and what that implies for where a missing mask does its damage in training.",
        "solution": "Day 2's query is (0.4, 0.7)W_Q = (0.4500, 0.4800), and its scaled scores against days 1 to 4 are 0.1190, 0.2174, 0.3638 and 0.0032. Unmasked, its weights are 0.2341, 0.2583, 0.2990 and 0.2085, so 0.5076 of its attention falls on days 3 and 4. The causal rows are: day 1, 1.0000; day 2, 0.4754 and 0.5246; day 3, 0.2977, 0.3174 and 0.3849; day 4, 0.2734, 0.2183, 0.1946 and 0.3137. Each sums to 1.000000. Day 3's row changed too, because day 2's new features change its key. Day 2's causal output is (0.3115, 0.2528). Without an encoding, day 4's output is (0.4313, 0.1458) in both the original and the shuffled order; with the sinusoidal encoding it is (1.0455, −0.3555) in the original order and (1.1305, −0.3742) in the shuffled order. A 512-day lookback with patches of 32 and stride 16 gives (512 − 32)/16 + 1 = 31 tokens and 961 scores, against 262,144 for daily tokens, a reduction by a factor of 272.78. The causal mask leaves day 4 unchanged because day 4 is the last position, so there is nothing after it to mask. In training, every earlier position is also a prediction point whose target lies in the following days; a missing mask lets those positions read their own targets, so the damage sits in the training signal for days 1 to 3, not in the final output.",
        "questions": [
            ("A query's dot products with three keys are 2.0, 0.0 and −2.0, and the key dimension is d = 4. What attention weight does scaled dot-product attention put on the first key?", '0.665', '0.867', '0.506', 'The scores are divided by √4 = 2, giving 1, 0 and −1, and softmax gives e^1/(e^1 + e^0 + e^−1) = 2.718/4.086 = 0.665. The figure 0.867 = e^2/(e^2 + 1 + e^−2) skips the scaling. The figure 0.506 = e^0.5/(e^0.5 + 1 + e^−0.5) divides by d = 4 instead of √d.'),
            ("In PyTorch's nn.MultiheadAttention, a boolean attn_mask has the value True at row i, column j. What does it mean?", 'Query i is blocked from attending to key j', 'Query i is allowed to attend to key j', 'Key j is padding in every sequence of the batch', 'For nn.MultiheadAttention, True marks a position that may not be attended, so a causal mask is True above the diagonal. Allowed-to-attend is the convention of torch.nn.functional.scaled_dot_product_attention, the opposite one, and mixing them reverses the mask. Padding is described by the separate key_padding_mask argument, per sequence.'),
            ('A model cuts a 512-day lookback into non-overlapping patches of 16 days (stride 16), without end padding, and uses each patch as a token. How many tokens does attention see?', '32', '31', '497', 'The count is ⌊(L − P)/S⌋ + 1 = ⌊(512 − 16)/16⌋ + 1 = 31 + 1 = 32. The figure 31 drops the +1 for the first patch. The figure 497 = 512 − 16 + 1 is the count with stride 1, which would leave the attention cost almost as large as with daily tokens.'),
            ("A self-attention layer has no mask and no positional encoding. The tokens before the last one are shuffled, and the last token stays in place. What happens to the last token's output?", 'It is unchanged, because attention treats its inputs as a set', 'It changes, because softmax weights depend on token positions', 'It changes, because the weighted sum adds the values in a new order', "Each weight depends only on the query and the key's content, and the output is a weighted sum, which does not depend on the order of its terms. So the output is unchanged. Softmax weights depend on positions only once positional encodings are added or a mask is applied. Adding the same weighted values in another order gives the same sum, so the new order of the terms changes nothing."),
        ],
        "references": [
            ('Vaswani et al. 2017 · Attention Is All You Need', 'https://arxiv.org/abs/1706.03762'),
            ('Zeng et al. 2023 · Are Transformers Effective for Time Series Forecasting?', 'https://arxiv.org/abs/2205.13504'),
            ('Nie et al. 2023 · A Time Series is Worth 64 Words: Long-term Forecasting with Transformers (PatchTST)', 'https://arxiv.org/abs/2211.14730'),
        ],
        "terms": [
            ('Causal mask', "A mask that removes every key after the query's own position before the softmax, so that a forecast for day t is built only from days up to t."),
            ('Positional encoding', 'A vector added to each input that encodes its position in the sequence, which attention otherwise cannot see.'),
            ('Patching', 'Cutting a long series into short subseries and treating each as one token, which reduces the number of attention scores roughly by the square of the stride.'),
        ],
    },
    {
        "id": '32.5',
        "part": 2,
        "title": 'Temporal Fusion Transformers: gating, variable selection and quantile loss',
        "objective": 'Compute a gated residual network and a variable-selection step by hand, score multi-quantile forecasts with the pinball loss, and classify each input as static, known in advance or observed only up to the forecast date.',
        "principle": r"""Lessons 32.2 to 32.4 built single mechanisms: recurrence, convolution and attention. The Temporal Fusion Transformer (TFT) of Lim et al. (2021) combines recurrence and attention with gating and feature selection in one multi-horizon forecaster, and it is explicit about the kinds of input a forecast can use. That second feature matters as much as the first.

**Three kinds of input.** Lim et al. distinguish:
- **Static covariates**, which do not change over time, such as an asset's class or listing venue;
- **Known future inputs**, whose values are known in advance for every day of the forecast horizon, such as the trading calendar or a scheduled index rebalance;
- **Observed inputs**, which are only observed historically, such as returns, volume and realized volatility.

Only the second kind may be fed for days after the forecast date. The classification is a point-in-time judgment, not a property of the variable. An earnings date is known in advance only from the day it is announced, so a field holding it is a known input for forecasts made after that announcement and unknown before. A "static" sector code can be revised. An input placed in the wrong class is a leak that the model will exploit and no loss curve will reveal.

**Gated residual network (GRN).** The TFT's basic block takes an input $a$ and an optional context $c$:
$$\eta_2=\text{ELU}(W_2a+W_3c+b_2),\qquad \eta_1=W_1\eta_2+b_1,$$
$$\text{GRN}(a,c)=\text{LayerNorm}\big(a+\text{GLU}(\eta_1)\big),\qquad \text{GLU}(\gamma)=\sigma(W_4\gamma+b_4)\odot(W_5\gamma+b_5).$$
ELU is $x$ for $x>0$ and $e^x-1$ otherwise. The gated linear unit (GLU) multiplies a linear value by a sigmoid gate, the same mechanism the LSTM and GRU of Lesson 32.2 use to keep or discard information; Goodfellow, Bengio and Courville cover gated recurrent networks in their chapter on sequence modeling. When the gates close, the block's output tends to $\text{LayerNorm}(a)$: the nonlinear branch is skipped and the input passes through normalized. A model can therefore switch off processing it does not need, which matters on small, noisy datasets. LayerNorm subtracts the mean across the vector's components and divides by their standard deviation; PyTorch adds $\varepsilon=10^{-5}$ to the variance and learns a gain and bias, here 1 and 0.

**Variable selection.** For each time step, the TFT passes every input through its own GRN and computes selection weights $v=\operatorname{softmax}(\text{GRN}(\Xi,c_s))$ from all inputs together and the static context $c_s$. The combined input is $\sum_jv_j\tilde\xi_j$. The weights are non-negative and sum to one, so they can be read as the model's allocation of attention across inputs. They describe the fitted model, not the economics.

**The rest of the architecture.** Static covariate encoders turn the static inputs into context vectors that condition variable selection, initialize the recurrent states and enrich the temporal features. An LSTM encoder runs over the past and a decoder over the known future inputs, providing local processing. On top sits interpretable multi-head attention, in which the heads share one value projection so that their weights can be averaged and inspected. The output layer emits several quantiles for each horizon at once.

**Quantile (pinball) loss.** For quantile level $q$, forecast $\hat y_q$ and outcome $y$,
$$L_q(y,\hat y_q)=\max\big(q\,(y-\hat y_q),\;(q-1)(y-\hat y_q)\big).$$
An outcome above the forecast costs $q$ per unit, and one below costs $1-q$. Its expected value is minimized by the true $q$-quantile, so it rewards honest quantiles rather than narrow ones. The TFT sums the loss over its quantile levels (for example 0.1, 0.5 and 0.9) and over horizons. Two checks follow from the definition. The empirical share of outcomes below $\hat y_{0.1}$ should be near 10%, within its sampling error. And quantiles fitted separately can cross, so the outputs must be checked for $\hat y_{0.1}\le\hat y_{0.5}\le\hat y_{0.9}$.

**Evidence and scope.** Lim et al. report significant performance improvements over existing benchmarks on a variety of real-world datasets and show three practical interpretability use-cases. A desk using the TFT for returns faces the same weak signal as every other model in this course, so the comparison against simpler quantile models, such as quantile regression on the same inputs, is what establishes whether the machinery helps.

**Evidence.** Synthetic and theoretical: the weights, forecasts, outcomes and realized volatilities are constructed, and the GRN, softmax and pinball computations follow exactly from the definitions. The performance findings of Lim et al. (2021) are empirical results on the real-world datasets those authors used, as the previous paragraph reports.""",
        "case": r"""Cedar's desk runs one GRN of width 3 by hand. The input is $a=(0.5,-1.2,0.8)$, the static context is a scalar $c=1$ with $W_3=(0.2,-0.1,0.3)$, $b_2=(0,0.1,-0.1)$, $b_1=b_4=b_5=0$, and the weight matrices are
$$W_2=\begin{pmatrix}0.4&0.1&-0.3\\-0.2&0.5&0.2\\0.3&-0.4&0.6\end{pmatrix},\quad W_1=\begin{pmatrix}0.5&-0.2&0.1\\0.3&0.4&-0.5\\-0.1&0.2&0.6\end{pmatrix},$$
$$W_4=\begin{pmatrix}0.6&0&0.2\\-0.3&0.5&0\\0.1&0.1&0.4\end{pmatrix},\quad W_5=\begin{pmatrix}0.7&0.1&0\\0&0.8&-0.2\\0.2&0&0.5\end{pmatrix}.$$

**Step 1: the ELU layer.** The first pre-activation is $0.4(0.5)+0.1(-1.2)-0.3(0.8)+0.2(1)+0=0.04$, which ELU keeps. The second is $-0.54$, and ELU maps it to $e^{-0.54}-1=-0.4173$. The third is 1.31. So $\eta_2=(0.0400,-0.4173,1.3100)$.

**Step 2: the linear layer and the gate.** $\eta_1=W_1\eta_2=(0.2345,-0.8099,0.6985)$. The gates are $\sigma(W_4\eta_1)=(0.5696,0.3834,0.5552)$, and the GLU output is the gate times $W_5\eta_1$: $(0.0474,-0.3020,0.2200)$.

**Step 3: residual and LayerNorm.** Adding the input gives $(0.5474,-1.5020,1.0200)$. Its mean is 0.0218 and its population standard deviation is 1.0946, so LayerNorm returns $(0.4801,-1.3921,0.9119)$. Had every gate been near zero, the output would have been $\text{LayerNorm}(a)=(0.5299,-1.4005,0.8706)$. The branch has moved the output only modestly from that skip path.

**Step 4: variable selection.** Three inputs (a lagged return, realized volatility and day of week) have selection logits 1.2, −0.3 and 0.4. The softmax gives weights 0.5979, 0.1334 and 0.2687. With the inputs after their own GRNs reduced to one dimension, $\tilde\xi=(0.9,-0.4,0.2)$, the selected combination is $0.5979(0.9)+0.1334(-0.4)+0.2687(0.2)=0.5385$. Day of week is a known future input; the other two are observed inputs and may enter only up to the forecast date.

**Step 5: pinball loss on eight days.** For eight synthetic days the realized next-day returns, in percent, are 0.4, −1.1, 0.2, 1.6, −0.3, −2.0, 0.7 and 0.1. The median forecasts are 0.1, 0.0, 0.1, 0.2, 0.0, −0.1, 0.1 and 0.0, and the 10% and 90% quantiles sit symmetrically around them at half-widths 1.0, 1.0, 1.4, 1.4, 1.2, 1.6, 1.6 and 1.2. Day 6 shows the arithmetic: the realized −2.0 is below the 10% quantile of −1.7, so that term costs $0.9\times0.3=0.27$. The mean pinball losses are 0.1700 at $q=0.1$, 0.3625 at $q=0.5$ and 0.1400 at $q=0.9$, a total of 0.6725 per day. Five of the eight days fall inside the 10–90 interval, two below it and one above.

**Step 6: what eight days can show.** Five of eight is 62.5% against a nominal 80%, but the standard error of an 80% coverage rate over 8 independent days is $\sqrt{0.8\times0.2/8}=0.1414$, so the shortfall is about 1.2 standard errors: not evidence of miscalibration. A forecast with half the interval widths also has five days inside, yet its total pinball loss rises to 0.7925, with 0.2675 at $q=0.1$ and 0.1625 at $q=0.9$. Coverage counts cannot tell the two forecasts apart on this sample; the pinball loss can.""",
        "workflow": r"""**Tools.** The GRN and the pinball loss take a few lines of PyTorch. `F.glu` splits its input in half along `dim` and returns the first half times the sigmoid of the second, which matches $\text{GLU}$ with $W_5$ as the value and $W_4$ as the gate. The recipe runs as written with PyTorch 2.15.0 and numpy 2.5.5; printed values depend on the random number generators and the library versions:

```python
import torch
from torch import nn
import torch.nn.functional as F

class GRN(nn.Module):
    # Gated residual network: LayerNorm(a + GLU(W1 ELU(W2 a + W3 c + b2) + b1)).
    def __init__(self, d, d_ctx):
        super().__init__()
        self.fc2 = nn.Linear(d, d)
        self.ctx = nn.Linear(d_ctx, d, bias=False)
        self.fc1 = nn.Linear(d, d)
        self.glu = nn.Linear(d, 2 * d)            # value half, then gate half
        self.norm = nn.LayerNorm(d)

    def forward(self, a, c):
        eta1 = self.fc1(F.elu(self.fc2(a) + self.ctx(c)))
        return self.norm(a + F.glu(self.glu(eta1), dim=-1))

def pinball(y, q_pred, qs):                       # y: (N,), q_pred: (N, Q), qs: (Q,)
    e = y.unsqueeze(-1) - q_pred
    return torch.maximum(qs * e, (qs - 1) * e).mean()

torch.manual_seed(0)
grn = GRN(d=8, d_ctx=4)
a, c = torch.randn(32, 8), torch.randn(32, 4)     # synthetic embeddings and static context
print("GRN output shape:", tuple(grn(a, c).shape))
qs = torch.tensor([0.1, 0.5, 0.9])
y = torch.randn(32)                               # synthetic outcomes
q_pred = torch.stack([y.new_full((32,), v) for v in (-1.28, 0.0, 1.28)], dim=-1)
print("pinball loss:", round(pinball(y, q_pred, qs).item(), 4))
```

For the full architecture, the pytorch-forecasting library provides a `TemporalFusionTransformer` built from a `TimeSeriesDataSet`. In pytorch-forecasting 1.8.0, that dataset takes each column's role from the arguments `static_categoricals`, `static_reals`, `time_varying_known_categoricals`, `time_varying_known_reals`, `time_varying_unknown_categoricals` and `time_varying_unknown_reals`. Those declarations are where the classification of the Principle is enforced, and a column declared known that is only observed leaks as surely as a bad timestamp in the data.

**Diagnostics.**
- For each known future input, record the date on which each value became known, and assert that it precedes every forecast date that uses it.
- Check quantile ordering on every forecast, and report the share of crossings before any sorting fix.
- Report per-quantile coverage on validation data with its binomial standard error, and the pinball loss per quantile and per horizon, not only the total.
- Compare with quantile regression and with an empirical-quantile baseline (for example rolling historical quantiles) on the same split.
- Read variable-selection weights and attention patterns on validation data, and treat a large weight on a known input as a prompt to recheck that its future values were truly known.

**Failure modes.**
- An observed input declared as known, which hands the model future values during training and backtests but not in production.
- A static covariate taken from today's reference data, such as a current sector code, applied to past dates.
- Judging intervals by coverage alone on a short sample, where very different forecasts look the same (Step 6).
- Normalizing targets per series with statistics that include the forecast horizon.

**When the model fails.** The input classification carries the whole backtest. Suppose the vendor stamps each day's realized volatility with that day's date, and the desk declares it a known input, so the decoder receives the forecast day's own value, which exists only after that day's close. Take a constructed series of realized volatilities for the eight days of Step 5, 0.6, 1.3, 0.5, 1.5, 0.6, 2.2, 0.8 and 0.5 percent, with 0.7 on the day before day 1, and a model that sets its 10% and 90% quantiles 1.2816 volatility units either side of the median, the normal rule. In the backtest it covers all 8 days, and its total pinball loss is 0.6188 per day against 0.6725 for the forecast of Step 5. Live, tomorrow's value does not exist yet, so the pipeline feeds the latest one, today's. The intervals are then narrow just before the large moves: days 2, 4 and 6 fall outside, coverage is 5 of 8, and the total pinball loss is 0.9029, worse than Step 5's forecast. The first diagnostic above catches the error before any model is trained: record when each value became known and assert that it precedes the forecast date. Here the assertion fails on every row.

**What to report.** The input classification with the evidence date for every known input, the quantile levels and horizons, the pinball loss per quantile and horizon, coverage with standard errors, the crossing rate, and the comparison with simpler quantile models on the same chronological split.""",
        "formula": '\\text{GRN}(a,c)=\\text{LayerNorm}\\big(a+\\sigma(W_4\\eta_1)\\odot W_5\\eta_1\\big),\\quad \\eta_1=W_1\\,\\text{ELU}(W_2a+W_3c+b_2),\\qquad L_q(y,\\hat y_q)=\\max\\big(q(y-\\hat y_q),(q-1)(y-\\hat y_q)\\big)',
        "language": 'python',
        "code": r"""from math import exp, sqrt

def sig(v):
    return 1 / (1 + exp(-v))

def elu(v):
    if v > 0:
        return v
    return exp(v) - 1

def mv(M, v):
    return [M[0][0] * v[0] + M[0][1] * v[1] + M[0][2] * v[2],
            M[1][0] * v[0] + M[1][1] * v[1] + M[1][2] * v[2],
            M[2][0] * v[0] + M[2][1] * v[1] + M[2][2] * v[2]]

# Gated residual network (Lim et al. 2021), width 3, one static context scalar.
a = [0.5, -1.2, 0.8]          # input vector (an embedded feature)
ctx = 1.0                     # static context, e.g. an encoded asset class
W3 = [0.2, -0.1, 0.3]
W2 = [[0.4, 0.1, -0.3], [-0.2, 0.5, 0.2], [0.3, -0.4, 0.6]]
b2 = [0.0, 0.1, -0.1]
W1 = [[0.5, -0.2, 0.1], [0.3, 0.4, -0.5], [-0.1, 0.2, 0.6]]
W4 = [[0.6, 0.0, 0.2], [-0.3, 0.5, 0.0], [0.1, 0.1, 0.4]]
W5 = [[0.7, 0.1, 0.0], [0.0, 0.8, -0.2], [0.2, 0.0, 0.5]]

z2 = mv(W2, a)
pre = [z2[0] + W3[0] * ctx + b2[0], z2[1] + W3[1] * ctx + b2[1], z2[2] + W3[2] * ctx + b2[2]]
eta2 = [elu(pre[0]), elu(pre[1]), elu(pre[2])]
eta1 = mv(W1, eta2)
gpre = mv(W4, eta1)
gate = [sig(gpre[0]), sig(gpre[1]), sig(gpre[2])]
val = mv(W5, eta1)
glu = [gate[0] * val[0], gate[1] * val[1], gate[2] * val[2]]
s = [a[0] + glu[0], a[1] + glu[1], a[2] + glu[2]]
m = (s[0] + s[1] + s[2]) / 3
var = ((s[0] - m) ** 2 + (s[1] - m) ** 2 + (s[2] - m) ** 2) / 3
den = sqrt(var + 0.00001)
out = [(s[0] - m) / den, (s[1] - m) / den, (s[2] - m) / den]
print("ELU layer eta2:", f"{eta2[0]:.4f}", f"{eta2[1]:.4f}", f"{eta2[2]:.4f}")
print("Linear layer eta1:", f"{eta1[0]:.4f}", f"{eta1[1]:.4f}", f"{eta1[2]:.4f}")
print("GLU gates:", f"{gate[0]:.4f}", f"{gate[1]:.4f}", f"{gate[2]:.4f}")
print("GLU output:", f"{glu[0]:.4f}", f"{glu[1]:.4f}", f"{glu[2]:.4f}")
print("Residual sum:", f"{s[0]:.4f}", f"{s[1]:.4f}", f"{s[2]:.4f}")
print("Residual mean and sd:", f"{m:.4f}", f"{sqrt(var):.4f}")
print("GRN output after LayerNorm:", f"{out[0]:.4f}", f"{out[1]:.4f}", f"{out[2]:.4f}")
ma = (a[0] + a[1] + a[2]) / 3
va = ((a[0] - ma) ** 2 + (a[1] - ma) ** 2 + (a[2] - ma) ** 2) / 3
dena = sqrt(va + 0.00001)
print("Closed-gate limit, LayerNorm of the input:", f"{(a[0] - ma) / dena:.4f}", f"{(a[1] - ma) / dena:.4f}", f"{(a[2] - ma) / dena:.4f}")

# Variable selection: softmax weights over three inputs, then a weighted sum.
lg = [1.2, -0.3, 0.4]        # selection logits: lagged return, realized volatility, day of week
xi = [0.9, -0.4, 0.2]        # each input after its own GRN (one dimension here)
top = max(lg[0], max(lg[1], lg[2]))
e0 = exp(lg[0] - top)
e1 = exp(lg[1] - top)
e2 = exp(lg[2] - top)
tot = e0 + e1 + e2
print("Selection weights:", f"{e0 / tot:.4f}", f"{e1 / tot:.4f}", f"{e2 / tot:.4f}")
print("Selected combination:", f"{(e0 * xi[0] + e1 * xi[1] + e2 * xi[2]) / tot:.4f}")

# Pinball loss for 8 synthetic days: realized next-day returns (percent) and 10/50/90% quantile forecasts.
y = [0.4, -1.1, 0.2, 1.6, -0.3, -2.0, 0.7, 0.1]
med = [0.1, 0.0, 0.1, 0.2, 0.0, -0.1, 0.1, 0.0]
half = [1.0, 1.0, 1.4, 1.4, 1.2, 1.6, 1.6, 1.2]

def pin(q, err):
    return max(q * err, (q - 1) * err)

def score(scale):
    l10 = 0.0
    l50 = 0.0
    l90 = 0.0
    inside = 0
    below = 0
    above = 0
    for t in range(8):
        lo = med[t] - scale * half[t]
        hi = med[t] + scale * half[t]
        l10 += pin(0.1, y[t] - lo)
        l50 += pin(0.5, y[t] - med[t])
        l90 += pin(0.9, y[t] - hi)
        if y[t] < lo:
            below += 1
        if y[t] > hi:
            above += 1
        if y[t] >= lo:
            if y[t] <= hi:
                inside += 1
    return [l10 / 8, l50 / 8, l90 / 8, (l10 + l50 + l90) / 8, inside, below, above]

r = score(1.0)
print("Mean pinball loss q=0.1:", f"{r[0]:.4f}")
print("Mean pinball loss q=0.5:", f"{r[1]:.4f}")
print("Mean pinball loss q=0.9:", f"{r[2]:.4f}")
print("Total pinball loss per day:", f"{r[3]:.4f}")
print("Days inside the 10-90 interval:", r[4])
print("Days below q=0.1 and above q=0.9:", r[5], r[6])
print("Coverage standard error at 80 percent, 8 days:", f"{sqrt(0.8 * 0.2 / 8):.4f}")
n = score(0.5)
print("Narrow forecast, mean pinball q=0.1:", f"{n[0]:.4f}")
print("Narrow forecast, mean pinball q=0.9:", f"{n[2]:.4f}")
print("Narrow forecast, total pinball loss per day:", f"{n[3]:.4f}")
print("Narrow forecast, days inside:", n[4])

# When the model fails: realized volatility (constructed, percent) declared as a known input.
# Backtest: each day's own value. Live: only the previous day's value exists at forecast time.
rv = [0.6, 1.3, 0.5, 1.5, 0.6, 2.2, 0.8, 0.5]
rv_prev = [0.7, 0.6, 1.3, 0.5, 1.5, 0.6, 2.2, 0.8]
z90 = 1.281552               # normal 90% quantile: q10 and q90 sit z90 volatility units from the median

def score_vol(vol):
    tot = 0.0
    inside = 0
    for t in range(8):
        lo = med[t] - z90 * vol[t]
        hi = med[t] + z90 * vol[t]
        tot += pin(0.1, y[t] - lo) + pin(0.5, y[t] - med[t]) + pin(0.9, y[t] - hi)
        if y[t] >= lo:
            if y[t] <= hi:
                inside += 1
    return [tot / 8, inside]

bt = score_vol(rv)
live = score_vol(rv_prev)
print("Normal 90 percent quantile z:", f"{z90:.4f}")
print("Leaky backtest, days inside:", bt[1])
print("Leaky backtest, total pinball loss per day:", f"{bt[0]:.4f}")
print("Live, days inside:", live[1])
print("Live, total pinball loss per day:", f"{live[0]:.4f}")
for t in range(8):
    if y[t] < med[t] - z90 * rv_prev[t]:
        print(f"Live miss below the 10% quantile, day {t + 1}:", f"{y[t]:.1f}")
    if y[t] > med[t] + z90 * rv_prev[t]:
        print(f"Live miss above the 90% quantile, day {t + 1}:", f"{y[t]:.1f}")""",
        "expected": None,
        "task": "Change Cedar's GRN input to a = (−0.3, 0.9, 0.4) and its static context to c = −1, keeping every weight. Compute η2, η1, the gates, the GLU output, the LayerNorm output and the closed-gate limit. Then compute the selection weights for logits 0.2, 1.0 and −0.5 with the same transformed inputs (0.9, −0.4, 0.2). Finally, score a wider quantile forecast on the eight days of the example, with every half-width multiplied by 1.5: report the mean pinball loss at q = 0.1 and q = 0.9, the total per day and the days inside the interval. Explain why the wider forecast covers more days yet scores worse than the original, and classify the three selection inputs (lagged return, realized volatility and day of week): which may be fed for future days as known inputs, and which stop at the forecast date as observed inputs.",
        "solution": 'With a = (−0.3, 0.9, 0.4) and c = −1, the ELU layer gives η2 = (−0.2953, 0.7900, −0.4566): the first pre-activation is 0.4(−0.3) + 0.1(0.9) − 0.3(0.4) − 0.2 = −0.35, which ELU maps to e^−0.35 − 1 = −0.2953. The linear layer gives η1 = (−0.3513, 0.4557, −0.0865), the gates are (0.4432, 0.5826, 0.4940), and the GLU output is (−0.0888, 0.2225, −0.0561). The residual sum is (−0.3888, 1.1225, 0.3439), and LayerNorm returns (−1.2122, 1.2369, −0.0247), against a closed-gate limit of (−1.2868, 1.1514, 0.1355). The selection weights for logits 0.2, 1.0 and −0.5 are 0.2687, 0.5979 and 0.1334, so realized volatility now dominates, and the combination is 0.2687(0.9) + 0.5979(−0.4) + 0.1334(0.2) = 0.0293. With half-widths multiplied by 1.5, all 8 days fall inside the interval, the mean pinball loss is 0.1850 at q = 0.1 and 0.2050 at q = 0.9, and the total is 0.7525 per day, against 0.6725 for the original forecast. The wider interval covers every day, but each day inside it still pays q or 1 − q times its distance from each quantile, and here the outer quantiles sit so far out that those charges exceed the savings from fewer misses; the pinball loss is minimized in expectation by the true quantiles, so it penalizes intervals that are too wide as well as too narrow. Eight days of 100% coverage against a nominal 80% is about 1.4 standard errors (0.2/0.1414) above target, so coverage alone again proves little. Day of week is a calendar fact, a known input that may be fed for every future day of the horizon. The lagged return and realized volatility are observed inputs: their values stop at the forecast date, and a point-in-time check has to show that every value used was available then.',
        "questions": [
            ("A model's 90% quantile forecast for tomorrow's return is 1.0%, and the realized return is −0.5%. What pinball loss does this forecast incur at q = 0.9?", '0.15', '1.35', '0.75', 'The error is y − ŷ = −0.5 − 1.0 = −1.5, below the forecast, so the loss is (1 − q) × 1.5 = 0.1 × 1.5 = 0.15. The figure 1.35 = 0.9 × 1.5 charges q for an outcome below the forecast, which reverses the asymmetry. The figure 0.75 = 0.5 × 1.5 is the median (q = 0.5) loss.'),
            ('On a Monday, a desk forecasts the next five trading days with a TFT. Which input may it feed as a known future input for those days?', 'An index rebalance date the exchange announced last month', 'An earnings date the company will first disclose on Wednesday', "Each day's volume, which the vendor files the next morning", "A known future input must be known on Monday for every day it is used. A rebalance date announced last month qualifies. An earnings date first disclosed on Wednesday was unknown on Monday, so feeding it for Monday's forecast leaks; it becomes a known input only for forecasts made after the announcement. Daily volume is an observed input, available only up to the forecast date."),
            ("In a gated residual network, the GLU's sigmoid gates are all close to 0 for some input a. What is the network's output close to?", 'LayerNorm(a): the nonlinear branch is skipped', 'Zero: the gate switches the whole block off', "LayerNorm of the ELU layer's output instead", "The output is LayerNorm(a + GLU(η1)). When the gates are near 0, GLU(η1) is near 0, so the output tends to LayerNorm(a): the input passes through, normalized. The gate scales only the branch, not the residual path, so the block does not output zero. The ELU layer's output enters only through the gated branch."),
            ('A variable-selection network assigns logits 1.5, 0.5 and 0.0 to three inputs. What weight does the first input receive?', '0.63', '0.75', '0.82', 'The weights are a softmax: e^1.5/(e^1.5 + e^0.5 + e^0) = 4.482/(4.482 + 1.649 + 1) = 0.63. The figure 0.75 = 1.5/(1.5 + 0.5 + 0) divides the raw logits by their sum. The figure 0.82 = σ(1.5) applies an independent sigmoid, which would not make the weights sum to one.'),
        ],
        "references": [
            ('Lim, Arık, Loeff & Pfister 2021 · Temporal Fusion Transformers for interpretable multi-horizon time series forecasting', 'https://doi.org/10.1016/j.ijforecast.2021.03.012'),
            ('Goodfellow, Bengio & Courville 2016 · Deep Learning', 'https://www.deeplearningbook.org/'),
        ],
        "terms": [
            ('Known future input', 'An input whose values for every day of the forecast horizon are known when the forecast is made, such as a published calendar; it is known only from the date its values were announced.'),
            ('Gated residual network', 'A block that adds a gated nonlinear transformation of its input back to the input and normalizes the sum, so the model can skip processing it does not need.'),
            ('Pinball loss', 'The loss for a quantile forecast: q per unit when the outcome is above the forecast and 1 − q per unit when it is below. The true quantile minimizes its expected value.'),
        ],
    },
    {
        "id": '32.6',
        "part": 2,
        "title": 'Self-supervised representations: contrastive losses, false negatives and probes',
        "objective": 'Compute an InfoNCE loss and its gradients by hand, show how an adjacent-day negative distorts it, evaluate a frozen encoder with a chronological linear probe and its standard error, and keep pretraining inside the training period.',
        "principle": r"""Labels in finance are scarce and noisy: one return per asset per day, most of it noise. Self-supervised learning trains an encoder on a **pretext task** built from unlabeled data, then reuses the encoder's representations for the task that matters, usually with a small model on top. Lesson 32.5 classified inputs by when they become known. Here the same discipline applies to an entire pretrained encoder.

**Pretext tasks.** Two families dominate.
- **Masked reconstruction** hides part of a window, such as some time steps or one channel, and trains the encoder to fill it in. Nie et al. (2023) applied PatchTST (Lesson 32.4) to self-supervised pretraining and report that masked pre-trained representations, fine-tuned, outperformed supervised training on large datasets.
- **Contrastive learning** creates two views of the same window, a **positive pair**, and trains the encoder so that the views are closer to each other than to other windows in the batch, the **negatives**.

**InfoNCE.** For an anchor with representation $z$, a positive $z^+$ and negatives $z^-_1,\dots,z^-_{N-1}$, with cosine similarity $s(\cdot,\cdot)$ and temperature $\tau$,
$$L=-\ln\frac{e^{s(z,z^+)/\tau}}{e^{s(z,z^+)/\tau}+\sum_{j}e^{s(z,z^-_j)/\tau}}.$$
It is a cross-entropy over $N$ candidates in which the correct class is the positive. Writing $p_+$ and $p_j$ for the softmax probabilities, the gradients with respect to the similarities are $(p_+-1)/\tau$ for the positive and $p_j/\tau$ for each negative: every negative is pushed away in proportion to how much probability it steals. Van den Oord et al. (2018) introduced a loss of this form in Contrastive Predictive Coding (CPC), with its own scoring function in place of the scaled cosine similarity; there an autoregressive model summarizes the past and the positive is a future sample in latent space. They derived, approximately, a lower bound on the mutual information between the context and a future sample, $I(x_{t+k};c_t)\ge\ln N-L_N$, and note that the approximation becomes more accurate as $N$ increases; a larger $N$ also allows a tighter bound. Contrastive learning on pairs of views reuses the same form, $I\ge\ln N-L$, for the information shared by anchor and positive. Chen et al. (2020) built SimCLR on the same loss with two augmented views per example and found that the composition of augmentations plays a critical role, that a learnable nonlinear projection head before the loss substantially improves the representation, and that contrastive learning benefits from larger batches and longer training. A small $\tau$ sharpens the softmax, so the hardest negatives receive almost all the gradient.

**TS2Vec.** Yue et al. (2022) proposed TS2Vec, which performs contrastive learning hierarchically over augmented context views, producing a representation for every time step. A representation of any sub-sequence is an aggregate over its time steps. The authors report that a linear regression trained on top of the learned representations outperformed earlier methods for forecasting, as well as strong results on classification and anomaly detection.

**Augmentations that are valid for prices.** An augmentation must change the view without changing what the representation is meant to capture, and it must not bring in information from after the window's last day. Small noise on returns, rescaling of magnitudes, masking a few days inside the window, and cropping inside the window are all candidates. A crop that extends past the window's last day reads the future. Reversing or shuffling time destroys the order that a forecaster needs.

**Temporal leakage in contrastive training.**
- **False negatives.** Adjacent days of the same asset share most of a rolling window, so their representations ought to be close. If the batch treats the neighbouring day as a negative, the loss pushes two near-identical days apart, and the gradient concentrates on exactly that pair. The remedy is to exclude negatives within a few days of the anchor, or to count them as positives.
- **Pretraining on the test period.** An unlabeled encoder trained on the full history has seen the test period's volatility regimes and correlations. The probe's test score then partly measures memory. Pretraining is a fitted transformation, so in a walk-forward design it is refit inside each training period, like the scaler of Lesson 7.8.

**Linear-probe evaluation.** The standard check on a representation, used by SimCLR, freezes the encoder and fits a linear classifier or regressor on top. For time series, the probe must be fitted on earlier days and scored on later ones, and with a few hundred test days the standard error of an accuracy near 50% is a few percentage points, comparable to the effects being measured.

**Evidence.** Synthetic and theoretical: the similarities, embeddings and labels are constructed, and the loss and its gradients follow exactly from the definitions; the mutual-information bound is the approximate result derived by van den Oord et al. (2018). The findings of Chen et al. (2020), Yue et al. (2022) and Nie et al. (2023) are empirical results on the benchmark datasets those authors used.""",
        "case": r"""Cedar's desk pretrains an encoder on synthetic three-asset return windows and inspects one anchor window.

**Step 1: a clean InfoNCE term.** The anchor's cosine similarity with its positive (another augmented view of the same window) is 0.8. Its three negatives, windows from other assets and distant dates, score 0.3, 0.1 and −0.2. At $\tau=0.1$ the logits are 8, 3, 1 and −2. The positive takes probability 0.9924, and the loss is $-\ln0.9924=0.0077$. The gradient on the positive similarity is $(0.9924-1)/0.1=-0.0764$, and on the first negative it is 0.0669. With $N=4$ candidates, the mutual-information bound reads $\ln4-0.0077=1.3786$ nats. The bound applies to the expected loss, so a single anchor only illustrates it, and it can never exceed $\ln4=1.3863$.

**Step 2: an adjacent-day negative.** Suppose the first negative is the same asset's window one day later, which shares 19 of 20 days with the anchor and scores 0.78. The positive's probability falls to 0.5495 and the loss jumps to 0.5987. The gradient on that negative is 4.4993, about 67 times the clean negative's 0.0669: training now concentrates on pushing apart two windows that should look alike. The bound falls to 0.7876 nats.

**Step 3: the remedy.** Exclude negatives within one day of the anchor. The two remaining negatives give a loss of 0.0010.

**Step 4: a linear probe, scored forward in time.** The frozen encoder maps twelve days to 2-dimensional embeddings, with labels for next-day up (1) or down (0). Days 1 to 8 train the probe and days 9 to 12 test it. The probe is the nearest-centroid rule, which is linear: the up-day centroid is $(0.7000,0.1500)$, the down-day centroid $(-0.3750,0.0750)$, so the weights are their difference, $(1.0750,0.0750)$, and the bias $-0.1831$ puts the boundary halfway between them. It classifies all 8 training days correctly. On the test days the scores are 0.1694, −0.3281, 0.4394 and −0.5981, giving predictions 1, 0, 1 and 0 against labels 0, 1, 1 and 0. Test accuracy is 0.5000.

**Step 5: what four test days can show.** The standard error of a 50% accuracy over 4 days is $\sqrt{0.5\times0.5/4}=0.2500$. The gap between 100% in training and 50% in testing is what an overfitted probe looks like, but 4 days cannot distinguish this probe from a coin, or from a good probe having a bad week. Real evaluations need hundreds of test days, and the standard error still has to be reported.""",
        "workflow": r"""**Tools.** The recipe below implements InfoNCE over a batch of two augmented views per day, excluding as negatives every row within `exclude` days of the anchor while keeping the positive. It runs as written with PyTorch 2.15.0 and numpy 2.5.5; printed values depend on the random number generators and the library versions:

```python
import torch
import torch.nn.functional as F

def info_nce(z, pos_idx, day, tau=0.1, exclude=2):
    # z: (N, D) embeddings; pos_idx[i]: row of i's positive view; day: (N,) calendar index of each row.
    z = F.normalize(z, dim=-1)
    logits = z @ z.T / tau                                 # cosine similarity over temperature
    near = (day[:, None] - day[None, :]).abs() <= exclude  # the anchor itself and nearby days
    keep = ~near
    keep[torch.arange(len(z)), pos_idx] = True             # the positive view always stays
    return F.cross_entropy(logits.masked_fill(~keep, float("-inf")), pos_idx)

torch.manual_seed(0)
n_days = 16
day = torch.arange(n_days).repeat(2)                       # two augmented views of each day
pos_idx = (torch.arange(2 * n_days) + n_days) % (2 * n_days)
z = torch.randn(2 * n_days, 8)                             # stand-in encoder outputs (synthetic)
print("loss, neighbours excluded:", round(info_nce(z, pos_idx, day).item(), 4))
print("loss, only the anchor excluded:", round(info_nce(z, pos_idx, day, exclude=0).item(), 4))
```

In a real pipeline `z` comes from the encoder applied to the two views, and the batch mixes assets as well as dates; the exclusion then compares dates within the same asset. For the probe, `sklearn.linear_model.LogisticRegression` on the frozen embeddings, with its regularization chosen on a validation block that follows the probe's training block, is the usual choice.

**Diagnostics.**
- Plot the similarity of each anchor to the same asset's windows at lags 1 to 20. If neighbouring days are as dissimilar as distant ones, false negatives are being pushed apart.
- Track the mean positive probability and the loss against the $\ln N$ ceiling. A loss near zero early in training often means the pretext task is too easy, for example because two views share an identifying artefact.
- Compare the probe with the same probe on raw features (lagged returns and volatilities) and with a randomly initialized frozen encoder. A pretrained encoder that does not beat both adds nothing.
- Report probe accuracy or loss with its standard error, on test days that follow the probe's training days.

**Failure modes.**
- Pretraining once on the full history, then running a walk-forward evaluation of the probe. Every fold's test period was in the pretraining set.
- Crops or masks that extend past the window's last day, or windows that straddle the start of the test period.
- Treating overlapping windows of the same asset as negatives.
- Choosing the pretext task, augmentations or temperature by looking at test-period probe scores.

**When the model fails.** Step 3's remedy assumed that only the adjacent day is a near-duplicate. With 20-day windows, the same asset's windows at lags 2 to 5 still share 18 to 15 of their 20 days, and a batch built from consecutive dates holds them too. Suppose they score 0.76, 0.74, 0.72 and 0.70 against the anchor, beside the clean negatives at 0.1 and −0.2, so the anchor faces 7 candidates. With Step 3's one-day exclusion, the positive's probability is 0.3292 and the loss is 1.1110. The four overlapping windows take 99.95% of the gradient that pushes negatives away; the lag-2 window alone receives 2.2070, against 0.0669 for a clean negative in Step 1. The bound is 0.8349 nats, well below its ceiling of 1.9459 for 7 candidates. The recipe's default, `exclude=2`, still leaves lags 3 to 5 and a loss of 0.8616. In this batch an exclusion of 5 days brings the loss back to Step 3's 0.0010; in general it must cover the whole overlap, 19 days for 20-day windows, because every lag up to 19 shares days with the anchor. The similarity-by-lag plot in the diagnostics above is the check: similarities close to the positive's at lags beyond the exclusion window mean the window is too short.

**What to report.** The pretraining period for each fold, the pretext task and augmentations, the negative-sampling rule with its exclusion window, the temperature and batch size, the probe's training and test periods, and probe metrics with standard errors beside the raw-feature and random-encoder baselines.""",
        "formula": 'L=-\\ln\\frac{e^{s(z,z^+)/\\tau}}{e^{s(z,z^+)/\\tau}+\\sum_{j}e^{s(z,z^-_j)/\\tau}},\\qquad \\frac{\\partial L}{\\partial s_+}=\\frac{p_+-1}{\\tau},\\qquad \\frac{\\partial L}{\\partial s_j}=\\frac{p_j}{\\tau},\\qquad I\\ge\\ln N-L',
        "language": 'python',
        "code": r"""from math import exp, log, sqrt

# InfoNCE for one anchor: cosine similarities to its positive and three negatives, temperature 0.1.
tau = 0.1
s_pos = 0.8
negs = [0.3, 0.1, -0.2]

def info_nce(sp, n0, n1, n2):
    top = max(sp, max(n0, max(n1, n2))) / tau
    ep = exp(sp / tau - top)
    e0 = exp(n0 / tau - top)
    e1 = exp(n1 / tau - top)
    e2 = exp(n2 / tau - top)
    z = ep + e0 + e1 + e2
    return [-log(ep / z), ep / z, e0 / z, e1 / z, e2 / z]

r = info_nce(s_pos, negs[0], negs[1], negs[2])
print("InfoNCE loss, clean negatives:", f"{r[0]:.4f}")
print("Probability on the positive:", f"{r[1]:.4f}")
print("Gradient on the positive similarity:", f"{(r[1] - 1) / tau:.4f}")
print("Gradient on the first negative:", f"{r[2] / tau:.4f}")
print("Mutual-information bound log(N) - loss, clean:", f"{log(4) - r[0]:.4f}")

# The first negative is really the anchor's neighbouring day: similarity 0.78.
f = info_nce(s_pos, 0.78, negs[1], negs[2])
print("InfoNCE loss, adjacent-day negative:", f"{f[0]:.4f}")
print("Probability on the positive, adjacent-day negative:", f"{f[1]:.4f}")
print("Gradient on the adjacent-day negative:", f"{f[2] / tau:.4f}")
print("Mutual-information bound, adjacent-day negative:", f"{log(4) - f[0]:.4f}")

# Remedy: drop negatives within one day of the anchor (two negatives remain).
top = s_pos / tau
ep = exp(s_pos / tau - top)
ez = ep + exp(negs[1] / tau - top) + exp(negs[2] / tau - top)
print("InfoNCE loss, neighbour excluded:", f"{-log(ep / ez):.4f}")

# Linear probe on frozen 2-D embeddings: 8 training days, then 4 later test days.
emb_x = [0.9, -0.6, 0.7, -0.2, 0.4, 0.1, 0.8, -0.8, 0.3, -0.1, 0.6, -0.4]
emb_y = [0.2, 0.3, 0.5, -0.4, -0.1, 0.6, 0.0, -0.2, 0.4, -0.5, -0.3, 0.2]
lab = [1, 0, 1, 0, 1, 0, 1, 0, 0, 1, 1, 0]
sx1 = 0.0
sy1 = 0.0
n1 = 0
sx0 = 0.0
sy0 = 0.0
n0 = 0
for t in range(8):
    if lab[t] == 1:
        sx1 += emb_x[t]
        sy1 += emb_y[t]
        n1 += 1
    else:
        sx0 += emb_x[t]
        sy0 += emb_y[t]
        n0 += 1
mx1 = sx1 / n1
my1 = sy1 / n1
mx0 = sx0 / n0
my0 = sy0 / n0
wx = mx1 - mx0
wy = my1 - my0
b = -(wx * (mx1 + mx0) + wy * (my1 + my0)) / 2
print("Up-day centroid:", f"{mx1:.4f}", f"{my1:.4f}")
print("Down-day centroid:", f"{mx0:.4f}", f"{my0:.4f}")
print("Probe weights and bias:", f"{wx:.4f}", f"{wy:.4f}", f"{b:.4f}")
ok_tr = 0
for t in range(8):
    pred = 0
    if wx * emb_x[t] + wy * emb_y[t] + b > 0:
        pred = 1
    if pred == lab[t]:
        ok_tr += 1
ok_te = 0
for t in range(8, 12):
    pred = 0
    sc = wx * emb_x[t] + wy * emb_y[t] + b
    if sc > 0:
        pred = 1
    if pred == lab[t]:
        ok_te += 1
    print(f"Test day {t + 1} score and prediction:", f"{sc:.4f}", pred)
acc = ok_te / 4
print("Training accuracy:", f"{ok_tr / 8:.4f}")
print("Test accuracy:", f"{acc:.4f}")
print("Test accuracy standard error:", f"{sqrt(acc * (1 - acc) / 4):.4f}")

# When the model fails: the same asset's windows at lags 2 to 5 also sit in the batch.
# Step 3's one-day exclusion keeps them as negatives beside the two clean ones.
lagged = [0.76, 0.74, 0.72, 0.70]
top2 = s_pos / tau
ep2 = exp(s_pos / tau - top2)
el = 0.0
for sl in lagged:
    el += exp(sl / tau - top2)
el35 = el - exp(lagged[0] / tau - top2)
ec = exp(negs[1] / tau - top2) + exp(negs[2] / tau - top2)
zz = ep2 + el + ec
print("Candidates with lags 2 to 5 in the batch:", 1 + len(lagged) + 2)
print("Probability on the positive, lags 2 to 5 kept:", f"{ep2 / zz:.4f}")
print("InfoNCE loss, lags 2 to 5 kept:", f"{-log(ep2 / zz):.4f}")
print("Share of negative gradient on lags 2 to 5 percent:", f"{el / (el + ec) * 100:.2f}")
print("Gradient on the lag-2 negative:", f"{exp(lagged[0] / tau - top2) / zz / tau:.4f}")
print("Mutual-information bound, lags 2 to 5 kept:", f"{log(7) + log(ep2 / zz):.4f}")
print("Bound ceiling with 7 candidates:", f"{log(7):.4f}")
print("InfoNCE loss, lags 3 to 5 kept:", f"{-log(ep2 / (ep2 + el35 + ec)):.4f}")""",
        "expected": None,
        "task": "Raise the temperature to τ = 0.5 and keep the similarities of the example (positive 0.8; negatives 0.3, 0.1 and −0.2; adjacent-day negative 0.78). Compute the clean loss, the positive's probability, the gradient on the first negative, the loss and gradient with the adjacent-day negative, and the loss with the neighbour excluded. Then keep the probe trained on days 1 to 8 and score it on four new later days with embeddings (0.5, 0.1), (−0.3, 0.4), (0.2, −0.6) and (−0.7, −0.1) and labels 1, 0, 0 and 0. Report the scores, the test accuracy and its plug-in standard error. Explain how the temperature changed the damage done by the adjacent-day negative, and why a perfect score on four days is weak evidence.",
        "solution": "At τ = 0.5 the logits are 1.6, 0.6, 0.2 and −0.4. The positive's probability is 0.5715, the clean loss is −ln 0.5715 = 0.5595, and the gradient on the first negative is 0.4205. With the adjacent-day negative (logit 1.56), the positive's probability falls to 0.4269 and the loss rises to 0.8513; the gradient on that negative is 0.8202, about twice the clean negative's 0.4205, against 67 times at τ = 0.1. Excluding the neighbour gives a loss of 0.3235. The probe's weights are unchanged, (1.0750, 0.0750) with bias −0.1831, and the four new scores are 0.3619, −0.4756, −0.0131 and −0.9431, giving predictions 1, 0, 0 and 0, all correct: test accuracy 1.0000 with a plug-in standard error of √(1 × 0/4) = 0. A higher temperature flattens the softmax, so the gradient is spread across all negatives instead of concentrating on the hardest one; the false negative still raises the loss and is still pushed away, but it no longer dominates training. Low temperatures make contrastive learning sharper and false negatives more damaging. Four correct days out of four is weak evidence because a coin would do it with probability 0.5^4 = 6.25%, and the plug-in standard error of zero is an artefact of the formula at 0% or 100%, not a claim of certainty; an interval such as Wilson's, or simply more test days, is needed.",
        "questions": [
            ("An anchor's cosine similarity to its positive is 0.6, and to its two negatives 0.2 and 0.0. What is the InfoNCE loss at temperature τ = 0.2?", '0.170', '0.797', '1.033', 'Dividing by τ gives logits 3, 1 and 0, so the loss is −ln(e^3/(e^3 + e^1 + e^0)) = −ln(20.09/23.80) = 0.170. The figure 0.797 = −ln(e^0.6/(e^0.6 + e^0.2 + 1)) ignores the temperature. The figure 1.033 multiplies the similarities by τ instead of dividing (logits 0.12, 0.04 and 0).'),
            ('A contrastive pretext task builds views from 20-day return windows that end on day t. Which augmentation brings information from after day t into the view?', 'A crop that extends the window a few days past day t', 'Small random noise added to each return in the window', 'Masking two randomly chosen days inside the window', "The view may contain only data up to the window's last day. A crop that runs past day t adds future returns to the input, so representations learned from it can encode what happened next. Small noise and masking change values within the window and add no later information."),
            ("In a batch, each anchor has one positive and 15 negatives, and the average InfoNCE loss is 1.2 nats. Using the bound in CPC's form, what lower bound on the mutual information between anchor and positive does this give?", '1.57 nats', '1.51 nats', '3.97 nats', 'The bound is I ≥ ln N − L with N = 16 candidates (one positive and 15 negatives): ln 16 − 1.2 = 2.773 − 1.2 = 1.57 nats. The figure 1.51 = ln 15 − 1.2 counts only the negatives. The figure 3.97 = ln 16 + 1.2 adds the loss instead of subtracting it.'),
            ('An encoder is pretrained self-supervised on unlabeled returns for 2010–2024. A linear probe on its frozen outputs is then trained on 2010–2019 and tested on 2020–2024. What is wrong with this evaluation?', 'The encoder saw the test years; pretrain it on 2010–2019 only', 'Nothing: pretraining used no labels, so it cannot leak', 'The probe should also train on 2020–2024, as the encoder did', "Pretraining is a fitted transformation. An encoder trained on 2010–2024 has learned the test period's volatility regimes and correlations, so the probe's test score partly measures memory of the test years. Having no labels does not prevent that, because the leak is in the inputs. Training the probe on the test years would remove the test altogether."),
        ],
        "references": [
            ('van den Oord, Li & Vinyals 2018 · Representation Learning with Contrastive Predictive Coding', 'https://arxiv.org/abs/1807.03748'),
            ('Chen, Kornblith, Norouzi & Hinton 2020 · A Simple Framework for Contrastive Learning of Visual Representations (SimCLR)', 'https://arxiv.org/abs/2002.05709'),
            ('Yue et al. 2022 · TS2Vec: Towards Universal Representation of Time Series', 'https://arxiv.org/abs/2106.10466'),
            ('Nie et al. 2023 · A Time Series is Worth 64 Words: Long-term Forecasting with Transformers (PatchTST)', 'https://arxiv.org/abs/2211.14730'),
        ],
        "terms": [
            ('InfoNCE', "A contrastive loss that is the cross-entropy of picking an anchor's positive out of a set of candidates, using similarities divided by a temperature."),
            ('False negative', "A sample treated as a negative that should be similar to the anchor, such as the same asset's window one day later; the loss then pushes apart representations that belong together."),
            ('Linear probe', 'A linear model fitted on frozen representations to measure how much task-relevant information they contain; for time series it is fitted on earlier days and scored on later ones.'),
        ],
    },
    {
        "id": '32.7',
        "part": 2,
        "title": 'Ensembles and uncertainty: deep ensembles, MC dropout and conformal intervals',
        "objective": "Split an ensemble's predictive variance into aleatoric and epistemic parts, compute an MC-dropout variance exactly for a small network, build a split-conformal interval with the finite-sample rank, and judge its coverage against sampling error and non-exchangeable data.",
        "principle": r"""Lesson 32.5 scored quantile forecasts with the pinball loss. This lesson asks where a network's uncertainty comes from, how ensembles and dropout estimate it, and how split conformal prediction wraps any point forecast in an interval with a finite-sample guarantee, under an assumption that market data often break.

**Two kinds of uncertainty.** **Aleatoric** uncertainty is noise in the outcome that no model could remove given the inputs: tomorrow's return has a spread even under a perfect model. **Epistemic** uncertainty is uncertainty about the model itself: different fits to the same data disagree, especially far from the training data. For daily returns the first is large. The second is what flags a model being used outside its experience.

**Deep ensembles.** Lakshminarayanan et al. (2017) proposed training $M$ networks from different random initializations, each predicting a mean $\mu_i$ and a variance $\sigma_i^2$ under a Gaussian negative log-likelihood, optionally with adversarial training, and combining them as a uniform mixture. The authors report uncertainty estimates as good as or better than approximate Bayesian neural networks, and higher uncertainty on out-of-distribution examples. The mixture's mean and variance follow from the law of total variance:
$$\mu_*=\frac1M\sum_i\mu_i,\qquad \sigma_*^2=\underbrace{\frac1M\sum_i\sigma_i^2}_{\text{aleatoric}}+\underbrace{\frac1M\sum_i\mu_i^2-\mu_*^2}_{\text{epistemic}}.$$
The epistemic term is the population variance of the member means, with divisor $M$, because each mixture weight is exactly $M^{-1}$. With five members it is itself a noisy estimate, so a small epistemic share means "the members agree", not "the model is right".

**MC dropout.** Gal and Ghahramani (2016) cast dropout training as approximate Bayesian inference in deep Gaussian processes. In practice, dropout is kept on at prediction time, the network is run $T$ times with fresh masks, and the spread of the outputs estimates model uncertainty. For a last layer $\hat y=c+\sum_jm_ja_j/(1-p)$ with independent masks $m_j\sim\text{Bernoulli}(1-p)$, the mean over masks equals the deterministic output and the variance is
$$\operatorname{Var}(\hat y)=\frac{p}{1-p}\sum_ja_j^2.$$
This spread describes the model only; observation noise has to be added separately, for example from a predicted variance.

**Split conformal prediction.** Angelopoulos and Bates give a practical introduction. Fit the model on a training block. On a separate **calibration** block of $n$ points, compute scores $s_i=|y_i-\hat y_i|$. Let $\hat q$ be the $k$-th smallest score, with
$$k=\big\lceil (n+1)(1-\alpha)\big\rceil .$$
The interval for a new point is $\hat y\pm\hat q$. If the calibration scores and the new point's score are **exchangeable**, meaning that their joint distribution does not change when they are reordered, then the interval covers with probability at least $1-\alpha$. With distinct scores the coverage is exactly $k/(n+1)$. The $+1$ matters: the naive rank $\lceil n(1-\alpha)\rceil$ can fall short of the target. If $k>n$, the interval is unbounded: ten calibration points cannot support a 95% interval. The guarantee is marginal, averaged over calibration sets and test points, so any single test window can miss by sampling error alone. Over $m$ test points the binomial standard error of the coverage rate is $\sqrt{(1-\alpha)\alpha/m}$. It understates the spread, because every test point shares one $\hat q$. Given the calibration set, the coverage is itself random: with distinct scores from a continuous distribution it follows a Beta distribution with parameters $k$ and $n+1-k$, whose variance is $k(n+1-k)/\big((n+1)^2(n+2)\big)$.

**Exchangeability and market data.** Volatility clusters and regimes change, so residuals from a calm calibration block are not exchangeable with residuals from a turbulent test block. Coverage then falls without any coding error. In a chronological design, the calibration block comes after the training block and before the test block, never interleaved with either. Remedies keep the method but change the score or the data:
- divide the score by a volatility forecast, $s_i=|y_i-\hat y_i|/\hat\sigma_i$, and multiply $\hat q$ back by the new day's $\hat\sigma$;
- recalibrate on a recent rolling window;
- weight recent calibration points more heavily;
- adjust $\alpha$ online from observed misses.

Angelopoulos and Bates discuss the first three, a normalized score, a recent window and weights on recent points, among their extensions for distribution shift and time series. The fourth is the adaptive conformal inference of Gibbs and Candès (2021), who treat the shift as a single parameter re-estimated over time and prove that it achieves the target coverage frequency over long time intervals, whatever the data-generating process. The guarantee of the plain method does not carry over unchanged, so each remedy has to be judged by its own coverage record.

**Cost.** An ensemble of $M$ networks costs $M$ times the training and inference. MC dropout costs $T$ forward passes per prediction but one training run. Split conformal costs a calibration block, which is data the model cannot train on.

**Evidence.** Synthetic and theoretical: the member forecasts, residuals and network inputs are constructed, and the mixture variance, the MC-dropout variance with its ceiling and the conformal coverage $k/(n+1)$ are exact results under the stated assumptions. The comparisons of Lakshminarayanan et al. (2017) are empirical results on the datasets those authors used.""",
        "case": r"""Cedar's desk forecasts tomorrow's return of one asset, in percent, with five networks trained from different seeds.

**Step 1: the ensemble's variance.** The members predict means 0.20, 0.05, 0.30, −0.10 and 0.15, and variances 1.10, 0.90, 1.30, 1.00 and 1.20. The mixture mean is 0.1200. The aleatoric part, the mean of the variances, is 1.1000. The epistemic part, the population variance of the means, is 0.0186. The total is 1.1186, a predictive standard deviation of 1.0576%. Only 1.66% of the variance is disagreement between members; the rest is noise every member expects.

**Step 2: MC dropout, computed exactly.** Take the network of Lesson 32.1, whose hidden units contribute $a_1=0.7\times0.616909$ and $a_2=-0.5\times(-0.345214)$ to the output, with bias $c=0.05$. With drop rate $p=0.5$ and survivors scaled by 2, the four equally likely masks give outputs 0.0500, 0.9137, 0.3952 and 1.2589. Their mean is 0.6544, the deterministic output of Lesson 32.1. Their variance is 0.216276, which equals $\tfrac{0.5}{0.5}(a_1^2+a_2^2)=0.216276$, as the formula predicts.

**Step 3: a split-conformal interval.** Ten absolute residuals from a calibration block that follows training and precedes the test are 0.42, 1.35, 0.18, 0.77, 2.10, 0.95, 0.31, 1.62, 0.58 and 1.08. For an 80% interval, $k=\lceil 11\times0.8\rceil=\lceil 8.8\rceil=9$, so $\hat q$ is the 9th smallest residual, 1.62. The interval is the forecast $\pm1.62$ percentage points, and under exchangeability its coverage is $9/11=81.82\%$. The naive rank, $\lceil 10\times0.8\rceil=8$, would give $\hat q=1.35$ and coverage $8/11=72.73\%$, short of the target.

**Step 4: coverage on ten later days.** The test days' absolute residuals are 0.35, 0.90, 1.70, 0.55, 2.40, 1.10, 0.20, 1.95, 0.80 and 1.30. Seven of ten fall within 1.62. The standard error of an 80% rate over 10 days is $\sqrt{0.8\times0.2/10}=0.1265$, so 70% is 0.79 standard errors below target: consistent with a correct interval.

**Step 5: a volatility rise.** If every test residual were 1.5 times larger, as in a volatility spike, only 5 of 10 days would be covered, 2.37 binomial standard errors below target. That is a warning sign, but the binomial standard error leaves out the calibration set's own randomness. With $k=9$ and $n=10$ the conditional coverage has standard deviation 0.1113, and by the law of total variance the coverage observed over 10 days has standard deviation 0.1613 around the exact 81.82%; 5 of 10 is 1.97 of those below it. Ten days of clustered volatility are also not 10 independent trials, so even that understates the uncertainty. The fix is not a smaller $\alpha$ (a higher nominal level), which widens the interval in calm and volatile weeks alike, but a score that scales with volatility, or a calibration window that tracks it.""",
        "workflow": r"""**Tools.** The recipe trains a five-member deep ensemble with `nn.GaussianNLLLoss`, splits its variance, samples MC dropout with only the dropout layers in training mode, and builds a split-conformal interval on a calibration block that follows the training block. It runs as written with PyTorch 2.15.0 and numpy 2.5.5; printed values depend on the random number generators and the library versions:

```python
import numpy as np
import torch
from torch import nn

torch.manual_seed(0)
n = 600
x = torch.randn(n, 3)                                    # synthetic features, rows in date order
y = 0.1 * x[:, :1] + (0.5 + 0.5 * x[:, 1:2].abs()) * torch.randn(n, 1)
tr, cal, te = slice(0, 400), slice(400, 500), slice(500, 600)   # train, calibrate, test

def member(seed):
    torch.manual_seed(seed)
    net = nn.Sequential(nn.Linear(3, 16), nn.ReLU(), nn.Dropout(0.1), nn.Linear(16, 2))
    opt = torch.optim.Adam(net.parameters(), lr=1e-2)
    nll = nn.GaussianNLLLoss()
    for _ in range(300):
        opt.zero_grad()
        out = net(x[tr])
        loss = nll(out[:, :1], y[tr], nn.functional.softplus(out[:, 1:]) + 1e-4)
        loss.backward()
        opt.step()
    return net.eval()

nets = [member(s) for s in range(5)]                     # deep ensemble: five seeds
with torch.no_grad():
    outs = [net(x) for net in nets]
mu = torch.stack([o[:, 0] for o in outs])                # (5, n) member means
var = torch.stack([nn.functional.softplus(o[:, 1]) + 1e-4 for o in outs])
aleatoric, epistemic = var.mean(0), mu.var(0, unbiased=False)
print("mean aleatoric / epistemic variance:", round(aleatoric.mean().item(), 4), round(epistemic.mean().item(), 4))

net = nets[0]                                            # MC dropout: only Dropout layers in train mode
for m in net.modules():
    if isinstance(m, nn.Dropout):
        m.train()
with torch.no_grad():
    draws = torch.stack([net(x[te])[:, 0] for _ in range(50)])
print("MC-dropout mean predictive sd of the mean:", round(draws.std(0).mean().item(), 4))

center = mu.mean(0).numpy()                              # split conformal on the later calibration block
scores = np.abs(y[cal, 0].numpy() - center[cal])
alpha = 0.2
k = int(np.ceil((len(scores) + 1) * (1 - alpha)))
qhat = np.sort(scores)[k - 1]
covered = np.abs(y[te, 0].numpy() - center[te]) <= qhat
print("q-hat:", round(float(qhat), 4), "test coverage:", round(covered.mean(), 3),
      "binomial s.e.:", round(float(np.sqrt(0.8 * 0.2 / covered.size)), 3))
```

Calling `model.train()` before MC sampling would also switch BatchNorm layers to batch statistics, which changes the model; switch only the dropout modules. `mu.var(0, unbiased=False)` uses the divisor $M$ that the mixture formula needs.

**Diagnostics.**
- Plot the epistemic share over time. A rise flags inputs unlike the training data, a reason to cut position size or abstain, even when the point forecast looks ordinary.
- Report conformal coverage by calendar block (month or quarter), each with its standard error, not one pooled number.
- Check the conditional coverage that matters: coverage on high-volatility days separately from calm days.
- Rerun the ensemble with a different set of seeds. If the epistemic estimate moves a lot, five members are too few to measure it.

**Failure modes.**
- Calibrating the conformal quantile on training residuals, which are too small because the model fitted them.
- A calibration block drawn at random from the whole history, which mixes future regimes into today's interval.
- Treating a small epistemic share as proof that the model is right; agreement among members trained on the same data is not validation.
- Using the naive rank, or an $\alpha$ so small that $k>n$, where the honest interval is unbounded.

**When the model fails.** MC dropout is meant to flag inputs unlike the training data, but with bounded activations its spread has a ceiling. Feed Lesson 32.1's network the unscaled volatility input of its Step 6, 25 instead of a z-score. Both tanh units saturate, the hidden contributions become −0.7000 and −0.5000, and the deterministic output is −1.1500. The MC-dropout variance is 0.740000, a standard deviation of 0.8602 and only 3.42 times the in-range variance of Step 2. Double the input to 50 and the variance is still 0.740000: since $\lvert\tanh\rvert\le1$, it can never exceed $\tfrac{p}{1-p}(v_1^2+v_2^2)=0.740000$, however far the input moves. A desk reading the spread would see a forecast of a fall of 1.15 training standard deviations with moderate uncertainty, produced by a scaling error. The ceiling comes from the bounded activations in the layer that dropout acts on; with ReLU units the contributions grow with the input, and this particular ceiling does not apply. The first diagnostic above watches for a rise in model uncertainty, and here the dropout measure of it rises by a factor of only 3.42. A direct check of each input against its training range flags the day outright, since 25 lies far outside the z-scores seen in training.

**What to report.** The number of members and seeds, aleatoric and epistemic variances over time, the MC-dropout rate and number of passes, the calibration block's dates, the conformal rank and $\hat q$, and coverage by block with standard errors, split by volatility regime.""",
        "formula": '\\sigma_*^2=\\frac1M\\sum_{i}\\sigma_i^2+\\Big(\\frac1M\\sum_{i}\\mu_i^2-\\mu_*^2\\Big),\\qquad \\hat q=s_{(k)},\\ \\ k=\\big\\lceil (n+1)(1-\\alpha)\\big\\rceil,\\qquad P\\big(|Y-\\hat y|\\le\\hat q\\big)\\ge1-\\alpha',
        "language": 'python',
        "code": r"""from math import sqrt, ceil

# Deep ensemble: five members' predictive means and variances for tomorrow's return (percent).
mu = [0.20, 0.05, 0.30, -0.10, 0.15]
var = [1.10, 0.90, 1.30, 1.00, 1.20]
m = sum(mu) / 5
alea = sum(var) / 5
second = 0.0
for i in range(5):
    second += (var[i] + mu[i] * mu[i]) / 5
total = second - m * m
epi = total - alea
print("Mixture mean:", f"{m:.4f}")
print("Aleatoric variance (mean of member variances):", f"{alea:.4f}")
print("Epistemic variance (spread of member means):", f"{epi:.4f}")
print("Total predictive variance:", f"{total:.4f}")
print("Epistemic share percent:", f"{epi / total * 100:.2f}")
print("Total predictive sd:", f"{sqrt(total):.4f}")

# MC dropout, exactly: two hidden contributions a_j = v_j h_j from Lesson 32.1, drop rate 0.5,
# inverted dropout (survivors scaled by 2). Enumerate the four equally likely masks.
a1 = 0.7 * 0.616909
a2 = -0.5 * -0.345214
c = 0.05
outs = [c, c + 2 * a1, c + 2 * a2, c + 2 * a1 + 2 * a2]
mc_mean = sum(outs) / 4
mc_var = 0.0
for o in outs:
    mc_var += (o - mc_mean) ** 2 / 4
print("MC-dropout outputs:", f"{outs[0]:.4f}", f"{outs[1]:.4f}", f"{outs[2]:.4f}", f"{outs[3]:.4f}")
print("MC-dropout mean:", f"{mc_mean:.4f}")
print("MC-dropout variance:", f"{mc_var:.6f}")
print("Formula p/(1-p) times sum of squared contributions:", f"{(0.5 / 0.5) * (a1 * a1 + a2 * a2):.6f}")

# Split conformal: 10 absolute residuals from a calibration block that follows training and precedes the test.
cal = [0.42, 1.35, 0.18, 0.77, 2.10, 0.95, 0.31, 1.62, 0.58, 1.08]
n = 10
alpha = 0.2

def kth_smallest(xs, k):
    # The value with exactly k - 1 smaller values (residuals are distinct).
    out = 0.0
    for i in range(len(xs)):
        below = 0
        for j in range(len(xs)):
            if xs[j] < xs[i]:
                below += 1
        if below == k - 1:
            out = xs[i]
    return out

k = int(ceil((n + 1) * (1 - alpha)))
qhat = kth_smallest(cal, k)
k_naive = int(ceil(n * (1 - alpha)))
q_naive = kth_smallest(cal, k_naive)
print("Conformal rank k:", k)
print("Conformal quantile q-hat:", f"{qhat:.2f}")
print("Naive rank and quantile:", k_naive, f"{q_naive:.2f}")
print("Exact coverage k/(n+1) percent:", f"{k / (n + 1) * 100:.2f}")
print("Naive rule coverage percent:", f"{k_naive / (n + 1) * 100:.2f}")

# Coverage on 10 later test days (absolute residuals), then with volatility 1.5 times higher.
test = [0.35, 0.90, 1.70, 0.55, 2.40, 1.10, 0.20, 1.95, 0.80, 1.30]
inside = 0
inside_hv = 0
for t in range(10):
    if test[t] <= qhat:
        inside += 1
    if 1.5 * test[t] <= qhat:
        inside_hv += 1
se = sqrt(0.8 * 0.2 / 10)
print("Test days covered:", inside)
print("Coverage standard error at 80 percent, 10 days:", f"{se:.4f}")
print("Coverage gap in standard errors:", f"{(inside / 10 - 0.8) / se:.2f}")
print("Days covered after a volatility rise:", inside_hv)
print("Gap after the rise in standard errors:", f"{(inside_hv / 10 - 0.8) / se:.2f}")

# The calibration set's own randomness: conditional coverage is Beta(k, n + 1 - k).
bm = k / (n + 1)
bv = k * (n + 1 - k) / ((n + 1) ** 2 * (n + 2))
tot_sd = sqrt((bm - bv - bm * bm) / 10 + bv)
print("Calibration-set coverage sd, Beta(k, n+1-k):", f"{sqrt(bv):.4f}")
print("Coverage sd over 10 days, both sources:", f"{tot_sd:.4f}")
print("Gap after the rise, both sources:", f"{(inside_hv / 10 - bm) / tot_sd:.2f}")

# When the model fails: MC dropout on Lesson 32.1's network when the volatility input arrives unscaled.
# Its hidden units are tanh, so each contribution v_j h_j is bounded by |v_j|.
from math import exp

def tanh(a):
    e2 = exp(2 * a)
    return (e2 - 1) / (e2 + 1)

def mc_far(x2):
    c1 = 0.7 * tanh(0.4 * 0.8 - 0.6 * x2 + 0.1)
    c2 = -0.5 * tanh(0.3 * 0.8 + 0.8 * x2 - 0.2)
    return [c1, c2, 0.05 + c1 + c2, (0.5 / 0.5) * (c1 * c1 + c2 * c2)]

f25 = mc_far(25.0)
f50 = mc_far(50.0)
print("Unscaled input 25, hidden contribution 1:", f"{f25[0]:.4f}")
print("Unscaled input 25, hidden contribution 2:", f"{f25[1]:.4f}")
print("Unscaled input 25, deterministic output:", f"{f25[2]:.4f}")
print("Unscaled input 25, MC-dropout variance:", f"{f25[3]:.6f}")
print("Unscaled input 25, MC-dropout sd:", f"{sqrt(f25[3]):.4f}")
print("Unscaled input 50, MC-dropout variance:", f"{f50[3]:.6f}")
print("Variance ceiling p/(1-p) times (v1^2 + v2^2):", f"{(0.5 / 0.5) * (0.7 * 0.7 + 0.5 * 0.5):.6f}")
print("Ratio to the in-range MC-dropout variance:", f"{f25[3] / mc_var:.2f}")""",
        "expected": None,
        "task": "Cedar's five members now disagree more: their means are 0.6, −0.4, 0.3, 0.9 and −0.2, with the same variances (1.10, 0.90, 1.30, 1.00, 1.20). Compute the mixture mean, the aleatoric and epistemic variances, the epistemic share and the predictive standard deviation. Then build a 90% split-conformal interval from the example's ten calibration residuals: give k, q-hat, the naive rank's quantile, and the exact coverage of each rule. Score it on the ten test residuals of the example, and again with every test residual multiplied by 1.5, reporting each gap from 90% in binomial standard errors. Finally, say what happens to the interval at α = 0.05, and explain why the volatility rise breaks coverage although the conformal guarantee holds for any model.",
        "solution": 'The mixture mean is (0.6 − 0.4 + 0.3 + 0.9 − 0.2)/5 = 0.2400. The aleatoric variance is still 1.1000. The epistemic variance is the population variance of the means, (0.36 + 0.16 + 0.09 + 0.81 + 0.04)/5 − 0.24² = 0.292 − 0.0576 = 0.2344, so the total is 1.3344, the predictive standard deviation 1.1552, and the epistemic share 17.57%, ten times larger than before. For α = 0.1, k = ⌈11 × 0.9⌉ = ⌈9.9⌉ = 10, so q-hat is the largest residual, 2.10, with exact coverage 10/11 = 90.91%. The naive rank ⌈10 × 0.9⌉ = 9 gives 1.62 and coverage 9/11 = 81.82%, well short of 90%. On the ten test days, 9 residuals are within 2.10 (only 2.40 is outside): 90%, a gap of 0.00 standard errors (the standard error at 90% over 10 days is √(0.9 × 0.1/10) = 0.0949). After multiplying by 1.5, 7 of 10 are covered (2.55, 3.60 and 2.925 exceed 2.10), a gap of (0.7 − 0.9)/0.0949 = −2.11 standard errors. At α = 0.05, k = ⌈11 × 0.95⌉ = ⌈10.45⌉ = 11, which exceeds n = 10, so the interval is unbounded: ten calibration points cannot support a 95% interval. The guarantee holds for any model only when the calibration scores and the new score are exchangeable. A volatility rise makes the test residuals systematically larger than the calibration residuals, so the test scores are not draws from the same distribution and the rank argument fails; a volatility-scaled score or a recalibration window that tracks the regime addresses this, and its coverage has to be checked again.',
        "questions": [
            ('Three ensemble members predict means 0.1, 0.3 and −0.1 and variances 0.8, 1.0 and 0.9. What is the variance of their uniform mixture?', '0.927', '0.900', '0.940', 'The aleatoric part is the mean variance, 0.9. The epistemic part is the population variance of the means around their average of 0.1: (0² + 0.2² + 0.2²)/3 = 0.0267. The total is 0.927. The figure 0.900 leaves out the disagreement between members. The figure 0.940 divides the spread of the means by M − 1 = 2, but the mixture weights are exactly 1/3, so the divisor is M.'),
            ('A split-conformal 90% interval uses 24 calibration residuals. Which order statistic of the residuals is q-hat?', 'The 23rd smallest', 'The 22nd smallest', 'The 24th smallest', 'The rank is ⌈(n + 1)(1 − α)⌉ = ⌈25 × 0.9⌉ = ⌈22.5⌉ = 23, which gives coverage 23/25 = 92% under exchangeability. The 22nd, from the naive ⌈24 × 0.9⌉ = 22, gives 22/25 = 88%, below the target. The 24th, the largest, gives 24/25 = 96%: valid but wider than needed.'),
            ('An 80% split-conformal interval was calibrated on residuals from a calm quarter. Over the next 60 trading days, which were volatile, it covered 36 days (60%). Which explanation fits best?', 'The residuals are not exchangeable across the regime change', 'The rank ⌈(n + 1)(1 − α)⌉ made the interval too conservative', 'Coverage of 60% over 60 days is within sampling error of 80%', 'The standard error of an 80% rate over 60 days is √(0.8 × 0.2/60) = 0.052, so 60% is 3.9 standard errors below target, too far for chance even allowing for some dependence. A conservative rank would raise coverage, not lower it. Calm-period residuals understate volatile-period errors, so the exchangeability the guarantee needs fails.'),
            ('A PyTorch model contains BatchNorm and Dropout layers. To draw MC-dropout samples at prediction time, which layers should be in training mode?', 'Only the Dropout layers; BatchNorm stays in eval mode', 'All layers, by calling model.train() before sampling', 'None, since dropout at inference only rescales outputs', "MC dropout needs fresh dropout masks on each pass, so the Dropout modules must be in training mode. model.train() would also switch BatchNorm to batch statistics and change the model's predictions. With dropout in eval mode the network is deterministic (PyTorch's inverted dropout does no rescaling at inference), so repeated passes would show no spread at all."),
        ],
        "references": [
            ('Lakshminarayanan, Pritzel & Blundell 2017 · Simple and Scalable Predictive Uncertainty Estimation using Deep Ensembles', 'https://arxiv.org/abs/1612.01474'),
            ('Gal & Ghahramani 2016 · Dropout as a Bayesian Approximation: Representing Model Uncertainty in Deep Learning', 'https://arxiv.org/abs/1506.02142'),
            ('Angelopoulos & Bates 2021 · A Gentle Introduction to Conformal Prediction and Distribution-Free Uncertainty Quantification', 'https://arxiv.org/abs/2107.07511'),
            ('Gibbs & Candès 2021 · Adaptive Conformal Inference Under Distribution Shift', 'https://arxiv.org/abs/2106.00170'),
        ],
        "terms": [
            ('Epistemic uncertainty', "Uncertainty about the model itself, measured in an ensemble by how much the members' predictions disagree; it grows for inputs unlike the training data."),
            ('Split conformal prediction', 'A method that turns any point forecast into an interval by taking a finite-sample quantile of absolute residuals on a separate calibration block.'),
            ('Exchangeability', "The property that a set of observations has the same joint distribution in any order; split conformal's coverage guarantee depends on it, and volatility regimes break it."),
        ],
    },
    {
        "id": '32.8',
        "part": 2,
        "title": 'Calibrating network probabilities: reliability, ECE and temperature scaling',
        "objective": "Measure a classifier's reliability and expected calibration error, fit a temperature on a chronological calibration fold by minimizing log loss, judge the result on a later test fold with small-sample caution, and connect calibrated probabilities to position size.",
        "principle": r"""Lesson 7.15 introduced reliability bins, the Brier score and log loss, and noted that a post-hoc calibrator needs development data of its own. Lesson 5.21 added that the calibration transform must be fitted under a valid time design. This lesson fits one: temperature scaling for a network's up/down probabilities, with the evaluation kept honest.

**Calibration and reliability.** A classifier is calibrated if, among all days on which it says $p$, the event happens a share $p$ of the time. A **reliability diagram** sorts predictions into bins and plots each bin's mean predicted probability against its observed frequency. Calibration differs from discrimination: a model can rank days well and still state probabilities that are too extreme.

**Expected calibration error.** In this course ECE is computed on the predicted probability of the positive class (an up day), with $B$ equal-width bins:
$$\text{ECE}=\sum_{b=1}^{B}\frac{n_b}{n}\,\big|\bar y_b-\bar p_b\big|,$$
where $\bar p_b$ is the mean prediction and $\bar y_b$ the observed frequency in bin $b$. Guo et al. (2017) bin the top-label confidence, $\max(p,1-p)$, against accuracy, which can give a different number for the same predictions, so the version used has to be stated. ECE is a descriptive statistic with heavy sampling noise. A bin of $n_b$ days has a frequency whose standard error is about $\sqrt{\bar y_b(1-\bar y_b)/n_b}$, so a bin of 3 days near one half has a standard error near 0.29. ECE also depends on the binning, and it can rise or fall when a single prediction crosses a bin edge.

**Why networks are overconfident.** Guo et al. found that modern neural networks, unlike those from a decade earlier, are poorly calibrated, and identified depth, width, weight decay and batch normalization as important factors. Earlier, Niculescu-Mizil and Caruana (2005) had found that the neural nets and bagged trees of their study predicted well-calibrated probabilities, while maximum-margin methods such as boosted trees and boosted stumps push probability mass away from 0 and 1, in a characteristic sigmoid-shaped distortion, and naive Bayes pushes probabilities toward 0 and 1. They also found that after calibration, boosted trees, random forests and SVMs predicted the best probabilities. Calibration is therefore an empirical property of a fitted model, to be measured every time.

**Temperature scaling.** For a binary classifier with logit $z$, temperature scaling replaces $p=\sigma(z)$ with
$$p_T=\sigma(z/T),$$
and chooses the single parameter $T>0$ to minimize log loss (negative log-likelihood) on a calibration fold. $T>1$ softens overconfident probabilities toward one half; $T<1$ sharpens underconfident ones. Because $z/T$ keeps the sign of $z$, the predicted class at the one-half threshold, and with it the accuracy, is unchanged; a decision threshold other than one half can still be crossed. Guo et al. describe it as a single-parameter variant of Platt scaling and report that it was surprisingly effective on most of their datasets.

**Platt and isotonic scaling.** Platt scaling fits $p=\sigma(az+b)$, two parameters; temperature scaling is the case $b=0$, $a=1/T$. Isotonic regression fits any non-decreasing step function from scores to probabilities. It can correct any monotone distortion, but scikit-learn's guide notes that it is more prone to overfitting on small datasets and performs as well as or better than the sigmoid method only with enough data, roughly more than 1,000 samples.

**The chronological calibration fold.** The calibrator is a fitted model, so it gets its own data: after the training period, before the test period, and not shuffled across either. In-sample ECE on the calibration fold after fitting $T$ is optimistic. The evidence is the later test fold.

**Drift and cadence.** Calibration decays. A regime change can make yesterday's temperature wrong in either direction, so the calibrator is refitted on a rolling recent window at a fixed cadence, and test-fold calibration is monitored per period with its standard error.

**Why it matters for size.** Lesson 5.4 gave the binary-bet Kelly fraction $f^*=p-(1-p)/b$, which for an even-money bet is $2p-1$. Position size is a function of the stated probability, so an overconfident model's sizes are too large on exactly the days it is most certain.

**Evidence.** Synthetic and theoretical: the logits and outcomes are constructed, and the base-rate failure assumes the constructed law $\sigma(z/3.2-0.6)$, so its figures are expected values under a theoretical model, not estimates. The findings of Guo et al. (2017) and of Niculescu-Mizil and Caruana (2005) are empirical results on the datasets those authors used.""",
        "case": r"""Cedar's desk has a network that predicts whether a stock rises tomorrow. Twelve predictions on a calibration fold, which follows the training period, have logits 2.4, −1.8, 1.2, 3.0, −0.6, 0.9, −2.5, 1.8, 0.3, −1.2, 2.1 and −0.2, and outcomes 1, 1, 0, 1, 1, 0, 0, 0, 1, 0, 1 and 0. Eight later test predictions have logits 1.5, −2.2, 2.8, 0.4, −0.9, 1.1, −1.6 and 2.0, and outcomes 1, 0, 0, 1, 0, 1, 1 and 0.

**Step 1: reliability on the calibration fold.** With bins $[0,\tfrac13)$, $[\tfrac13,\tfrac23)$ and $[\tfrac23,1]$, the twelve probabilities fall 3, 3 and 6 to a bin.
- **Low bin:** mean prediction 0.1497, observed frequency 0.3333.
- **Middle bin:** mean prediction 0.4597, observed frequency 0.6667.
- **High bin:** mean prediction 0.8497, observed frequency 0.5000.

The high bin is the overconfident one: the model said 85% and was right half the time. The ECE is $(3\times0.1836+3\times0.2070+6\times0.3497)/12=0.2725$, and the log loss is 0.7828. Guo et al.'s top-label version, with the same three bins on $\max(p,1-p)$, gives 0.2399 for the same twelve predictions.

**Step 2: fit the temperature.** A grid search over $T=0.50,0.55,\dots,5.00$ on the calibration fold's log loss selects $T=3.20$, which lowers the log loss to 0.6587. The in-sample ECE falls to 0.1338. That number used the same twelve days that chose $T$, so it is optimistic.

**Step 3: the test fold.** On the eight later days, with $T$ frozen:
- ECE falls from 0.2795 to 0.1476;
- log loss falls from 1.0272 to 0.7344;
- the Brier score falls from 0.3384 to 0.2684;
- accuracy stays at 0.6250, since dividing a logit by $T$ keeps its sign.

**Step 4: how much to believe it.** Every bin here holds 3 to 6 days. A 3-day bin with a frequency near one half has a standard error of $\sqrt{0.25/3}=0.2887$, larger than every ECE above. The direction of the change agrees across three metrics, which is encouraging, but the sample cannot establish that $T=3.20$ is right; it can only show that $T=1$ looks too sharp. A real calibration fold holds hundreds of days.

**Step 5: what it does to size.** Day 1's logit of 2.4 gives a raw probability of 0.9168, which an even-money Kelly rule turns into a fraction of $2(0.9168)-1=0.8337$ of capital. After scaling, the probability is $\sigma(2.4/3.2)=0.6792$ and the fraction 0.3584. The overconfident model would have bet more than twice as much.""",
        "workflow": r"""**Tools.** scikit-learn's `CalibratedClassifierCV` fits a calibrator to an already-trained model when the model is wrapped in `FrozenEstimator`, and its `method` may be `"sigmoid"` (Platt), `"isotonic"` or `"temperature"`. The guide warns that keeping the model's training data and the calibrator's data disjoint is the user's responsibility. The recipe below splits synthetic data chronologically, calibrates on the middle block with each method, and reports ECE on the last block. It runs as written with scikit-learn 1.9.1 and numpy 2.5.5; printed values depend on the random number generator and the library versions:

```python
import numpy as np
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.frozen import FrozenEstimator

rng = np.random.default_rng(0)
n = 3000
X = rng.normal(size=(n, 4))                              # synthetic features, rows in date order
y = (0.8 * X[:, 0] + rng.normal(size=n) > 0).astype(int)
fit, cal, te = slice(0, 2000), slice(2000, 2500), slice(2500, 3000)   # chronological folds

clf = GradientBoostingClassifier(n_estimators=200, max_depth=3, random_state=0).fit(X[fit], y[fit])

def ece(y_true, p, bins=10):                             # equal-width bins on P(up), weighted by counts
    idx = np.minimum((p * bins).astype(int), bins - 1)
    return sum(abs(y_true[idx == b].mean() - p[idx == b].mean()) * (idx == b).mean()
               for b in range(bins) if (idx == b).any())

p_raw = clf.predict_proba(X[te])[:, 1]
print("test ECE, raw:", round(ece(y[te], p_raw), 4))
for method in ("temperature", "sigmoid", "isotonic"):
    cal_clf = CalibratedClassifierCV(FrozenEstimator(clf), method=method).fit(X[cal], y[cal])
    print(f"test ECE, {method}:", round(ece(y[te], cal_clf.predict_proba(X[te])[:, 1]), 4))
prob_true, prob_pred = calibration_curve(y[te], p_raw, n_bins=5, strategy="uniform")
print("raw reliability, predicted vs observed:", np.round(prob_pred, 2), np.round(prob_true, 2))
```

For a PyTorch network, the same fit is one parameter: minimize the calibration fold's log loss over $\log T$ with `scipy.optimize.minimize_scalar`, then divide the logits by $T$ at prediction time. `calibration_curve` drops empty bins, so check the bin counts it implies before plotting.

**Diagnostics.**
- Report the reliability table with bin counts and the standard error of each bin's frequency, beside ECE, log loss and Brier score.
- Fit $T$ on the calibration fold and report every metric on the later test fold; report in-sample numbers only labelled as such.
- Refit $T$ on rolling windows and plot it over time. A temperature that wanders far from its average signals calibration drift.
- Check that accuracy and ranking metrics are unchanged after temperature scaling, which is a quick test that the implementation only rescaled the logits.

**Failure modes.**
- Fitting the calibrator on the training data, where the model's own fit makes it look calibrated, or on the test fold that is then reported.
- Isotonic regression on a few dozen days, which memorizes the calibration fold.
- Reading a change in ECE from bins of a handful of days as a real improvement or deterioration.
- Sizing positions from uncalibrated probabilities, or from probabilities calibrated in a different regime.

**When the model fails.** Temperature scaling corrects confidence around one half; it cannot correct a shift. Suppose that in a new quarter up days become rarer while the logits keep their ranking, so the true probability follows the constructed law $\sigma(z/3.2-0.6)$. Refitting the temperature, the remedy for drift above, on a long calibration fold from that quarter amounts to minimizing the expected log loss. On the worksheet's grid the twelve calibration logits give $T=4.90$, with an expected log loss of 0.6778 against 0.6404 for the true probabilities. The mean predicted probability is 0.5225 while the mean true probability is 0.3944. No temperature on the grid brings the mean prediction below 0.5220, and none can move a probability across one half, because $z/T$ keeps the sign of $z$. Of the 7 days with positive logits, 4 have true probabilities below one half, so an even-money Kelly rule bets long on them at any temperature. On day 1 it stakes 0.2401 of capital, where the true probability of 0.5374 supports 0.0749. The diagnostic is calibration in the large: compare the mean predicted probability with the observed up rate in each test period. Platt scaling, whose intercept absorbs the shift, is the remedy; here $a=1/3.2$ and $b=-0.6$ recover the true probabilities by construction.

**What to report.** The calibration and test dates, the ECE definition and bins, the reliability table with counts and standard errors, the fitted temperature and its history, test-fold ECE, log loss and Brier score before and after, and how probabilities map to position size.""",
        "formula": 'p_T=\\sigma(z/T),\\qquad \\hat T=\\arg\\min_{T>0}\\;-\\frac1n\\sum_i\\Big[y_i\\ln p_T(z_i)+(1-y_i)\\ln\\big(1-p_T(z_i)\\big)\\Big],\\qquad \\text{ECE}=\\sum_b\\frac{n_b}{n}\\big|\\bar y_b-\\bar p_b\\big|',
        "language": 'python',
        "code": r"""import numpy as np
from math import exp, log, sqrt

def sig(v):
    return 1 / (1 + exp(-v))

# Calibration fold: 12 up/down predictions (logits) and outcomes, in date order after the training period.
zc = [2.4, -1.8, 1.2, 3.0, -0.6, 0.9, -2.5, 1.8, 0.3, -1.2, 2.1, -0.2]
yc = [1, 1, 0, 1, 1, 0, 0, 0, 1, 0, 1, 0]
# Test fold: 8 later predictions, never used to fit anything.
zt = [1.5, -2.2, 2.8, 0.4, -0.9, 1.1, -1.6, 2.0]
yt = [1, 0, 0, 1, 0, 1, 1, 0]

def ece(z, y, n, temp):
    # Three equal-width bins on the predicted probability of an up day.
    c0 = 0
    c1 = 0
    c2 = 0
    p0 = 0.0
    p1 = 0.0
    p2 = 0.0
    y0 = 0.0
    y1 = 0.0
    y2 = 0.0
    for i in range(n):
        p = sig(z[i] / temp)
        if p < 1 / 3:
            c0 += 1
            p0 += p
            y0 += y[i]
        elif p < 2 / 3:
            c1 += 1
            p1 += p
            y1 += y[i]
        else:
            c2 += 1
            p2 += p
            y2 += y[i]
    tot = 0.0
    if c0 > 0:
        tot += abs(y0 - p0) / n
    if c1 > 0:
        tot += abs(y1 - p1) / n
    if c2 > 0:
        tot += abs(y2 - p2) / n
    return [tot, c0, c1, c2, p0, p1, p2, y0, y1, y2]

def nll(z, y, n, temp):
    s = 0.0
    for i in range(n):
        p = sig(z[i] / temp)
        s += -(y[i] * log(p) + (1 - y[i]) * log(1 - p))
    return s / n

def brier(z, y, n, temp):
    s = 0.0
    for i in range(n):
        s += (sig(z[i] / temp) - y[i]) ** 2
    return s / n

def accuracy(z, y, n):
    ok = 0
    for i in range(n):
        pred = 0
        if z[i] > 0:
            pred = 1
        if pred == y[i]:
            ok += 1
    return ok / n

e = ece(zc, yc, 12, 1.0)
print("Bin counts (low, middle, high):", e[1], e[2], e[3])
print("Low bin mean probability and frequency:", f"{e[4] / e[1]:.4f}", f"{e[7] / e[1]:.4f}")
print("Middle bin mean probability and frequency:", f"{e[5] / e[2]:.4f}", f"{e[8] / e[2]:.4f}")
print("High bin mean probability and frequency:", f"{e[6] / e[3]:.4f}", f"{e[9] / e[3]:.4f}")
print("ECE before scaling, calibration fold:", f"{e[0]:.4f}")
print("NLL before scaling, calibration fold:", f"{nll(zc, yc, 12, 1.0):.4f}")

# Guo et al.'s top-label version: bin max(p, 1 - p) = sigmoid(|z|) against whether the predicted class was right.
idx = np.array(range(12))
z_abs = idx * 0.0
right = idx * 0.0
for i in range(12):
    z_abs = np.where(idx == i, abs(zc[i]), z_abs)
    pred = 0
    if zc[i] > 0:
        pred = 1
    if pred == yc[i]:
        right = np.where(idx == i, 1.0, right)
print("Top-label ECE, calibration fold:", f"{ece(z_abs, right, 12, 1.0)[0]:.4f}")

# Grid search for the temperature on the calibration fold only.
best_t = 1.0
best = 1e9
for g in range(91):
    temp = 0.5 + 0.05 * g
    v = nll(zc, yc, 12, temp)
    if v < best:
        best = v
        best_t = temp
print("Fitted temperature:", f"{best_t:.2f}")
print("NLL after scaling, calibration fold:", f"{best:.4f}")
print("ECE after scaling, calibration fold (in-sample):", f"{ece(zc, yc, 12, best_t)[0]:.4f}")

# The honest check: the later test fold, with the temperature frozen.
print("Test ECE before scaling:", f"{ece(zt, yt, 8, 1.0)[0]:.4f}")
print("Test ECE after scaling:", f"{ece(zt, yt, 8, best_t)[0]:.4f}")
print("Test NLL before and after:", f"{nll(zt, yt, 8, 1.0):.4f}", f"{nll(zt, yt, 8, best_t):.4f}")
print("Test Brier before and after:", f"{brier(zt, yt, 8, 1.0):.4f}", f"{brier(zt, yt, 8, best_t):.4f}")
print("Test accuracy (unchanged by scaling):", f"{accuracy(zt, yt, 8):.4f}")
print("Standard error of a 3-day bin frequency near one half:", f"{sqrt(0.25 / 3):.4f}")

# Position sizing: an even-money bet's Kelly fraction is 2p - 1.
p_raw = sig(zc[0])
p_cal = sig(zc[0] / best_t)
print("Day 1 probability raw and scaled:", f"{p_raw:.4f}", f"{p_cal:.4f}")
print("Day 1 even-money Kelly fraction raw and scaled:", f"{2 * p_raw - 1:.4f}", f"{2 * p_cal - 1:.4f}")

# When the model fails: up days become rarer. The true probability follows the constructed law sig(z / 3.2 - 0.6).
# Refitting T on a long fold from that quarter amounts to minimizing the expected log loss under that law.
qv = idx * 0.0
for i in range(12):
    qv = np.where(idx == i, sig(zc[i] / 3.2 - 0.6), qv)

def exp_nll(temp):
    s = 0.0
    for i in range(12):
        p = sig(zc[i] / temp)
        s += -(qv[i] * log(p) + (1 - qv[i]) * log(1 - p))
    return s / 12

shift_t = 1.0
shift_best = 1e9
low_mean = 1.0
for g in range(91):
    temp = 0.5 + 0.05 * g
    v = exp_nll(temp)
    if v < shift_best:
        shift_best = v
        shift_t = temp
    mp = 0.0
    for i in range(12):
        mp += sig(zc[i] / temp) / 12
    low_mean = min(low_mean, mp)
true_ll = 0.0
mean_p = 0.0
mean_q = 0.0
n_pos = 0
bad_longs = 0
for i in range(12):
    q = sig(zc[i] / 3.2 - 0.6)
    true_ll += -(q * log(q) + (1 - q) * log(1 - q)) / 12
    mean_p += sig(zc[i] / shift_t) / 12
    mean_q += q / 12
    if zc[i] > 0:
        n_pos += 1
        if q < 0.5:
            bad_longs += 1
print("Base-rate shift, refitted temperature:", f"{shift_t:.2f}")
print("Base-rate shift, expected log loss at that temperature:", f"{shift_best:.4f}")
print("Base-rate shift, expected log loss of the true probabilities:", f"{true_ll:.4f}")
print("Base-rate shift, mean predicted probability:", f"{mean_p:.4f}")
print("Base-rate shift, mean true probability:", f"{mean_q:.4f}")
print("Base-rate shift, lowest mean predicted probability on the grid:", f"{low_mean:.4f}")
print("Base-rate shift, days with positive logits:", n_pos)
print("Base-rate shift, of which true probability below one half:", bad_longs)
print("Base-rate shift, day 1 scaled probability:", f"{sig(zc[0] / shift_t):.4f}")
print("Base-rate shift, day 1 Kelly fraction, scaled:", f"{2 * sig(zc[0] / shift_t) - 1:.4f}")
print("Base-rate shift, day 1 true probability:", f"{sig(zc[0] / 3.2 - 0.6):.4f}")
print("Base-rate shift, day 1 Kelly fraction, true:", f"{2 * sig(zc[0] / 3.2 - 0.6) - 1:.4f}")""",
        "expected": None,
        "task": "A quarter later, Cedar's network produces the same logits on a new calibration fold and a new test fold, but the outcomes differ: calibration outcomes 1, 1, 0, 1, 1, 1, 0, 0, 0, 0, 1, 1 for the twelve logits of the example, and test outcomes 1, 0, 1, 0, 1, 0, 0, 1 for its eight test logits. Compute the calibration-fold reliability bins, ECE and log loss, fit the temperature on the same grid, and report the in-sample ECE after scaling. Then report the test fold's ECE, log loss, Brier score and accuracy before and after scaling, and day 1's scaled probability and even-money Kelly fraction. Explain why scaling helped on the calibration fold but not on the test fold, and what that implies for the recalibration cadence.",
        "solution": "On the new calibration fold the bins again hold 3, 3 and 6 predictions: the low bin has mean prediction 0.1497 and frequency 0.3333, the middle bin 0.4597 and 0.6667, the high bin 0.8497 and 0.6667. The ECE is 0.1891 and the log loss 0.7495. The grid selects T = 2.75, which lowers the calibration log loss to 0.6475 and the in-sample ECE to 0.0989. On the test fold, ECE moves from 0.1792 to 0.1808, log loss rises from 0.5272 to 0.5658, the Brier score from 0.1895 to 0.1899, and accuracy stays at 0.6250. Day 1's probability becomes σ(2.4/2.75) = 0.7053, an even-money Kelly fraction of 0.4106 against 0.8337 raw. Scaling helped on the calibration fold because T was chosen there. On the test fold the raw model was already reasonably calibrated (its confident predictions were mostly right), so a temperature fitted to an overconfident quarter made the test probabilities too timid, and the log loss rose. With eight test days none of these changes is distinguishable from noise, but the pattern is what calibration drift looks like: the right temperature changes from one period to the next. The implication is to refit T on a recent rolling window at a fixed cadence, monitor test-period log loss and reliability with standard errors, and size positions only from probabilities calibrated in a comparable regime.",
        "questions": [
            ("A model's logit for an up day is 2.0. After temperature scaling with T = 2.5, what probability does it state?", '0.690', '0.881', '0.993', 'Temperature scaling divides the logit by T: σ(2.0/2.5) = σ(0.8) = 1/(1 + e^−0.8) = 0.690. The figure 0.881 = σ(2.0) is the unscaled probability. The figure 0.993 = σ(2.0 × 2.5) multiplies by T instead of dividing, which sharpens an overconfident model further.'),
            ('Ten predictions fall into two bins. Bin A holds 4 predictions with mean probability 0.30, of which 2 came true. Bin B holds 6 with mean probability 0.80, of which 3 came true. What is the expected calibration error?', '0.26', '0.25', '0.30', "Bin A's gap is |0.50 − 0.30| = 0.20 and bin B's is |0.50 − 0.80| = 0.30. Weighted by counts, ECE = 0.4 × 0.20 + 0.6 × 0.30 = 0.26. The figure 0.25 is the unweighted average of the two gaps. The figure 0.30 is the largest gap, the maximum calibration error rather than the expected one."),
            ("A desk fits a temperature for its classifier on a calibration fold. What does the scaling do to the classifier's accuracy on a later test fold?", 'Nothing: dividing logits by T > 0 keeps every predicted class', 'It raises accuracy, because probabilities move toward the truth', 'It lowers accuracy, because softer probabilities cross one half', 'Accuracy depends only on which side of one half each probability falls, which is the sign of the logit. Dividing by a positive T keeps every sign, so every predicted class and the accuracy are unchanged. Calibration changes the stated probabilities, not the ranking or the classification, and a softened probability approaches one half from the same side without crossing it.'),
            ('A team has 40 days of calibration data for a daily up/down model. Which calibration method is the safer choice?', 'Sigmoid or temperature scaling, with one or two parameters', 'Isotonic regression, since it fixes any monotone distortion', 'Histogram binning with 10 bins, one frequency per bin', "scikit-learn's guide notes that isotonic regression is more prone to overfitting on small datasets and matches or beats the sigmoid method only with enough data, roughly more than 1,000 samples. Isotonic's flexibility is exactly what lets it memorize a small fold. Histogram binning with 10 bins leaves about 4 days per bin, so each bin's frequency has a standard error near √(0.25/4) = 0.25. With 40 days, a one- or two-parameter method is the safer choice."),
        ],
        "references": [
            ('Guo, Pleiss, Sun & Weinberger 2017 · On Calibration of Modern Neural Networks', 'https://arxiv.org/abs/1706.04599'),
            ('Niculescu-Mizil & Caruana 2005 · Predicting good probabilities with supervised learning', 'https://doi.org/10.1145/1102351.1102430'),
            ('scikit-learn contributors · Probability calibration', 'https://scikit-learn.org/stable/modules/calibration.html'),
        ],
        "terms": [
            ('Expected calibration error', 'The count-weighted average gap between mean predicted probability and observed frequency across probability bins; a descriptive, noisy summary of a reliability diagram.'),
            ('Temperature scaling', "Dividing a classifier's logits by one fitted constant T before the sigmoid or softmax, chosen to minimize log loss on a calibration fold; it changes probabilities but not predicted classes."),
            ('Calibration drift', 'A change over time in how well stated probabilities match outcomes, which makes a calibrator fitted in one period wrong in another.'),
        ],
    },
    {
        "id": '32.9',
        "part": 3,
        "title": 'Capstone: a chronological, purged deep-learning research pipeline',
        "objective": 'Assemble a walk-forward pipeline with purged splits, train-only scaling, validation-only selection and a base-rate baseline; score a tiny model per fold with a standard error; and plan a multi-asset, cost-aware deep-learning study judged against a rubric.',
        "principle": r"""This capstone puts the course's models inside one evaluation pipeline. The networks of Lessons 32.1 to 32.5 differ in architecture, but a leak in the pipeline around any of them can make it look skilful, and with daily financial data a leak is usually larger than the real signal. The pipeline is therefore the main deliverable; the network inside it is one replaceable stage.

**Samples and their windows.** Each sample has a feature date and a label that is complete only after its horizon. With features known at day $i$'s close and a label built from the next $h$ days' returns, sample $i$ uses information from day $i$ to day $i+h$: its window is $[i,i+h]$. Two samples whose windows overlap share information. Lesson 7.7 split by date and purged overlapping labels; writing the window out makes every exclusion countable.

**Walk-forward with purging.** The outer evaluation is an expanding walk-forward (Lesson 3.15): train on everything before a test block, score the block, extend the training window and repeat. A training sample whose window reaches the first test day $s$, that is $i+h\ge s$, carries test-period information, so the last $h$ samples before each test block are purged. Lesson 5.41 notes that a fixed row gap is enough only if it covers the label horizon and the data-availability rules. scikit-learn's `TimeSeriesSplit(gap=h)` drops $h$ samples between each training set and its test set, which is this purge when there is one sample per day.

**Where an embargo is needed.** Lesson 4.12 calls for an embargo when observations lie on both sides of a test block. That happens in purged k-fold cross-validation, which is often used inside a training window to choose hyperparameters. Training samples after the test block are purged where their windows overlap it, and an embargo drops a further stretch after that, because serially correlated features can carry the test period's information beyond the label horizon. In an expanding walk-forward no training sample follows the test block, so an embargo after it removes nothing. Lesson 5.41 distinguishes the two exclusions for this reason.

**Everything fitted is fitted inside the fold.** The scaler (Lesson 7.8), any imputer, the self-supervised encoder of Lesson 32.6, the conformal quantile of Lesson 32.7 and the calibrator of Lesson 32.8 are all fitted transformations. Each is refit in every fold on data dated before the test block, and the calibrator and the conformal quantile use their own later block.

**Selection on validation, not on test.** Early stopping, architecture, learning rate and weight decay are chosen on a validation block at the end of each training window, purged from the samples before it. The test block is scored once, after the procedure is frozen (Lesson 4.29). Lesson 7.13 adds a trial ledger: every configuration tried is recorded, so the number of trials behind a reported result is known.

**Baselines.** A deep model is judged against forecasts that cost nothing. For an up/down label the baseline is the training base rate, a constant probability; for returns it is the zero forecast. Linear or ridge models on the same features and a gradient-boosted tree come next. A network that does not beat ridge out of sample adds complexity without evidence.

**Pooling across assets.** Sirignano and Cont (2019) applied deep learning to a high-frequency database of billions of US equity quotes and transactions. They report that a universal model trained on all stocks outperformed asset-specific models and kept its accuracy on stocks outside the training sample, and that longer price and order-flow histories improved accuracy, while standard normalizations by volatility, price level or average spread did not improve training. Their data are high-frequency order flow, far larger than a daily panel, so the result motivates pooling but does not show that it helps for daily returns. A pooled panel still splits by date: Lesson 4.12 keeps all stocks of one date on the same side of a split, because they share that date's shocks.

**Statistics of the result.** With per-fold gains $g_k$ (baseline loss minus model loss) over $K$ folds, the mean gain $\bar g$ has standard error $s_g/\sqrt K$, where $s_g$ is the sample standard deviation with divisor $K-1$. With few folds, and overlapping labels inside each test block, this standard error is itself rough. Running several seeds per configuration shows how much of a difference is optimizer noise. The final metric is net of costs: a model whose edge per trade is smaller than its trading cost loses money.

**Evidence.** Synthetic experiment: the 30-day index is an AR(1) series from a seeded generator, so every fold result, the leak included, describes that simulation and not market data. The pooling findings of Sirignano and Cont (2019) are historical observations on high-frequency US equity data, as the authors report them.""",
        "case": r"""Cedar's desk runs the pipeline end to end on a synthetic 30-day index. Its daily returns, in percent, follow an AR(1) process with coefficient 0.3, driven by LCG normals; the series stands in for one asset's history and is not market data.

**Step 1: samples.** Sample $i$ has the feature $r_i$, day $i$'s return, and the label 1 if $r_{i+1}+r_{i+2}>0$, so $h=2$. Days 0 to 29 support 28 samples with complete labels, and 39.29% of the labels are up.

**Step 2: folds.** Three test blocks of four samples start at samples 16, 20 and 24. Each training window holds every earlier sample except the last two, whose windows reach the test block's first day. That leaves 14, 18 and 22 training samples.

**Step 3: the fit in each fold.** The scaler's mean and standard deviation come from the fold's training samples only; in fold 1 they are −0.5046 and 0.8295. A one-feature logistic model trains for 100 full-batch gradient steps at learning rate 0.5, a budget fixed before any test result was seen. Fold 1 ends with weight 0.4983 and bias −0.6249.

**Step 4: scores per fold.** Out-of-sample log loss, model against base rate, with model accuracy:
- fold 1: 0.7403 against 0.7357, accuracy 0.5000;
- fold 2: 0.7207 against 0.7185, accuracy 0.5000;
- fold 3: 0.2534 against 0.6931, accuracy 1.0000.

Fold 3's training labels are split evenly, so its base rate is 0.5 and its log loss is $\ln 2$. The model loses narrowly in two folds and wins clearly in one.

**Step 5: how much to believe it.** The mean gain over the base rate is 0.1443 nats with a standard error of 0.1477, less than one standard error from zero. Pooled accuracy is 8 of 12, 0.6667, with a standard error of 0.1361. Both are compatible with no skill, and two-day labels overlap inside each block, so the 12 test outcomes are not independent. The series does contain a signal by construction, yet 12 test days cannot detect it reliably. That is the honest result, and the pipeline reports it as such.

**Step 6: what a leak would change.** A scaler fitted on all 28 samples has mean −0.2530 and standard deviation 1.0263, against fold 1's −0.5046 and 0.8295: it carries information from the days the model is about to be tested on. In a purged k-fold design for tuning, with four blocks of 7 samples, testing on block 2 (samples 7 to 13) loses 2 samples to the purge before it, 2 to the purge after it and 2 to an embargo, leaving 15 training samples.""",
        "workflow": r"""**Tools.** The recipe runs an expanding walk-forward with `TimeSeriesSplit(gap=h)`, a purged validation block for early stopping inside each training window, a scaler fitted on the fitting block only, a three-seed ensemble of small MLPs and the base-rate baseline. It runs as written with PyTorch 2.15.0, scikit-learn 1.9.1 and numpy 2.5.5. Its synthetic returns contain no signal, and with those versions it reports a mean gain of −0.0012 with a standard error of 0.0033, which is the right answer; printed values depend on the random number generators and the library versions:

```python
import numpy as np
import torch
from torch import nn
from sklearn.model_selection import TimeSeriesSplit
from sklearn.preprocessing import StandardScaler

rng = np.random.default_rng(0)
T, h = 1500, 5                                       # synthetic days; label horizon in days
ret = 0.01 * rng.standard_t(4, size=T + h)           # synthetic daily returns with no real signal
X = np.column_stack([np.convolve(ret, np.ones(k) / k)[:T] for k in (1, 5, 20)])  # trailing means to day t
y = np.array([ret[t + 1:t + 1 + h].sum() > 0 for t in range(T)], dtype=np.float32)  # label ends on day t + h

def fit_mlp(Xf, yf, Xv, yv, seed, max_epochs=300, patience=25):
    torch.manual_seed(seed)
    net = nn.Sequential(nn.Linear(Xf.shape[1], 8), nn.ReLU(), nn.Linear(8, 1))
    opt = torch.optim.AdamW(net.parameters(), lr=1e-2, weight_decay=1e-2)
    lossf = nn.BCEWithLogitsLoss()
    xf, tf = torch.tensor(Xf, dtype=torch.float32), torch.tensor(yf).unsqueeze(1)
    xv, tv = torch.tensor(Xv, dtype=torch.float32), torch.tensor(yv).unsqueeze(1)
    best, best_state, wait = float("inf"), None, 0
    for epoch in range(max_epochs):
        opt.zero_grad()
        lossf(net(xf), tf).backward()
        opt.step()
        with torch.no_grad():
            v = lossf(net(xv), tv).item()             # early stopping reads the validation block only
        if v < best:
            best, best_state, wait = v, {k: p.clone() for k, p in net.state_dict().items()}, 0
        else:
            wait += 1
            if wait >= patience:
                break
    net.load_state_dict(best_state)
    return net

def log_loss(p, t):
    p = np.clip(p, 1e-7, 1 - 1e-7)
    return float(-np.mean(t * np.log(p) + (1 - t) * np.log(1 - p)))

gains = []
for fold, (tr, te) in enumerate(TimeSeriesSplit(n_splits=4, test_size=200, gap=h).split(X)):
    cut = int(len(tr) * 0.8)
    fit_idx, val_idx = tr[:cut - h], tr[cut:]        # purge h samples before the validation block
    sc = StandardScaler().fit(X[fit_idx])            # the scaler sees the fitting block only
    nets = [fit_mlp(sc.transform(X[fit_idx]), y[fit_idx], sc.transform(X[val_idx]), y[val_idx], s) for s in range(3)]
    xte = torch.tensor(sc.transform(X[te]), dtype=torch.float32)
    with torch.no_grad():
        p = np.mean([torch.sigmoid(n(xte)).numpy().ravel() for n in nets], axis=0)  # 3-seed ensemble
    m, b = log_loss(p, y[te]), log_loss(np.full(len(te), y[tr].mean()), y[te])
    gains.append(b - m)
    print(f"fold {fold}: train {tr[0]}-{tr[-1]}, test {te[0]}-{te[-1]}, log loss model {m:.4f}, base rate {b:.4f}")
g = np.array(gains)
print("mean gain over base rate:", round(g.mean(), 4), "s.e.:", round(g.std(ddof=1) / np.sqrt(len(g)), 4))
```

The first fold trains on samples 0 to 694 and tests on 700 to 899: the gap of 5 removes samples 695 to 699, whose labels reach day 700. For a panel of assets, split on dates and gather every asset's rows for a date into the same block.

**Diagnostics.**
- Print every fold's training, validation and test date ranges, and assert that no training or validation window reaches its test block.
- Rerun each configuration with several seeds and report the spread next to the mean.
- Compare each network with the base rate, ridge and a gradient-boosted tree on identical folds, and report the gain per fold with its standard error.
- Count the configurations in the trial ledger; the best of many trials needs a fresh evaluation period before it counts as evidence.

**Failure modes.**
- Shuffled k-fold on overlapping labels, or purged k-fold without an embargo when features are persistent.
- A scaler, encoder, calibrator or conformal quantile fitted on the full history.
- Early stopping, seed choice or architecture choice read from test-fold scores.
- Rows of the same date split across training and test in a multi-asset panel.
- Gross accuracy reported without turnover and costs.

**When the model fails.** A one-day timestamp error is enough to manufacture skill. Suppose the feature file stamps each return with the previous day's date, so that sample $i$ receives $r_{i+1}$, the first day of its own label, while the folds, purge, scaler, budget and baseline stay exactly as above. The model's log loss falls to 0.5600, 0.4362 and 0.1809 in the three folds, the mean gain over the base rate becomes 0.3234 nats with a standard error of 0.0993, 3.26 standard errors from zero, and pooled accuracy rises to 11 of 12, 0.9167. With three folds that ratio is only a rough guide, but the result looks far stronger than the honest gain of 0.1443 with its standard error of 0.1477. Every guard in the pipeline passed, because the purge, the train-only scaler and the fixed budget all trust the feature date. The check that catches the error is the rubric's first criterion, a point-in-time test: change day $i+1$'s raw return and assert that sample $i$'s feature does not move.

**What to report.** The data sources and availability timestamps, the label horizon, the split manifest with purge and embargo lengths, every fitted transformation and its fitting window, the trial ledger, per-fold metrics with standard errors against each baseline, seed spreads, calibration and coverage on the test blocks, and net-of-cost results with the cost model stated.""",
        "formula": '\\text{purge sample } i \\text{ if } i+h\\ge s,\\qquad \\bar g=\\frac1K\\sum_{k=1}^{K}\\big(L^{\\text{base}}_k-L^{\\text{model}}_k\\big),\\qquad \\mathrm{SE}(\\bar g)=\\frac{s_g}{\\sqrt K}',
        "language": 'python',
        "code": r"""import numpy as np
from math import sqrt, log, exp, cos, pi

# A synthetic 30-day index: AR(1) daily returns in percent, phi = 0.3, normals from an LCG.
state = 20261210
phi = 0.3
idx = np.array(range(30))
r = idx * 0.0
prev = 0.0
for t in range(30):
    state = (1103515245 * state + 12345) % 2147483648
    u1 = (state + 0.5) / 2147483648
    state = (1103515245 * state + 12345) % 2147483648
    u2 = (state + 0.5) / 2147483648
    eps = sqrt(-2 * log(u1)) * cos(2 * pi * u2)
    prev = phi * prev + eps
    r = np.where(idx == t, prev, r)
print("Synthetic returns, days 0-4 (percent):", f"{r[0]:.3f}", f"{r[1]:.3f}", f"{r[2]:.3f}", f"{r[3]:.3f}", f"{r[4]:.3f}")

# Sample i: feature = return on day i (known at its close); label = 1 if the next two days' returns sum above zero.
# Sample i's window is [i, i + 2], so 28 samples (i = 0..27) have complete labels.
n = 28
h = 2
y = idx * 0.0
for i in range(n):
    if r[i + 1] + r[i + 2] > 0:
        y = np.where(idx == i, 1.0, y)
print("Up-label share, 28 samples:", f"{sum(y[0:n]) / n:.4f}")

def run_fold(s, steps, lr):
    # Expanding training window, purged: samples whose windows reach test day s are dropped.
    ntr = s - h
    m = sum(r[0:ntr]) / ntr
    ss = 0.0
    for i in range(ntr):
        ss += (r[i] - m) ** 2
    sd = sqrt(ss / ntr)
    base = sum(y[0:ntr]) / ntr
    w = 0.0
    b = 0.0
    for k in range(steps):
        gw = 0.0
        gb = 0.0
        for i in range(ntr):
            z = (r[i] - m) / sd
            e = 1 / (1 + exp(-(w * z + b))) - y[i]
            gw += e * z
            gb += e
        w = w - lr * gw / ntr
        b = b - lr * gb / ntr
    ll = 0.0
    llb = 0.0
    ok = 0
    for i in range(s, s + 4):
        p = 1 / (1 + exp(-(w * (r[i] - m) / sd + b)))
        ll += -(y[i] * log(p) + (1 - y[i]) * log(1 - p)) / 4
        llb += -(y[i] * log(base) + (1 - y[i]) * log(1 - base)) / 4
        pred = 0.0
        if p > 0.5:
            pred = 1.0
        if pred == y[i]:
            ok += 1
    return [ntr, m, sd, w, b, ll, llb, ok]

# Three test blocks of 4 samples; 100 gradient steps at learning rate 0.5, fixed in advance.
f1 = run_fold(16, 100, 0.5)
f2 = run_fold(20, 100, 0.5)
f3 = run_fold(24, 100, 0.5)
folds = [f1, f2, f3]
total_ok = 0
for j in range(3):
    f = folds[j]
    print(f"Fold {j + 1} training samples after purge:", f[0])
    print(f"Fold {j + 1} train-only scaler mean and sd:", f"{f[1]:.4f}", f"{f[2]:.4f}")
    print(f"Fold {j + 1} weight and bias:", f"{f[3]:.4f}", f"{f[4]:.4f}")
    print(f"Fold {j + 1} model log loss:", f"{f[5]:.4f}")
    print(f"Fold {j + 1} base-rate log loss:", f"{f[6]:.4f}")
    print(f"Fold {j + 1} test accuracy:", f"{f[7] / 4:.4f}")
    total_ok += f[7]
g1 = f1[6] - f1[5]
g2 = f2[6] - f2[5]
g3 = f3[6] - f3[5]
gm = (g1 + g2 + g3) / 3
gsd = sqrt(((g1 - gm) ** 2 + (g2 - gm) ** 2 + (g3 - gm) ** 2) / 2)
print("Mean log-loss gain over the base rate:", f"{gm:.4f}")
print("Standard error of the mean gain:", f"{gsd / sqrt(3):.4f}")
acc = total_ok / 12
print("Pooled test accuracy, 12 days:", f"{acc:.4f}")
print("Pooled accuracy standard error:", f"{sqrt(acc * (1 - acc) / 12):.4f}")

# Leak check: a scaler fitted on all 28 samples sees the test days.
ma = sum(r[0:n]) / n
sa = 0.0
for i in range(n):
    sa += (r[i] - ma) ** 2
print("Full-sample scaler mean and sd (leaky):", f"{ma:.4f}", f"{sqrt(sa / n):.4f}")

# Purged k-fold with an embargo, for tuning: 4 blocks of 7 samples, test block 2 = samples 7-13.
# Test windows span days 7-15. Purge before: samples 5, 6. Purge after: samples 14, 15. Embargo: 16, 17.
kept = 0
for i in range(n):
    out = 0
    if i >= 7 - h:
        if i <= 13 + 2 * h:
            out = 1
    if out == 0:
        kept += 1
print("Purged k-fold, block 2: purged before, purged after, embargoed:", h, h, h)
print("Purged k-fold, block 2 training samples kept:", kept)

# When the model fails: the feature file stamps each return with the previous day's date,
# so sample i receives r[i + 1], the first day of its own label. Everything else is unchanged.
E = exp(1.0)

def leak_fold(s, steps, lr):
    # The same fit as run_fold, written with array arithmetic: E ** v applies exp to each element.
    ntr = s - h
    xtr = np.array(r[1:ntr + 1])
    m = np.mean(xtr)
    sd = np.std(xtr)
    zt = (xtr - m) / sd
    yt = np.array(y[0:ntr])
    w = 0.0
    b = 0.0
    for k in range(steps):
        ev = 1 / (1 + E ** ((0.0 - w) * zt - b)) - yt
        w = w - lr * sum(ev * zt) / ntr
        b = b - lr * sum(ev) / ntr
    ll = 0.0
    ok = 0
    for i in range(s, s + 4):
        p = 1 / (1 + exp(-(w * (r[i + 1] - m) / sd + b)))
        ll += -(y[i] * log(p) + (1 - y[i]) * log(1 - p)) / 4
        pred = 0.0
        if p > 0.5:
            pred = 1.0
        if pred == y[i]:
            ok += 1
    return [ll, ok]

# The base rates do not change: same labels, same training samples.
L1 = leak_fold(16, 100, 0.5)
L2 = leak_fold(20, 100, 0.5)
L3 = leak_fold(24, 100, 0.5)
lg1 = f1[6] - L1[0]
lg2 = f2[6] - L2[0]
lg3 = f3[6] - L3[0]
lgm = (lg1 + lg2 + lg3) / 3
lgse = sqrt(((lg1 - lgm) ** 2 + (lg2 - lgm) ** 2 + (lg3 - lgm) ** 2) / 2) / sqrt(3)
print("Leaky feature, fold 1 model log loss:", f"{L1[0]:.4f}")
print("Leaky feature, fold 2 model log loss:", f"{L2[0]:.4f}")
print("Leaky feature, fold 3 model log loss:", f"{L3[0]:.4f}")
print("Leaky feature, mean log-loss gain:", f"{lgm:.4f}")
print("Leaky feature, standard error of the mean gain:", f"{lgse:.4f}")
print("Leaky feature, gain in standard errors:", f"{lgm / lgse:.2f}")
print("Leaky feature, test days right:", L1[1] + L2[1] + L3[1])
print("Leaky feature, pooled test accuracy:", f"{(L1[1] + L2[1] + L3[1]) / 12:.4f}")""",
        "expected": None,
        "task": r"""**Part 1: the worksheet.** Set `phi = 0.0`, so the synthetic returns carry no signal, and keep the seed and everything else. Report the up-label share, each fold's model and base-rate log loss, test accuracy and fitted weight, the mean gain over the base rate with its standard error, and the pooled accuracy with its standard error. Explain what the result shows about fitting a model to noise, and why the pipeline's verdict is the right one.

**Part 2: the project.** Build the pipeline in PyTorch on your own computer, on a daily panel of at least 20 assets whose source and dates you cite, or on a synthetic panel from a generator you document with its seed. Predict a label with a stated horizon, such as the sign of the next 5-day return. Score your project against this rubric. Each criterion earns full marks only when its evidence is in your notebook, test output or README.

1. **Point-in-time data.** Every feature carries the time it became available, the universe on each date includes assets that later disappeared, and an automated test shows that each sample uses only data available at its feature date.
2. **Splits.** An expanding or rolling walk-forward purges every training and validation sample whose window reaches the next block; any inner purged k-fold adds a stated embargo; all assets of one date fall on the same side of every split. A test with an unusually long label passes.
3. **Fitting inside the fold.** Scalers, imputers, any pretrained encoder, the calibrator and the conformal quantile are refit in each fold on earlier data, and a test fails if any of them sees a test date.
4. **Model zoo against baselines.** An MLP, a GRU or LSTM, a TCN and a small transformer are compared with the base rate or zero forecast, a linear or ridge model and a gradient-boosted tree, on identical folds and features. Early stopping and hyperparameters use validation blocks only, and a trial ledger lists every configuration tried.
5. **Uncertainty.** An ensemble of at least five seeds reports aleatoric and epistemic variance, and split-conformal intervals report coverage by test block and by volatility regime, with standard errors.
6. **Calibration.** A temperature or Platt calibrator is fitted on a calibration block in each fold, and test-block reliability tables with counts, ECE, log loss and Brier score are reported before and after.
7. **Repeatability.** Seeds and library versions are recorded, every headline number is rerun over at least three seeds with its spread, and a saved model with its preprocessing reproduces the evaluated predictions.
8. **Cost-aware evaluation.** Positions follow a stated rule from the probabilities, net-of-cost returns use a stated cost model and turnover, and per-fold gains over each baseline are reported with standard errors and an explicit list of limitations.""",
        "solution": 'With φ = 0 the up-label share is 0.4286. Fold 1 (14 training samples) fits weight −0.4742; its model log loss is 0.7213 against a base-rate 0.6931, accuracy 0.5000. Fold 2 (18 samples) fits −0.2128 and scores 0.7050 against 0.6994, accuracy 0.5000. Fold 3 (22 samples) fits −0.0829 and scores 0.8461 against 0.7885, accuracy 0.0000. The mean gain over the base rate is −0.0305 with a standard error of 0.0151, and pooled accuracy is 4 of 12, 0.3333, with a standard error of 0.1361. The model loses to the base rate in every fold: with 14 to 22 samples and no signal, the fitted weight describes noise, and the nonzero weight adds loss out of sample. The weight shrinks toward zero as the training window grows, which is what a spurious fit looks like. The gain is about two standard errors below zero, but three folds and overlapping labels make that standard error rough, so the defensible conclusion is that the model shows no evidence of skill, not that it is reliably harmful. The pipeline reached this verdict because the purge, the training budget fixed in advance and the baseline were honest; choosing the number of training steps or the seed by test-fold score could have produced a positive gain from the same noise. A full-marks project contains a data file with availability timestamps, a split manifest with purge and embargo lengths and the passing long-label test, per-fold tables for every model and baseline with standard errors, the trial ledger, ensemble and conformal results by block and regime, calibration tables, seed spreads, a saved model that reproduces its predictions, net-of-cost results, and a README that states what the evidence does not show.',
        "questions": [
            ("In a purged k-fold design on 1,000 daily samples, the test block is samples 400–599. Sample i's window runs from day i to day i + 5, and a training sample is purged if its window overlaps any test sample's window. An embargo of 10 further samples follows the purge after the block. How many training samples remain?", '780', '785', '790', 'The test windows span days 400 to 604. Samples 395–399 overlap them from before and samples 600–604 from after, 5 each, and the embargo removes samples 605–614. That leaves 1,000 − 200 − 5 − 5 − 10 = 780. The figure 785 purges only before the block, missing that samples 600–604 start inside the last test windows. The figure 790 applies both purges but leaves out the embargo.'),
            ('Labels span 5 days, and an embargo of 10 samples follows the purge after each test block. In which design does that embargo remove training samples: an expanding walk-forward or a purged k-fold?', 'Only in the purged k-fold', 'Only in the expanding walk-forward', 'In both, 10 samples per test block', 'An embargo excludes training samples that come after a test block. In purged k-fold, training blocks follow the test block, so the embargo removes 10 samples beyond the purge. In an expanding walk-forward each training window ends before its test block, so there is nothing after the block to remove; the overlap there is handled by purging the 5 samples just before the block, the distinction Lesson 5.41 draws. Choosing the walk-forward reverses the two designs, and choosing both treats the embargo as if it were the purge before the block.'),
            ('Four walk-forward folds give log-loss gains over the base rate of 0.010, −0.004, 0.006 and 0.002. Using the sample standard deviation of the gains, what is the standard error of the mean gain?', '0.0030', '0.0060', '0.0026', 'The mean is 0.0035, and the squared deviations sum to 0.000107. The sample standard deviation is √(0.000107/3) = 0.0060, so the standard error is 0.0060/√4 = 0.0030, and the mean is about 1.2 standard errors from zero. The figure 0.0060 is the standard deviation without dividing by √4. The figure 0.0026 uses divisor 4 instead of 3: √(0.000107/4)/2.'),
            ('A daily long/short signal is right on 52% of days. The asset moves 1.0% up or down each day, and the strategy pays costs of 0.10% of position value every day. What is its expected net return per day?', '−0.06%', '+0.04%', '+0.42%', 'The gross edge is 0.52 × 1.0% − 0.48 × 1.0% = 0.04% a day, and costs of 0.10% turn it into −0.06%. The figure +0.04% is the gross edge before costs. The figure +0.42% = 0.52 × 1.0% − 0.10% counts the winning days and the costs but leaves out the losing days.'),
        ],
        "references": [
            ('Sirignano & Cont 2019 · Universal features of price formation in financial markets: perspectives from deep learning', 'https://doi.org/10.1080/14697688.2019.1622295'),
            ('scikit-learn contributors · Common pitfalls and recommended practices', 'https://scikit-learn.org/stable/common_pitfalls.html'),
        ],
        "terms": [
            ('Purging', 'Removing training or validation samples whose label windows overlap the test period, so that no fitted sample contains information from the days being scored.'),
            ('Embargo', 'A further exclusion of training samples that follow a test block, beyond the purge, used when training data lie after the test block and features stay correlated with it.'),
            ('Base-rate baseline', 'A constant probability equal to the training share of positive labels; a classifier has evidence of skill only if it beats this forecast out of sample.'),
        ],
    },
]

APPLICATIONS = [
    ('32.1', 'ml_pipeline', 'The scikit-learn pitfalls guide says preprocessing must be learned on training data. For a network the point is sharper, because the fitted scaler decides where each tanh unit operates and how much gradient it passes.', 'A fictional volatility feature has a training-period mean of 18% and standard deviation of 4%, while the full sample, including a turbulent test year, has a mean of 22% and standard deviation of 8%. A test day shows 34%. Compute its z-score both ways, and the slope of a tanh unit whose pre-activation is 0.6 times that z-score.', "Training-period scaling gives (34 − 18)/4 = 4.0, a pre-activation of 2.4 and a tanh slope of 1 − tanh²(2.4) = 0.0324. Full-sample scaling gives (34 − 22)/8 = 1.5, a pre-activation of 0.9 and a slope of 0.4869, so the day looks ordinary. The honest reading is the first: the day lies far outside the training range, and the network is extrapolating. The limitation: a z-score of 4 is outside anything the network saw in training, and no validation score from calmer days certifies the network's output there."),
    ('32.2', 'forecasting', 'The statsmodels examples maintain a forecast as new observations arrive, with rolling updates and out-of-sample evaluation. A recurrent model in production has the same problem plus one more: its hidden state at the first live prediction depends on how much history was used to warm it up.', "A fictional stateless LSTM was trained on 20-day windows, and its forget gates average 0.9 on validation data. After a restart, the forecasting service has only 5 days of history. Along the cell path, what share of the initial state's influence remains after 5 steps, after the full 20-step warm-up, and after 60 steps?", "Along the direct cell path the initial state's weight is the product of the forget gates: 0.9^5 = 0.590 after 5 days, 0.9^20 = 0.122 after 20 days and 0.9^60 = 0.0018 after 60 days. With 5 days of history the first live forecasts still depend heavily on the arbitrary zero start, so the service should wait for the 20-day window the model was trained with. The limitation: the cell path is only one route of influence, and real gates vary with the inputs, so the safe check is empirical: run the model from two different initial states and confirm that the forecasts agree after the warm-up."),
    ('32.3', 'model_release', 'A saved model has to reproduce its training-time behaviour, and its input assumptions are part of the release. For a TCN, the receptive field and the left-padding convention are such assumptions: a service with too little history computes different outputs from the same weights.', "A fictional TCN has kernel size 3 and four residual blocks with dilations 1, 2, 4 and 8, each block holding two convolutions. After a restart its service has buffered only 40 days of features. Compute the receptive field, how many padded days today's output reads, and how much history the service must hold before its outputs match a full-history computation.", "With two convolutions per block, r = 1 + 2 × (3 − 1) × (1 + 2 + 4 + 8) = 61 days. With 40 days buffered, today's output reads 61 − 40 = 21 padded zeros in place of real history, so it differs from what the model computed in backtests. The service needs today plus 60 past days before its output matches. The limitation: matching history is necessary but not sufficient, because the same scaler, feature order and library versions must also travel with the weights, and floating-point results can still differ slightly across hardware."),
    ('32.4', 'forecasting', "The statsmodels examples maintain forecasts with rolling updates and out-of-sample evaluation, and treat a good in-sample fit as only one input. Zeng et al.'s linear models make the same point for attention: a Transformer has to beat a simple forecaster out of sample before its complexity is justified.", "Over 12 fictional monthly rolling origins, a Transformer forecaster of next-day returns has an out-of-sample MSE of 1.020, a linear model on the same 60-day lookback 1.005, and a zero forecast 1.000, all in units of the training-period return variance. Compute each model's out-of-sample R² against the zero forecast, and the Transformer's MSE relative to the linear model.", "Out-of-sample R² is 1 − MSE/MSE_zero: 1 − 1.020/1.000 = −2.0% for the Transformer and 1 − 1.005/1.000 = −0.5% for the linear model, so neither beats predicting zero. The Transformer's MSE is 1.020/1.005 − 1 = 1.49% higher than the linear model's. On these numbers the larger model has not earned its place. The limitation: 12 origins with overlapping windows give few independent comparisons, so differences of this size can be sampling noise; a test of equal predictive accuracy with dependence-robust standard errors is needed before preferring either model."),
    ('32.5', 'forecasting', 'The statsmodels examples update forecasts as new observations arrive and evaluate them out of sample. A quantile forecaster such as the TFT adds a second obligation: each quantile has to be checked against outcomes as they arrive, with the sampling error of a short window in view.', 'A fictional desk issues 10%, 50% and 90% quantile forecasts of next-day returns over 40 rolling days. Realized returns fall below the 10% quantile on 7 days and above the 90% quantile on 2 days. Compute the empirical rates, their binomial standard errors around the nominal 10%, and how many standard errors each rate sits from target.', "Below q = 0.1: 7/40 = 17.5%. Above q = 0.9: 2/40 = 5.0%. The standard error of a 10% rate over 40 days is √(0.1 × 0.9/40) = 4.74 points, so the lower tail is (17.5 − 10)/4.74 = 1.58 standard errors too heavy and the upper tail (5 − 10)/4.74 = −1.05 standard errors too light. The pattern, too many misses on the downside and too few on the upside, suggests the forecast's center or skew is off rather than its width, but neither gap is conclusive alone. The limitation: overlapping turbulent days are not independent, so the binomial standard error understates the real uncertainty, and 40 days cannot settle the question."),
    ('32.6', 'ml_pipeline', 'The scikit-learn pitfalls guide requires preprocessing to be learned on training data, and a pretrained encoder is preprocessing with millions of parameters. It has to be refit within each training period of a walk-forward evaluation, which multiplies the pretraining cost.', "A fictional desk evaluates a probe in five annual walk-forward folds, testing 2020 through 2024, with training starting in 2015. One pretraining run on the 10 years 2015–2024 takes 12 GPU-hours, and cost scales with the years used. Compare the cost of pretraining once with that of refitting the encoder on each fold's training years, and state how much of each test year the single run has seen.", "Refitting per fold uses 5, 6, 7, 8 and 9 training years, which cost 6.0, 7.2, 8.4, 9.6 and 10.8 GPU-hours, 42 GPU-hours in all, against 12 for the single run, 3.5 times as much. The single run has seen 100% of every test year, so its probe scores are not out-of-sample. The limitation: fold-wise pretraining removes this leak but not the selection leak, because a pretext task, augmentation set or temperature chosen by comparing the five folds' test scores turns those test years into validation data again."),
    ('32.7', 'calibration', "Calibration compares stated probabilities with observed outcomes, and an interval's stated coverage is such a probability. A conformal interval that claims 90% has to be audited against how often outcomes actually fell inside it.", "A fictional desk's 90% split-conformal interval for next-day returns covered 212 of 250 test days. Compute the observed coverage, its binomial standard error at the nominal rate, and the gap in standard errors, then say what the result implies.", 'Coverage is 212/250 = 84.8%. The standard error at 90% over 250 days is √(0.9 × 0.1/250) = 1.90 points, so the gap is (84.8 − 90)/1.90 = −2.74 standard errors: the interval was too narrow over this test period, most likely because test-period residuals were larger than calibration residuals. The next diagnostics are coverage by volatility regime and a volatility-scaled score. The limitation: misses cluster in volatile weeks, so the 250 daily indicators are not independent and the binomial standard error understates the uncertainty; a block bootstrap over weeks gives a more honest interval for the coverage rate.'),
    ('32.8', 'calibration', 'The calibration case notes that a model can rank opportunities well while reporting unreliable probabilities, and that a decision depends on payoffs and costs, not only on a probability above one half. Temperature scaling fixes the probabilities without touching the ranking, and the decision rule then reads the fixed probabilities.', "A fictional paper-trading rule takes a trade when the expected payoff is positive: a gain of 3 if the stock rises, a loss of 2 if it falls, and a cost of 0.2 per trade. A network outputs a logit of 0.5 for a stock, and the desk's fitted temperature is 2.0. Compute the raw and scaled probabilities, the break-even probability, and whether each one triggers the trade.", 'The break-even probability solves 3p − 2(1 − p) − 0.2 = 0, so p* = 2.2/5 = 0.44. The raw probability is σ(0.5) = 0.6225, and the scaled one σ(0.5/2.0) = σ(0.25) = 0.5622. Both exceed 0.44, so both trigger the trade, with expected payoffs 5 × 0.6225 − 2.2 = 0.91 raw and 5 × 0.5622 − 2.2 = 0.61 scaled: calibration cut the stated edge by a third. The limitation: the payoffs of 3 and 2 are themselves estimates, and the temperature was fitted in one period, so the rule needs its own out-of-sample record before the break-even comparison means anything.'),
    ('32.9', 'model_release', "The model-release case notes that a model file is only part of a release: preprocessing, feature order, dependency versions and input assumptions also matter. In a walk-forward pipeline each fold's scaler is part of that fold's model, and serving code that standardizes with other statistics changes every prediction.", "A fictional desk deploys the worksheet's fold-3 model (weight 0.9800, bias −0.0051, scaler mean −0.1098 and standard deviation 0.9628), but the serving code standardizes with the full-sample scaler (mean −0.2530, standard deviation 1.0263). For a day with a return of 1.0%, compute the standardized feature and the predicted up probability under each scaler, and state what the release has to store.", "With the fold's own scaler, z = (1.0 + 0.1098)/0.9628 = 1.1526 and p = σ(0.9800 × 1.1526 − 0.0051) = 0.7548. With the full-sample scaler, z = (1.0 + 0.2530)/1.0263 = 1.2209 and p = 0.7670, 1.2 points higher on the same day, so the model being served is not the model that was evaluated. The release has to store the fitted scaler with the weights, the feature order, the label horizon, the library versions and the seed, with a test that reproduces the evaluated predictions from the saved files. The limitation: matching the preprocessing makes the deployed model equal to the evaluated one, but it says nothing about whether a model fitted on 22 synthetic samples has skill, which only its walk-forward record can show."),
]
